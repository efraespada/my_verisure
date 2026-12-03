"""Private projection of the legacy alarm's secondary account list."""

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from hashlib import sha256
import json
from typing import Protocol, TypedDict

from .management import LEGACY_PANELS, ManagementContext, ManagementError

LEGACY_USERS_UNAVAILABLE = "The secondary accounts for this installation are unavailable"
_MAX_USERS = 256


@dataclass(frozen=True, repr=False)
class LegacyUsersScope:
    binding: str

    @classmethod
    def open(cls, context: ManagementContext, session: object) -> "LegacyUsersScope":
        if context.panel not in LEGACY_PANELS or not context.capabilities or not isinstance(session, str) or not session:
            raise ManagementError(LEGACY_USERS_UNAVAILABLE)
        material = (context.installation_id, context.panel, context.capabilities, session)
        return cls(sha256(json.dumps(material).encode()).hexdigest())

    def require(self, context: ManagementContext, session: object) -> None:
        if self != self.open(context, session):
            raise ManagementError(LEGACY_USERS_UNAVAILABLE)


class LegacyUsersView(TypedDict):
    users: list[str]
    omitted: int


class LegacyUsersRepository(Protocol):
    async def legacy_users(self, context: ManagementContext, scope: LegacyUsersScope, guard: Callable[[], None]) -> LegacyUsersView:
        ...


def _account_label(value: object) -> bool:
    return isinstance(value, str) and 0 < len(value) <= 254 and value == value.strip() and value.isprintable()


def _known_memberships(value: object) -> set[str] | None:
    if not isinstance(value, list) or len(value) > _MAX_USERS:
        return None
    memberships = set()
    for row in value:
        number = row.get("numinst") if isinstance(row, Mapping) else None
        if not isinstance(number, str) or not 0 < len(number) <= 128:
            return None
        memberships.add(number)
    return memberships


def legacy_users_view(payload: object, installation_id: str, current_login: object) -> LegacyUsersView:
    """Keep selected secondary logins and omit provider identifiers and contact data."""
    if not isinstance(payload, Mapping) or payload.get("res") != "OK" or not _account_label(current_login):
        raise ManagementError(LEGACY_USERS_UNAVAILABLE)
    rows = payload.get("users")
    if not isinstance(rows, list) or len(rows) > _MAX_USERS:
        raise ManagementError(LEGACY_USERS_UNAVAILABLE)
    users: dict[str, None] = {}
    omitted = 0
    for row in rows:
        if not isinstance(row, Mapping):
            omitted += 1
            continue
        login = row.get("login")
        if login == current_login:
            continue
        memberships = _known_memberships(row.get("installations"))
        if memberships is None or not isinstance(login, str) or not _account_label(login):
            omitted += 1
        elif installation_id in memberships:
            users[login] = None
    return {"users": list(users), "omitted": omitted}
