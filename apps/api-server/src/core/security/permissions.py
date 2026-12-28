"""What each role may do."""

from enum import StrEnum


class Role(StrEnum):
    VIEWER = "viewer"
    OPERATOR = "operator"
    ADMIN = "admin"
    SERVICE = "service"  # a monitoring system that sends alerts


class Permission(StrEnum):
    INCIDENT_READ = "incident:read"
    INCIDENT_CREATE = "incident:create"
    INCIDENT_UPDATE = "incident:update"
    ACTION_APPROVE = "action:approve"
    ACTION_APPROVE_HIGH_RISK = "action:approve_high_risk"
    AUDIT_READ = "audit:read"
    USER_MANAGE = "user:manage"


ROLE_PERMISSIONS: dict[Role, frozenset[Permission]] = {
    Role.VIEWER: frozenset({Permission.INCIDENT_READ}),
    Role.OPERATOR: frozenset(
        {
            Permission.INCIDENT_READ,
            Permission.INCIDENT_CREATE,
            Permission.INCIDENT_UPDATE,
            Permission.ACTION_APPROVE,
        }
    ),
    Role.ADMIN: frozenset(Permission),
    Role.SERVICE: frozenset({Permission.INCIDENT_CREATE}),
}


def has_permission(role: Role, permission: Permission) -> bool:
    return permission in ROLE_PERMISSIONS[role]
