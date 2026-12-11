from app.pmt.domain import PermissionDeniedError

ROLES = ("User", "PMT Member", "Admin")
ROLE_RANK = {"User": 1, "PMT Member": 2, "Admin": 3}


def can_edit(role: str) -> bool:
    return ROLE_RANK.get(role, 0) >= ROLE_RANK["PMT Member"]


def can_mature(role: str) -> bool:
    return can_edit(role)


def can_prioritize(role: str) -> bool:
    return role == "Admin"


def require_edit(role: str) -> None:
    if not can_edit(role):
        raise PermissionDeniedError("The User role cannot edit existing Maintenance Activities.")


def require_mature(role: str) -> None:
    if not can_mature(role):
        raise PermissionDeniedError("The User role cannot mature Maintenance Activities.")


def require_admin(role: str) -> None:
    if not can_prioritize(role):
        raise PermissionDeniedError("Admin role is required.")
