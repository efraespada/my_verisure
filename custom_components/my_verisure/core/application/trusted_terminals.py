"""Private bounded terminal inventory; a read never grants or changes trust.

Generated with ha-integration@aurora-smart-home v1.1.0
https://github.com/tonylofgren/aurora-smart-home
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from hashlib import sha256
import json
import math
from typing import Any, TypeGuard
from uuid import uuid4

from .management import LEGACY_PANELS, PARTITION_PANELS, ManagementContext, ManagementError
from .private_sms import PrivateRequest, RequestSmsVerification, private_time

_UNAVAILABLE = "The private terminal inventory is unavailable"
_EXPIRED = "Open a new private terminal form"
_TEXT = ("alias", "name", "brand", "OSVersion")
_RAW = ("status", "biometric", "timeStampLastAccess", "authorizationDate", "expirationDate")


def _text(value: object, limit: int = 128) -> TypeGuard[str]:
    return isinstance(value, str) and len(value) <= limit and (not value or value.isprintable())


def terminals_available(context: object) -> bool:
    """Use current typed owner-context service grants, never roster dates."""
    return bool(isinstance(context, ManagementContext)
        and _text(context.installation_id) and context.installation_id.strip()
        and isinstance(context.panel, str) and context.panel in LEGACY_PANELS | PARTITION_PANELS
        and _text(context.capabilities, 16384) and context.capabilities.strip()
        and isinstance(context.services, Mapping) and "93" in context.services)


def _binding(context: object, session: object) -> str:
    if not terminals_available(context) or not _text(session, 16384) or not session.strip():
        raise ManagementError(_EXPIRED)
    assert isinstance(context, ManagementContext)
    return sha256(json.dumps([context.installation_id, context.panel, context.capabilities, session]).encode()).hexdigest()


@dataclass(frozen=True, repr=False)
class TerminalScope:
    """Only a digest of the session is retained in this five-minute lease."""

    binding: str
    instance: str
    opened_at: float
    deadline: float

    def require_context(self, context: object, session: object) -> None:
        if self.binding != _binding(context, session):
            raise ManagementError(_EXPIRED)


class TerminalAuthority:
    """Cancellation, restart and substituted lease objects cannot reopen a read."""

    def __init__(self) -> None:
        self._active: dict[str, TerminalScope] = {}

    def _purge(self, now: float) -> None:
        self._active = {key: scope for key, scope in self._active.items() if now < scope.deadline}

    def open(self, context: object, session: object, *, now: float) -> TerminalScope:
        current = private_time(now, _EXPIRED)
        self._purge(current)
        if len(self._active) >= 64:
            raise ManagementError("Close an existing private terminal form")
        scope = TerminalScope(_binding(context, session), uuid4().hex, current, current + 300)
        self._active[scope.instance] = scope
        return scope

    def require(self, scope: object, context: object, session: object, *, now: float) -> None:
        current = private_time(now, _EXPIRED)
        self._purge(current)
        if (not isinstance(scope, TerminalScope) or self._active.get(scope.instance) is not scope
                or not scope.opened_at <= current < scope.deadline):
            raise ManagementError(_EXPIRED)
        scope.require_context(context, session)

    def release(self, scope: TerminalScope) -> None:
        if self._active.get(scope.instance) is scope:
            del self._active[scope.instance]


@dataclass(frozen=True, repr=False)
class TerminalRecord:
    """Literal data only; no inferred authorization or current-device identity."""

    uuid: str
    _details: tuple[tuple[str, Any], ...]

    def details(self) -> dict[str, Any]:
        return dict(self._details)


@dataclass(frozen=True, repr=False)
class TerminalRoster:
    """A null collection stays distinct from a successful empty roster."""

    devices: tuple[TerminalRecord, ...] | None

    @classmethod
    def parse(cls, value: object) -> TerminalRoster:
        if not isinstance(value, Mapping) or value.get("res") != "OK" or "devices" not in value:
            raise ManagementError(_UNAVAILABLE)
        try:
            size = len(json.dumps(dict(value), ensure_ascii=False, allow_nan=False).encode())
        except (ValueError, TypeError):
            raise ManagementError(_UNAVAILABLE) from None
        if size > 2**20:
            raise ManagementError(_UNAVAILABLE)
        rows = value["devices"]
        if rows is None:
            return cls(None)
        if not isinstance(rows, list) or len(rows) > 256:
            raise ManagementError(_UNAVAILABLE)
        records = []
        seen: set[str] = set()
        for row in rows:
            if (not isinstance(row, Mapping) or not {"uuid", *_TEXT, *_RAW} <= row.keys()
                    or not _text(identifier := row.get("uuid")) or not identifier.strip() or identifier in seen):
                raise ManagementError(_UNAVAILABLE)
            seen.add(identifier)
            for field in _TEXT:
                if row[field] is not None and not _text(row[field]):
                    raise ManagementError(_UNAVAILABLE)
            for field in _RAW:
                item = row[field]
                valid = (item is None or _text(item)
                    or type(item) is bool and field in ("status", "biometric")
                    or type(item) in (int, float) and abs(item) <= 2**53 and math.isfinite(item))
                if not valid:
                    raise ManagementError(_UNAVAILABLE)
            records.append(TerminalRecord(identifier, tuple((field, row[field]) for field in (*_TEXT, *_RAW))))
        return cls(tuple(records))


@dataclass(frozen=True, repr=False)
class TerminalRequest(PrivateRequest):
    """This nominal family has exactly one fixed read and no mutation builder."""

    scope: TerminalScope

    def __post_init__(self) -> None:
        if not isinstance(self.scope, TerminalScope):
            raise ManagementError(_EXPIRED)

    @property
    def root(self) -> str:
        return "xSGetTrustedDevices"

    @property
    def variables(self) -> dict[str, Any]:
        return {}


class TerminalVerification(RequestSmsVerification):
    """One ordinary SMS challenge belongs to this exact private read packet."""

    request_type = TerminalRequest
    context_name = "terminal"


class TerminalVerificationRequired(ManagementError):
    """Expose only private masked choices to the interactive adapter."""

    def __init__(self, verification: TerminalVerification) -> None:
        super().__init__("Verisure requires private terminal verification")
        self.verification = verification


class TerminalInterventionRequired(ManagementError):
    """The provider requires an unsupported native proof; no SMS fallback."""
