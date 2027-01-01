"""Ask a person before anything is changed, and act on their decision."""

import uuid
from datetime import timedelta

import structlog
from agents.remediation_agent.agent import Option, RemediationPlan
from agents.risk_agent.scoring import RiskLevel
from core.exceptions import ConflictError, NotFoundError, PermissionDeniedError
from core.security.permissions import Permission, has_permission
from db.models import Approval, ApprovalStatus, IncidentStatus, Investigation, User
from db.repositories.approval_repo import ApprovalRepository
from db.repositories.audit_repo import AuditRepository
from db.repositories.incident_repo import IncidentRepository
from db.repositories.investigation_repo import InvestigationRepository
from execution.webhook import Executor
from sqlalchemy.ext.asyncio import AsyncSession

logger = structlog.get_logger(__name__)


async def request_approval(
    session: AsyncSession, investigation: Investigation, lifetime: timedelta
) -> Approval | None:
    """Does nothing if no suggested action needs approval. The caller commits."""
    steps = await InvestigationRepository(session).steps(investigation.id)
    if "remediation" not in steps:
        return None
    options = RemediationPlan.model_validate(steps["remediation"]).needing_approval
    incidents = IncidentRepository(session)
    incident = await incidents.get(investigation.incident_id, for_update=True)
    # Someone may have resolved the incident in the meantime.
    if not options or incident.status is not IncidentStatus.INVESTIGATING:
        return None
    approval = await ApprovalRepository(session).create(
        investigation_id=investigation.id,
        incident_id=incident.id,
        options=[option.model_dump(mode="json") for option in options],
        lifetime=lifetime,
    )
    await incidents.change_status(incident.id, IncidentStatus.AWAITING_APPROVAL)
    return approval


async def approve(
    session: AsyncSession,
    approval_id: uuid.UUID,
    user: User,
    *,
    option: int,
    note: str,
    executor: Executor | None,
) -> Approval:
    """Commits before sending, so that a crash can never lead to sending twice."""
    approvals, audit = ApprovalRepository(session), AuditRepository(session)
    approval = await approvals.get(approval_id)
    if option >= len(approval.options):
        raise NotFoundError(f"There is no option {option}")
    chosen = Option.model_validate(approval.options[option])
    if chosen.risk.level is RiskLevel.HIGH and not has_permission(
        user.role, Permission.ACTION_APPROVE_HIGH_RISK
    ):
        raise PermissionDeniedError("Your role does not allow high-risk actions")

    status = ApprovalStatus.SENDING if executor else ApprovalStatus.MANUAL
    await _decide(session, approval, status, user, note, option)
    await audit.record(
        "action.approved",
        actor_id=user.id,
        target=str(approval.id),
        incident=str(approval.incident_id),
        kind=chosen.action.kind,
        parameters=chosen.action.parameters,
        risk=chosen.risk.level,
    )
    await session.commit()
    if executor is None:
        return approval

    status, outcome = await executor.send(approval.id, chosen.action)
    await approvals.save_outcome(approval, status, outcome)
    await audit.record(
        "action.sent",
        actor_id=user.id,
        target=str(approval.id),
        status=status,
        outcome=outcome,
    )
    await session.commit()
    logger.info("action_sent", approval=str(approval.id), status=status, outcome=outcome)
    return approval


async def reject(
    session: AsyncSession, approval_id: uuid.UUID, user: User, *, note: str
) -> Approval:
    approval = await ApprovalRepository(session).get(approval_id)
    await _decide(session, approval, ApprovalStatus.REJECTED, user, note)
    await AuditRepository(session).record(
        "action.rejected",
        actor_id=user.id,
        target=str(approval.id),
        incident=str(approval.incident_id),
    )
    await session.commit()
    return approval


async def _decide(
    session: AsyncSession,
    approval: Approval,
    status: ApprovalStatus,
    user: User,
    note: str,
    option: int | None = None,
) -> None:
    incidents = IncidentRepository(session)
    # Locked first, so the incident cannot be resolved while its fix is being approved.
    incident = await incidents.get(approval.incident_id, for_update=True)
    await ApprovalRepository(session).decide(
        approval, status, user_id=user.id, note=note, option=option
    )
    if incident.status is not IncidentStatus.AWAITING_APPROVAL:
        raise ConflictError("The incident is no longer waiting for approval")
    # Until a person has checked the result and resolves it.
    await incidents.change_status(incident.id, IncidentStatus.INVESTIGATING)
