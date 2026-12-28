"""Write up an incident from what was stored. No LLM, so nothing in it is made up.

People are left out on purpose: a postmortem is about what happened, not about who did it.
"""

import re
import uuid
from datetime import datetime, timedelta

from agents.remediation_agent.agent import Option
from agents.rootcause_agent.agent import RootCause, Verdict
from agents.synthesis_agent import Synthesis
from causality.signals import to_signal
from core.exceptions import ConflictError
from db.models import (
    Approval,
    ApprovalStatus,
    Incident,
    IncidentStatus,
    Investigation,
    InvestigationStatus,
    Review,
)
from db.repositories.approval_repo import ApprovalRepository
from db.repositories.incident_repo import IncidentRepository
from db.repositories.investigation_repo import InvestigationRepository
from db.repositories.review_repo import ReviewRepository
from sqlalchemy.ext.asyncio import AsyncSession
from tools.redact import redact

_MARKDOWN = re.compile(r"([\\`*_\[\]<>|#~])")
_MAX_EVIDENCE = 10


async def write_postmortem(session: AsyncSession, incident_id: uuid.UUID) -> str:
    incident = await IncidentRepository(session).get(incident_id)
    if incident.status is not IncidentStatus.RESOLVED:
        raise ConflictError("A postmortem can be written once the incident is resolved")
    investigations = InvestigationRepository(session)
    last = await investigations.last_completed(incident_id)
    return render(
        incident,
        await investigations.list_for(incident_id),
        await investigations.steps(last.id) if last else {},
        await ApprovalRepository(session).list_for(incident_id),
        await ReviewRepository(session).find(incident_id),
    )


def render(
    incident: Incident,
    investigations: list[Investigation],
    steps: dict[str, dict],
    approvals: list[Approval],
    review: Review | None,
) -> str:
    # A resolved incident never changes again, so this is when it was resolved.
    resolved_at = incident.updated_at
    synthesis = Synthesis.model_validate(steps["synthesis"]) if "synthesis" in steps else None
    root_cause = RootCause.model_validate(steps["root_cause"]) if "root_cause" in steps else None
    duration = _duration(resolved_at - incident.created_at)
    lines = [
        f"# Postmortem: {_plain(incident.title)}",
        "",
        f"- **Service:** {_plain(incident.service)}",
        f"- **Severity:** {incident.severity}",
        f"- **Alert received:** {_time(incident.created_at)}",
        f"- **Resolved:** {_time(resolved_at)} (after {duration})",
        "",
        "## Timeline",
        "",
        *_timeline(incident, resolved_at, investigations, synthesis, approvals),
        "",
        "## What was found",
        "",
        *_findings(synthesis),
        "",
        "## Cause",
        "",
        *_cause(root_cause, review),
        "",
        "## Actions",
        "",
        *_actions(approvals, review),
    ]
    return "\n".join(lines) + "\n"


def _timeline(
    incident: Incident,
    resolved_at: datetime,
    investigations: list[Investigation],
    synthesis: Synthesis | None,
    approvals: list[Approval],
) -> list[str]:
    events = [(incident.created_at, "Alert received"), (resolved_at, "Incident resolved")]
    for item in synthesis.evidence[:_MAX_EVIDENCE] if synthesis else []:
        if first_seen := to_signal(item).first_seen:
            events.append((first_seen, f"First seen: {_plain(item.summary)}"))
    for investigation in investigations:
        events.append((investigation.created_at, "Investigation started"))
        if investigation.finished_at:
            failed = investigation.status is InvestigationStatus.FAILED
            events.append(
                (investigation.finished_at, f"Investigation {'failed' if failed else 'finished'}")
            )
    for approval in approvals:
        if approval.decided_at:
            decision = (
                "Suggested actions rejected"
                if approval.chosen_option is None
                else f"Approved: {_chosen_title(approval)}"
            )
            events.append((approval.decided_at, decision))
    events.sort(key=lambda event: event[0])
    return [f"- {_time(when)}: {what}" for when, what in events]


def _findings(synthesis: Synthesis | None) -> list[str]:
    if synthesis is None:
        return ["No investigation was completed."]
    lines = [_plain(synthesis.summary)]
    if synthesis.evidence:
        lines.append("")
    lines += [f"- {_plain(item.summary)}" for item in synthesis.evidence[:_MAX_EVIDENCE]]
    if len(synthesis.evidence) > _MAX_EVIDENCE:
        lines.append(f"- and {len(synthesis.evidence) - _MAX_EVIDENCE} more")
    return lines


def _cause(root_cause: RootCause | None, review: Review | None) -> list[str]:
    lines = []
    if root_cause and root_cause.verdict is not Verdict.UNKNOWN:
        lines.append(f"- **Suspected:** {_plain(root_cause.title)} ({root_cause.verdict})")
        lines += [f"- **Doubt:** {_plain(doubt)}" for doubt in root_cause.doubts]
    else:
        lines.append("- **Suspected:** nothing was clear enough to name")
    if review:
        lines.append(f"- **Confirmed by a person:** {review.cause.replace('_', ' ')}")
        lines += ["", _plain(review.explanation)]
    else:
        lines.append("- **Confirmed by a person:** not reviewed yet, so this is only a suspicion")
    return lines


_OUTCOMES = {
    ApprovalStatus.MANUAL: "left to a person",
    ApprovalStatus.SENDING: "sent, result unknown",
    ApprovalStatus.ACCEPTED: "sent and accepted",
    ApprovalStatus.FAILED: "not carried out",
    ApprovalStatus.UNKNOWN: "sent, result unknown",
}


def _actions(approvals: list[Approval], review: Review | None) -> list[str]:
    approved = [approval for approval in approvals if approval.chosen_option is not None]
    if not approved:
        return ["No suggested action was approved."]
    # Oldest first, as they happened.
    lines = [f"- {_chosen_title(a)}: {_OUTCOMES[a.status]}" for a in reversed(approved)]
    if review and review.action_helped is not None:
        helped = "helped" if review.action_helped else "did not help"
        lines += ["", f"According to the review, the last action {helped}."]
    return lines


def _chosen_title(approval: Approval) -> str:
    return _plain(Option.model_validate(approval.options[approval.chosen_option]).action.title)


def _plain(text: str) -> str:
    """One line without secrets, in which nothing acts as Markdown or HTML."""
    return _MARKDOWN.sub(r"\\\1", " ".join(redact(text).split()))


def _time(moment: datetime) -> str:
    return moment.strftime("%Y-%m-%d %H:%M:%S UTC")


def _duration(length: timedelta) -> str:
    minutes = int(length.total_seconds() // 60)
    if minutes < 1:
        return "less than a minute"
    days, rest = divmod(minutes, 24 * 60)
    parts = [(days, "d"), (rest // 60, "h"), (rest % 60, "min")]
    return " ".join(f"{count} {unit}" for count, unit in parts if count)
