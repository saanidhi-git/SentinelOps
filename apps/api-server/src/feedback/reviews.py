"""Compare what an investigation suspected with what a person says really happened."""

import uuid
from collections import Counter, defaultdict
from enum import StrEnum

from agents.remediation_agent.agent import Option
from agents.rootcause_agent.agent import RootCause, Verdict
from core.exceptions import ConflictError
from db.models import IncidentStatus, Review, User
from db.repositories.approval_repo import ApprovalRepository
from db.repositories.audit_repo import AuditRepository
from db.repositories.incident_repo import IncidentRepository
from db.repositories.investigation_repo import InvestigationRepository
from db.repositories.review_repo import ReviewRepository
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession


class OtherCause(StrEnum):
    """Answers a person can give besides the causes SentinelOps knows."""

    SOMETHING_ELSE = "something_else"
    NOT_FOUND = "not_found"


class Assessment(StrEnum):
    CORRECT = "correct"
    WRONG = "wrong"
    MISSED = "missed"  # there was a cause, but the investigation named none
    UNCLEAR = "unclear"  # nobody ever found the cause


def assess(suspected: str | None, cause: str) -> Assessment:
    if cause == OtherCause.NOT_FOUND:
        return Assessment.UNCLEAR
    if suspected is None:
        return Assessment.MISSED
    return Assessment.CORRECT if suspected == cause else Assessment.WRONG


async def save_review(
    session: AsyncSession,
    incident_id: uuid.UUID,
    user: User,
    *,
    cause: str,
    explanation: str,
    action_helped: bool | None,
) -> Review:
    incident = await IncidentRepository(session).get(incident_id, for_update=True)
    if incident.status is not IncidentStatus.RESOLVED:
        raise ConflictError("Resolve the incident before reviewing it")
    approval = await ApprovalRepository(session).last_carried_out(incident_id)
    if approval is None and action_helped is not None:
        raise ConflictError("No approved action was carried out, so it cannot have helped")

    root_cause = await _last_finding(session, incident_id)
    named = root_cause is not None and root_cause.verdict is not Verdict.UNKNOWN
    review = await ReviewRepository(session).save(
        incident_id,
        cause=cause,
        explanation=explanation,
        verdict=root_cause.verdict if root_cause else None,
        suspected_cause=root_cause.cause.kind if named else None,
        action=(
            Option.model_validate(approval.options[approval.chosen_option]).action.kind
            if approval
            else None
        ),
        action_helped=action_helped,
        reviewed_by=user.id,
    )
    await AuditRepository(session).record(
        "incident.reviewed", actor_id=user.id, target=str(incident_id), cause=cause
    )
    await session.commit()
    return review


async def _last_finding(session: AsyncSession, incident_id: uuid.UUID) -> RootCause | None:
    repo = InvestigationRepository(session)
    investigation = await repo.last_completed(incident_id)
    if investigation is None:
        return None
    output = (await repo.steps(investigation.id)).get("root_cause")
    return RootCause.model_validate(output) if output else None


class ActionRecord(BaseModel):
    helped: int = 0
    did_not_help: int = 0


class Accuracy(BaseModel):
    # For each verdict, how often it turned out correct, wrong, missed or unclear.
    verdicts: dict[Verdict, dict[Assessment, int]]
    actions: dict[str, ActionRecord]


async def measure_accuracy(session: AsyncSession) -> Accuracy:
    repo = ReviewRepository(session)
    verdicts: defaultdict[str, Counter] = defaultdict(Counter)
    for verdict, suspected, cause, count in await repo.count_findings():
        verdicts[verdict][assess(suspected, cause)] += count
    return Accuracy(verdicts=verdicts, actions=action_records(await repo.count_actions()))


def action_records(counts: list[tuple[str, bool, int]]) -> dict[str, ActionRecord]:
    records: defaultdict[str, ActionRecord] = defaultdict(ActionRecord)
    for action, helped, count in counts:
        setattr(records[action], "helped" if helped else "did_not_help", count)
    return dict(records)
