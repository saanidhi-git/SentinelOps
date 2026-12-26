"""Import every model here so its table is registered on Base."""

from db.models.base import Base
from db.models.incident import Incident, IncidentStatus, Severity

__all__ = ["Base", "Incident", "IncidentStatus", "Severity"]
