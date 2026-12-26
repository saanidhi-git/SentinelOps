"""Import every model here so its table is registered on Base."""

from db.models.audit_log import AuditLog
from db.models.base import Base
from db.models.incident import Incident, IncidentStatus, Severity
from db.models.user import User

__all__ = ["AuditLog", "Base", "Incident", "IncidentStatus", "Severity", "User"]
