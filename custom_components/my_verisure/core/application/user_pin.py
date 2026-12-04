"""Private user/PIN intent construction, without assuming secret readback.

Generated with ha-integration@aurora-smart-home v1.1.0
https://github.com/tonylofgren/aurora-smart-home
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum
import re
from typing import Any

from .management import ManagementError

_UNAVAILABLE = "The private user result requires reconciliation"
_HARDWARE = ("tag", "keyFob", "ngsTag", "ngsSticker")
_FIELDS = frozenset({"idUser", "role", "alias", "hasPin", "appAccess", *_HARDWARE})
_FORBIDDEN = frozenset({"0000", "0123", "1111", "1234"})
_EDIT_ROLES = frozenset({"OWNER", "ADMIN", "RESTRICTED"})
_DELAYS = (1.0,) * 10 + (2.5,) * 8 + (5.0,) * 6
HardwareIdentity = str | int | None


def derive_user_pin_duress(value: object) -> str:
    """Validate the observed PIN rule before deriving its paired duress code."""
    if (not isinstance(value, str) or re.fullmatch(r"[0-9]{4}", value) is None
            or value in _FORBIDDEN):
        raise ManagementError("Choose an eligible four-digit PIN")
    return value[:-1] + str((int(value[-1]) + 2) % 10)


def _text(value: object, *, optional: bool = False) -> bool:
    return value is None and optional or (
        isinstance(value, str) and bool(value.strip())
        and len(value) <= 128 and value.isprintable()
    )


def _identity(value: object) -> bool:
    return type(value) is int and 0 <= value <= 2**31 - 1 or _text(value)


def _literal(value: object) -> bool:
    return value is None or (isinstance(value, str) and len(value) <= 128
                             and (not value or value.isprintable()))


def _hardware(value: object) -> tuple[HardwareIdentity, ...]:
    if value is None:
        return ()
    if not isinstance(value, Mapping) or set(value) != {"lixCu"}:
        raise ManagementError(_UNAVAILABLE)
    identifier = value["lixCu"]
    if identifier is not None and not _identity(identifier):
        raise ManagementError(_UNAVAILABLE)
    return (identifier,)


@dataclass(frozen=True, repr=False)
class UserPinSnapshot:
    """Requested metadata only; no PIN, contacts or hardware serial is accepted."""

    _id: str
    role: str | None
    alias: str | None
    has_pin: bool | None
    app_access: bool | None
    _assignments: tuple[tuple[HardwareIdentity, ...], ...]

    def __post_init__(self) -> None:
        if (
            not _text(self._id) or not _literal(self.role) or not _literal(self.alias)
            or self.has_pin is not None and type(self.has_pin) is not bool
            or self.app_access is not None and type(self.app_access) is not bool
            or type(self._assignments) is not tuple or len(self._assignments) != 4
            or any(type(row) is not tuple or len(row) > 1 or row and row[0] is not None
                   and not _identity(row[0]) for row in self._assignments)
        ):
            raise ManagementError(_UNAVAILABLE)

    @classmethod
    def parse(cls, value: object) -> UserPinSnapshot:
        if not isinstance(value, Mapping) or set(value) != _FIELDS:
            raise ManagementError(_UNAVAILABLE)
        return cls(value["idUser"], value["role"], value["alias"], value["hasPin"],
                   value["appAccess"], tuple(_hardware(value[key]) for key in _HARDWARE))

    @property
    def user_id(self) -> str:
        """Keep the provider identity within the private application boundary."""
        return self._id

    @property
    def editable(self) -> bool:
        return (self.role in _EDIT_ROLES and type(self.has_pin) is bool
                and all(not row or row[0] is not None for row in self._assignments))

    @property
    def assignment_count(self) -> int:
        return sum(bool(row) for row in self._assignments)

    @property
    def hardware_assignments(self) -> tuple[tuple[HardwareIdentity, ...], ...]:
        """Retain the distinction between an empty and an unidentified slot."""
        return self._assignments

    @property
    def preservation_key(self) -> tuple[Any, ...]:
        return self._id, self.role, self.alias, self.app_access, self._assignments


@dataclass(frozen=True, repr=False)
class UserPinRoster:
    """An explicit private collection with no ambiguous installation-user ID."""

    users: tuple[UserPinSnapshot, ...]

    def __post_init__(self) -> None:
        if (type(self.users) is not tuple or len(self.users) > 256
                or any(not isinstance(user, UserPinSnapshot) for user in self.users)
                or len({user.user_id for user in self.users}) != len(self.users)):
            raise ManagementError(_UNAVAILABLE)

    @classmethod
    def parse(cls, value: object) -> UserPinRoster:
        if not isinstance(value, list) or len(value) > 256:
            raise ManagementError(_UNAVAILABLE)
        return cls(tuple(UserPinSnapshot.parse(row) for row in value))

    def find(self, identity: object) -> UserPinSnapshot:
        if _text(identity):
            for user in self.users:
                if user.user_id == identity:
                    return user
        raise ManagementError(_UNAVAILABLE)


@dataclass(frozen=True, repr=False)
class UserPinChange:
    """Only the positive-rollout modern protocol; HA authority is separate.

    A rollout flag selects a wire contract, not actor permission. The owning
    flow must additionally bind current owner, installation, session and user.
    """

    original: UserPinSnapshot
    _desired: str
    modern_rollout: bool

    def __post_init__(self) -> None:
        if (self.modern_rollout is not True or not isinstance(self.original, UserPinSnapshot)
                or not self.original.editable):
            raise ManagementError("Choose an eligible user and a validated PIN protocol")
        derive_user_pin_duress(self._desired)

    def variables(self, current: object) -> dict[str, Any]:
        if not isinstance(current, UserPinSnapshot) or current != self.original:
            raise ManagementError("The user changed; read the current resource before editing")
        duress = derive_user_pin_duress(self._desired)
        return {"userId": self.original.user_id,
                "input": {"code": self._desired, "codeDuress": duress}}

    def preservation_matches(self, current: object) -> bool:
        """Confirm presence and assignments; never claim to compare the PIN value."""
        return (isinstance(current, UserPinSnapshot) and current.has_pin is True
                and current.preservation_key == self.original.preservation_key)


class PinStatus(StrEnum):
    """A provider operation status is distinct from secret-value readback."""

    COMPLETED = "OK"
    WAITING = "WAIT"
    FAILED = "ERROR"

    @classmethod
    def parse(cls, value: object) -> PinStatus:
        if (not isinstance(value, Mapping) or set(value) != {"res", "msg"}
                or not isinstance(value["res"], str)
                or value["msg"] is not None
                and (not isinstance(value["msg"], str) or len(value["msg"]) > 1024)):
            raise ManagementError(_UNAVAILABLE)
        try:
            return cls(value["res"])
        except ValueError:
            raise ManagementError(_UNAVAILABLE) from None


@dataclass(frozen=True, repr=False)
class UserPinDispatch:
    """Keep only a bounded private reference, never provider free-form messages."""

    reference_id: str | None
    operation_completed: bool

    def __post_init__(self) -> None:
        if (type(self.operation_completed) is not bool
                or not _text(self.reference_id, optional=True)
                or self.operation_completed != (self.reference_id is None)):
            raise ManagementError(_UNAVAILABLE)

    @classmethod
    def parse(cls, value: object) -> UserPinDispatch:
        if not isinstance(value, Mapping) or set(value) != {"res", "msg", "referenceId"}:
            raise ManagementError(_UNAVAILABLE)
        status = PinStatus.parse({"res": value["res"], "msg": value["msg"]})
        reference = value["referenceId"]
        if status is PinStatus.FAILED or reference is None and status is not PinStatus.COMPLETED:
            raise ManagementError(_UNAVAILABLE)
        return cls(reference, reference is None)


def pin_poll_delay(counter: object) -> float:
    """Observed pacing with a local 24-request bound and a separately owned deadline."""
    if type(counter) is not int or not 1 <= counter <= len(_DELAYS):
        raise ManagementError(_UNAVAILABLE)
    return _DELAYS[counter - 1]
