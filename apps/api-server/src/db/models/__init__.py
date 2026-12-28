"""Import every model here so its table is registered on Base."""

from db.models.approval import Approval, ApprovalStatus
from db.models.audit_log import AuditLog
from db.models.base import Base
from db.models.incident import Incident, IncidentStatus, Severity
from db.models.investigation import Investigation, InvestigationStatus, InvestigationStep
from db.models.review import Review
from db.models.user import User

__all__ = [
    "Approval",
    "ApprovalStatus",
    "AuditLog",
    "Base",
    "Incident",
    "IncidentStatus",
    "Investigation",
    "InvestigationStatus",
    "InvestigationStep",
    "Review",
    "Severity",
    "User",
]
