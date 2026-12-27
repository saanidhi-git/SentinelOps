from core.security.permissions import ROLE_PERMISSIONS, Permission, Role, has_permission


def test_every_role_is_defined():
    assert set(ROLE_PERMISSIONS) == set(Role)


def test_viewer_cannot_change_anything():
    assert ROLE_PERMISSIONS[Role.VIEWER] == {Permission.INCIDENT_READ}


def test_alert_sender_cannot_read_incidents():
    assert has_permission(Role.SERVICE, Permission.INCIDENT_CREATE)
    assert not has_permission(Role.SERVICE, Permission.INCIDENT_READ)


def test_only_admin_manages_users_and_reads_audit():
    for permission in (Permission.USER_MANAGE, Permission.AUDIT_READ):
        assert [role for role in Role if has_permission(role, permission)] == [Role.ADMIN]


def test_who_may_approve_actions():
    def allowed(permission):
        return {role for role in Role if has_permission(role, permission)}

    assert allowed(Permission.ACTION_APPROVE) == {Role.OPERATOR, Role.ADMIN}
    assert allowed(Permission.ACTION_APPROVE_HIGH_RISK) == {Role.ADMIN}
