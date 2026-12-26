from typing import Annotated

from core.security.permissions import Permission
from db.models import AuditLog
from db.repositories.audit_repo import AuditRepository
from fastapi import APIRouter, Depends, Query

from api.dependencies import Session, require
from api.schemas.auth import AuditRead

router = APIRouter(
    prefix="/audit", tags=["audit"], dependencies=[Depends(require(Permission.AUDIT_READ))]
)


@router.get("", response_model=list[AuditRead])
async def list_audit_log(
    session: Session,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[AuditLog]:
    return await AuditRepository(session).list(limit=limit, offset=offset)
