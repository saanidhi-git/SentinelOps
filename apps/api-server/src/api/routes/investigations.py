import uuid
from typing import Annotated

import structlog
from core.exceptions import ServiceUnavailableError
from core.security.permissions import Permission
from db.models import Investigation, User
from db.repositories.incident_repo import IncidentRepository
from db.repositories.investigation_repo import InvestigationRepository
from fastapi import APIRouter, Depends, Request
from orchestration.runner import finish, lease_for
from orchestration.start import queue_investigation

from api.dependencies import Session, require
from api.schemas.investigation import InvestigationDetail, InvestigationRead

router = APIRouter(tags=["investigations"])
logger = structlog.get_logger(__name__)
CanRead = Depends(require(Permission.INCIDENT_READ))


@router.post(
    "/incidents/{incident_id}/investigations", response_model=InvestigationRead, status_code=202
)
async def start_investigation(
    incident_id: uuid.UUID,
    request: Request,
    session: Session,
    user: Annotated[User, Depends(require(Permission.INCIDENT_UPDATE))],
) -> Investigation:
    """Start in the background. Read the result from GET /investigations/{id}."""
    state = request.app.state
    lease = lease_for(state.settings.investigation_timeout_seconds)
    investigation = await queue_investigation(session, incident_id, user.id, lease)
    # Saved first, so that a fast worker finds it.
    await session.commit()
    try:
        await state.dispatcher.dispatch(investigation.id)
    except Exception as exc:
        logger.exception("dispatch_failed", id=str(investigation.id))
        await finish(state.session_factory, investigation.id, "Could not reach the task queue")
        raise ServiceUnavailableError("Could not start the investigation") from exc
    return investigation


@router.get(
    "/incidents/{incident_id}/investigations",
    response_model=list[InvestigationRead],
    dependencies=[CanRead],
)
async def list_investigations(incident_id: uuid.UUID, session: Session) -> list[Investigation]:
    await IncidentRepository(session).get(incident_id)
    return await InvestigationRepository(session).list_for(incident_id)


@router.get(
    "/investigations/{investigation_id}",
    response_model=InvestigationDetail,
    dependencies=[CanRead],
)
async def get_investigation(investigation_id: uuid.UUID, session: Session) -> InvestigationDetail:
    repo = InvestigationRepository(session)
    investigation = InvestigationRead.model_validate(await repo.get(investigation_id))
    return InvestigationDetail(
        **investigation.model_dump(), steps=await repo.steps(investigation_id)
    )
