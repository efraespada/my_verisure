"""Scope a private view of reported users and partition permissions."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from hashlib import sha256
import json
from typing import Protocol, TypedDict, cast

from .management import ManagementAction, ManagementContext, ManagementError, valid_partition_id


PARTITIONED_USERS_UNAVAILABLE = "The Verisure installation user list is unavailable"
_MAX_USERS = 256
_MAX_PARTITIONS = 64
_MAX_MODES = 64


@dataclass(frozen=True, repr=False)
class PartitionedUsersScope:
    binding: str

    @classmethod
    def open(cls, context: ManagementContext, session: object) -> PartitionedUsersScope:
        if (not context.supports(ManagementAction.LIST_INSTALLATION_USERS, None)
                or not context.capabilities or not isinstance(session, str) or not session):
            raise ManagementError(PARTITIONED_USERS_UNAVAILABLE)
        material = ("partitioned-users-v1", context.installation_id, context.panel, context.capabilities, session)
        return cls(sha256(json.dumps(material).encode()).hexdigest())

    def require_context(self, context: ManagementContext, session: object) -> None:
        if self != self.open(context, session):
            raise ManagementError(PARTITIONED_USERS_UNAVAILABLE)


class UserMode(TypedDict):
    id: str
    enter: bool | None
    leave: bool | None


class UserPartition(TypedDict):
    id: str
    modes: list[UserMode] | None


class PartitionedUser(TypedDict):
    alias: str | None
    role: str | None
    app_access: bool | None
    has_pin: bool | None
    partitions: list[UserPartition] | None


class PartitionedUsersRepository(Protocol):
    async def partitioned_users(
        self, context: ManagementContext, scope: PartitionedUsersScope, guard: Callable[[], None],
    ) -> list[PartitionedUser]:
        ...


def _literal(value: object) -> str | None:
    if isinstance(value, str) and len(value) <= 128 and value.isprintable():
        return value.strip() or None
    return None


def _identifier(value: object) -> str | None:
    return value if isinstance(value, str) and valid_partition_id(value) else None


def _flag(value: object) -> bool | None:
    return value if isinstance(value, bool) else None


def _rows(value: object, limit: int) -> list[Mapping[str, object]] | None:
    if not isinstance(value, list) or len(value) > limit or any(not isinstance(row, Mapping) for row in value):
        return None
    return cast(list[Mapping[str, object]], value)


def _indexed_rows(value: object, limit: int) -> dict[str, Mapping[str, object]] | None:
    rows = _rows(value, limit)
    if rows is None:
        return None
    identified: dict[str, Mapping[str, object]] = {}
    for row in rows:
        reference = _identifier(row.get("id"))
        if reference is None or reference in identified:
            return None
        identified[reference] = row
    return identified


def _modes(value: object) -> list[UserMode] | None:
    rows = _indexed_rows(value, _MAX_MODES)
    if rows is None:
        return None
    modes: list[UserMode] = []
    for reference, row in rows.items():
        permissions = row.get("userPermissions")
        flags = permissions if isinstance(permissions, Mapping) else {}
        modes.append({"id": reference, "enter": _flag(flags.get("enterState")), "leave": _flag(flags.get("leaveState"))})
    return modes


def _partitions(value: object) -> list[UserPartition] | None:
    rows = _indexed_rows(value, _MAX_PARTITIONS)
    if rows is None:
        return None
    return [{"id": reference, "modes": _modes(row.get("armModes"))} for reference, row in rows.items()]


def partitioned_users(payload: object) -> list[PartitionedUser]:
    """Preserve provider order and distinguish unknown values from explicit denial."""
    rows = _rows(payload, _MAX_USERS)
    if rows is None:
        raise ManagementError(PARTITIONED_USERS_UNAVAILABLE)
    return [{
        "alias": _literal(row.get("alias")),
        "role": _identifier(row.get("role")),
        "app_access": _flag(row.get("appAccess")),
        "has_pin": _flag(row.get("hasPin")),
        "partitions": _partitions(row.get("armModesPermissions")),
    } for row in rows]
