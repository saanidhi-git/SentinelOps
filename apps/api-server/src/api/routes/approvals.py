import uuid
from typing import Annotated

from core.security.permissions import Permission
from db.models import Approval, User
from db.repositories.approval_repo import ApprovalRepository
from db.repositories.incident_repo import IncidentRepository
from fastapi import APIRouter, Depends, Request
from orchestration.approvals import approve, reject

from api.dependencies import Session, require
from api.schemas.approval import ApprovalRead, Consent, Rejection

router = APIRouter(tags=["approvals"])
CanRead = Depends(require(Permission.INCIDENT_READ))
Approver = Annotated[User, Depends(require(Permission.ACTION_APPROVE))]


@router.get("/approvals", response_model=list[ApprovalRead], dependencies=[CanRead])
async def list_open_approvals(session: Session) -> list[Approval]:
    """Everything that is waiting for a decision, most urgent first."""
    return await ApprovalRepository(session).list_open()


@router.get("/approvals/{approval_id}", response_model=ApprovalRead, dependencies=[CanRead])
async def get_approval(approval_id: uuid.UUID, session: Session) -> Approval:
    return await ApprovalRepository(session).get(approval_id)


@router.get(
    "/incidents/{incident_id}/approvals",
    response_model=list[ApprovalRead],
    dependencies=[CanRead],
)
async def list_incident_approvals(incident_id: uuid.UUID, session: Session) -> list[Approval]:
    await IncidentRepository(session).get(incident_id)
    return await ApprovalRepository(session).list_for(incident_id)


@router.post("/approvals/{approval_id}/approve", response_model=ApprovalRead)
async def approve_action(
    approval_id: uuid.UUID, consent: Consent, request: Request, session: Session, user: Approver
) -> Approval:
    """Approve one option. It is carried out exactly as it was shown."""
    return await approve(
        session,
        approval_id,
        user,
        option=consent.option,
        note=consent.note,
        executor=request.app.state.executor,
    )


@router.post("/approvals/{approval_id}/reject", response_model=ApprovalRead)
async def reject_actions(
    approval_id: uuid.UUID, rejection: Rejection, session: Session, user: Approver
) -> Approval:
    return await reject(session, approval_id, user, note=rejection.note)
