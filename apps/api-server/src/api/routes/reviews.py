import uuid
from typing import Annotated

from core.security.permissions import Permission
from db.models import Review, User
from db.repositories.incident_repo import IncidentRepository
from db.repositories.review_repo import ReviewRepository
from fastapi import APIRouter, Depends, Response
from feedback.postmortem import write_postmortem
from feedback.reviews import Accuracy, measure_accuracy, save_review

from api.dependencies import Session, require
from api.schemas.review import ReviewRead, ReviewWrite

router = APIRouter(tags=["reviews"])
CanRead = Depends(require(Permission.INCIDENT_READ))


@router.put("/incidents/{incident_id}/review", response_model=ReviewRead)
async def review_incident(
    incident_id: uuid.UUID,
    review: ReviewWrite,
    session: Session,
    user: Annotated[User, Depends(require(Permission.INCIDENT_UPDATE))],
) -> Review:
    """Say what really happened. Sending it again replaces the earlier review."""
    return await save_review(session, incident_id, user, **review.model_dump())


@router.get(
    "/incidents/{incident_id}/review", response_model=ReviewRead, dependencies=[CanRead]
)
async def get_review(incident_id: uuid.UUID, session: Session) -> Review:
    await IncidentRepository(session).get(incident_id)
    return await ReviewRepository(session).get(incident_id)


@router.get("/reviews/accuracy", response_model=Accuracy, dependencies=[CanRead])
async def get_accuracy(session: Session) -> Accuracy:
    """How often investigations were right, according to the reviews."""
    return await measure_accuracy(session)


@router.get("/incidents/{incident_id}/postmortem", dependencies=[CanRead])
async def get_postmortem(incident_id: uuid.UUID, session: Session) -> Response:
    """A write-up of the incident as Markdown."""
    text = await write_postmortem(session, incident_id)
    return Response(text, media_type="text/markdown; charset=utf-8")
