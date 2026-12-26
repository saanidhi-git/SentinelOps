import uuid
from typing import Annotated

import structlog
from core.security.permissions import Permission
from db.models import Incident, IncidentStatus, User
from db.repositories.audit_repo import AuditRepository
from db.repositories.incident_repo import IncidentRepository
from fastapi import APIRouter, Depends, Query

from api.dependencies import Session, require
from api.schemas.incident import IncidentCreate, IncidentRead, StatusChange

router = APIRouter(prefix="/incidents", tags=["incidents"])
logger = structlog.get_logger(__name__)
CanRead = Depends(require(Permission.INCIDENT_READ))


@router.post("/webhook", response_model=IncidentRead, status_code=201)
async def receive_alert(
    alert: IncidentCreate,
    session: Session,
    user: Annotated[User, Depends(require(Permission.INCIDENT_CREATE))],
) -> Incident:
    incident = await IncidentRepository(session).create(**alert.model_dump())
    await AuditRepository(session).record(
        "incident.created", actor_id=user.id, target=str(incident.id)
    )
    await session.commit()
    logger.info("incident_created", incident_id=str(incident.id), service=incident.service)
    return incident


@router.get("", response_model=list[IncidentRead], dependencies=[CanRead])
async def list_incidents(
    session: Session,
    status: IncidentStatus | None = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[Incident]:
    return await IncidentRepository(session).list(status=status, limit=limit, offset=offset)


@router.get("/{incident_id}", response_model=IncidentRead, dependencies=[CanRead])
async def get_incident(incident_id: uuid.UUID, session: Session) -> Incident:
    return await IncidentRepository(session).get(incident_id)


@router.patch("/{incident_id}/status", response_model=IncidentRead)
async def change_status(
    incident_id: uuid.UUID,
    change: StatusChange,
    session: Session,
    user: Annotated[User, Depends(require(Permission.INCIDENT_UPDATE))],
) -> Incident:
    incident = await IncidentRepository(session).change_status(incident_id, change.status)
    await AuditRepository(session).record(
        "incident.status_changed", actor_id=user.id, target=str(incident.id), to=change.status
    )
    await session.commit()
    return incident
