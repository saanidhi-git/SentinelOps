import uuid
from typing import Annotated

import structlog
from db.models import Incident, IncidentStatus
from db.repositories.incident_repo import IncidentRepository
from db.session import get_session
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from api.schemas.incident import IncidentCreate, IncidentRead

router = APIRouter(prefix="/incidents", tags=["incidents"])
logger = structlog.get_logger(__name__)
Session = Annotated[AsyncSession, Depends(get_session)]


@router.post("/webhook", response_model=IncidentRead, status_code=201)
async def receive_alert(alert: IncidentCreate, session: Session) -> Incident:
    incident = await IncidentRepository(session).create(**alert.model_dump())
    await session.commit()
    logger.info("incident_created", incident_id=str(incident.id), service=incident.service)
    return incident


@router.get("", response_model=list[IncidentRead])
async def list_incidents(
    session: Session,
    status: IncidentStatus | None = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[Incident]:
    return await IncidentRepository(session).list(status=status, limit=limit, offset=offset)


@router.get("/{incident_id}", response_model=IncidentRead)
async def get_incident(incident_id: uuid.UUID, session: Session) -> Incident:
    return await IncidentRepository(session).get(incident_id)
