"""Private field-visit observations, fixed intents and nominal SMS packets.

No calendar, DIY route, support contact, address or technician-link authority is
derived from these types. The HA owner adapter owns current actor admission.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from hashlib import sha256
import json
import math
import re
from typing import Any
from uuid import uuid4

from .maintenance import (
    AppointmentIntent, appointment_date, appointment_reference,
    appointment_revision, appointment_slot, maintenance_id, slot_clock,
)
from .management import (
    LEGACY_PANELS, PARTITION_PANELS, ManagementAction, ManagementContext,
    ManagementError,
)
from .private_sms import PrivateRequest, RequestSmsVerification, private_time

_EXPIRED = "Open a new private maintenance form"
_UNAVAILABLE = "The private maintenance observation is unavailable"
_FIELDS = ("date", "slot", "duration", "type", "suspended")
_CHANGES = (ManagementAction.SCHEDULE_MAINTENANCE, ManagementAction.CANCEL_MAINTENANCE)


def _text(value: object, limit: int) -> bool:
    return isinstance(value, str) and 0 < len(value) <= limit and value.isprintable()


def visits_available(context: object) -> bool:
    return bool(
        isinstance(context, ManagementContext)
        and _text(context.installation_id, 128)
        and context.installation_id.strip()
        and isinstance(context.panel, str)
        and context.panel in LEGACY_PANELS | PARTITION_PANELS
        and _text(context.capabilities, 16384)
        and context.capabilities.strip()
        and isinstance(context.services, Mapping)
    )


def _binding(context: object, session: object) -> str:
    if not visits_available(context) or not _text(session, 16384) or not str(session).strip():
        raise ManagementError(_EXPIRED)
    assert isinstance(context, ManagementContext)
    return sha256(json.dumps([
        context.installation_id, context.panel, context.capabilities, session,
        context.supports(ManagementAction.SCHEDULE_MAINTENANCE, None),
    ]).encode()).hexdigest()


@dataclass(frozen=True, repr=False)
class VisitScope:
    """An original five-minute entry/session lease; identity is registry checked."""

    binding: str
    instance: str
    installation_id: str
    can_manage: bool
    opened_at: float
    deadline: float

    def __post_init__(self) -> None:
        if (
            not isinstance(self.binding, str) or re.fullmatch(r"[a-f0-9]{64}", self.binding) is None
            or not isinstance(self.instance, str) or re.fullmatch(r"[a-f0-9]{32}", self.instance) is None
            or not _text(self.installation_id, 128) or type(self.can_manage) is not bool
            or private_time(self.deadline, _EXPIRED) != private_time(self.opened_at, _EXPIRED) + 300
        ):
            raise ManagementError(_EXPIRED)

    def require_context(self, context: object, session: object) -> None:
        if (
            not isinstance(context, ManagementContext)
            or self.installation_id != context.installation_id
            or self.can_manage is not context.supports(ManagementAction.SCHEDULE_MAINTENANCE, None)
            or self.binding != _binding(context, session)
        ):
            raise ManagementError(_EXPIRED)


class VisitAuthority:
    """A dispatched change revokes other registered observations for this entry."""

    def __init__(self) -> None:
        self._active: dict[str, VisitScope] = {}

    def _purge(self, now: float) -> None:
        self._active = {
            key: scope for key, scope in self._active.items() if now < scope.deadline
        }

    def open(self, context: object, session: object, *, now: float) -> VisitScope:
        current = private_time(now, _EXPIRED)
        self._purge(current)
        binding = _binding(context, session)
        assert isinstance(context, ManagementContext)
        if len(self._active) >= 64:
            raise ManagementError("Close an existing private maintenance form")
        scope = VisitScope(
            binding, uuid4().hex, context.installation_id,
            context.supports(ManagementAction.SCHEDULE_MAINTENANCE, None),
            current, current + 300,
        )
        self._active[scope.instance] = scope
        return scope

    def require(self, scope: object, context: object, session: object, *, now: float) -> None:
        current = private_time(now, _EXPIRED)
        self._purge(current)
        if (
            not isinstance(scope, VisitScope)
            or self._active.get(scope.instance) is not scope
            or not scope.opened_at <= current < scope.deadline
        ):
            raise ManagementError(_EXPIRED)
        scope.require_context(context, session)

    def claim(self, scope: VisitScope, context: object, session: object, *, now: float) -> None:
        self.require(scope, context, session, now=now)
        if not scope.can_manage:
            raise ManagementError("Maintenance changes are unavailable")
        self._active = {scope.instance: scope}

    def release(self, scope: VisitScope) -> None:
        if self._active.get(scope.instance) is scope:
            del self._active[scope.instance]


def _bounded(value: object) -> Mapping[str, Any]:
    if not isinstance(value, Mapping):
        raise ManagementError(_UNAVAILABLE)
    try:
        size = len(json.dumps(dict(value), ensure_ascii=False, allow_nan=False).encode())
    except (ValueError, TypeError, RecursionError):
        raise ManagementError(_UNAVAILABLE) from None
    if size > 2**20:
        raise ManagementError(_UNAVAILABLE)
    return value


def _scalar(value: object) -> bool:
    if value is None or type(value) is bool:
        return True
    if type(value) is int or type(value) is float:
        return -2**53 < value < 2**53 and math.isfinite(value)
    return isinstance(value, str) and len(value) <= 128


@dataclass(frozen=True, repr=False)
class VisitSnapshot:
    """Immutable known scalar fields, with omission and explicit null preserved."""

    identity: str
    _details: tuple[tuple[str, Any], ...]

    def __post_init__(self) -> None:
        if (
            not isinstance(self.identity, str)
            or maintenance_id(self.identity) != self.identity
            or type(self._details) is not tuple
            or len(self._details) > len(_FIELDS)
            or any(
                type(pair) is not tuple or len(pair) != 2
                or not isinstance(pair[0], str) or pair[0] not in _FIELDS
                or not _scalar(pair[1]) for pair in self._details
            )
            or len(dict(self._details)) != len(self._details)
        ):
            raise ManagementError(_UNAVAILABLE)

    @classmethod
    def parse(cls, value: object) -> VisitSnapshot:
        row = _bounded(value)
        identifier = maintenance_id(row.get("id"))
        if identifier is None:
            raise ManagementError(_UNAVAILABLE)
        return cls(identifier, tuple((field, row[field]) for field in _FIELDS if field in row))

    def details(self) -> dict[str, Any]:
        return dict(self._details)

    def revision(self, installation_id: str) -> str | None:
        return appointment_revision(installation_id, {"id": self.identity, **self.details()})

    @property
    def unscheduled(self) -> bool:
        details = self.details()
        return all(key in details and details[key] is None for key in ("date", "slot"))


@dataclass(frozen=True, repr=False)
class VisitRoster:
    """Null/unavailable and a confirmed empty collection are different results."""

    scope: VisitScope
    visits: tuple[VisitSnapshot, ...] | None

    def __post_init__(self) -> None:
        if not isinstance(self.scope, VisitScope):
            raise ManagementError(_EXPIRED)
        if self.visits is not None and (
            type(self.visits) is not tuple or len(self.visits) > 256
            or any(not isinstance(visit, VisitSnapshot) for visit in self.visits)
            or len({visit.identity for visit in self.visits}) != len(self.visits)
        ):
            raise ManagementError("The private maintenance list is ambiguous")

    @classmethod
    def parse(cls, scope: VisitScope, value: object) -> VisitRoster:
        result = _bounded(value)
        if result.get("res") != "OK" or "maintenances" not in result:
            raise ManagementError(_UNAVAILABLE)
        rows = result["maintenances"]
        if rows is None:
            return cls(scope, None)
        if not isinstance(rows, list) or len(rows) > 256:
            raise ManagementError(_UNAVAILABLE)
        visits = tuple(VisitSnapshot.parse(row) for row in rows)
        return cls(scope, visits)

    def find(self, identity: str) -> VisitSnapshot | None:
        if self.visits is None:
            raise ManagementError(_UNAVAILABLE)
        return next((visit for visit in self.visits if visit.identity == identity), None)


@dataclass(frozen=True, repr=False)
class VisitCapacity:
    """Only offers from this exact scoped resource/baseline can build its write."""

    scope: VisitScope
    original: VisitSnapshot
    date_from: str
    high: tuple[tuple[str, str], ...] | None
    low: tuple[tuple[str, str], ...] | None

    def __post_init__(self) -> None:
        if (
            not isinstance(self.scope, VisitScope) or not self.scope.can_manage
            or not isinstance(self.original, VisitSnapshot)
            or self.original.revision(self.scope.installation_id) is None
        ):
            raise ManagementError(_EXPIRED)
        appointment_date(self.date_from)
        for rows in (self.high, self.low):
            if rows is None:
                continue
            if type(rows) is not tuple or len(rows) > 256:
                raise ManagementError(_UNAVAILABLE)
            for pair in rows:
                if type(pair) is not tuple or len(pair) != 2:
                    raise ManagementError(_UNAVAILABLE)
                appointment_date(pair[0])
                appointment_slot(pair[1])

    @classmethod
    def parse(cls, scope: VisitScope, original: VisitSnapshot, date_from: str,
              value: object) -> VisitCapacity:
        result = _bounded(value)
        if result.get("res") != "OK" or not isinstance(result.get("maintenance"), Mapping):
            raise ManagementError(_UNAVAILABLE)
        maintenance = result["maintenance"]
        priorities: list[tuple[tuple[str, str], ...] | None] = []
        for field in ("highPrio", "lowPrio"):
            rows = maintenance.get(field)
            if rows is None:
                priorities.append(None)
                continue
            if not isinstance(rows, list) or len(rows) > 256:
                raise ManagementError(_UNAVAILABLE)
            offers = []
            for row in rows:
                if not isinstance(row, Mapping):
                    raise ManagementError(_UNAVAILABLE)
                offers.append((appointment_date(row.get("date")), appointment_slot(row.get("slot"))))
            priorities.append(tuple(offers))
        return cls(scope, original, appointment_date(date_from), *priorities)

    @property
    def complete(self) -> bool:
        return self.high is not None and self.low is not None

    def contains(self, visit_date: str, slot: str) -> bool:
        return (visit_date, slot) in (*(self.high or ()), *(self.low or ()))


@dataclass(frozen=True, repr=False)
class VisitChange:
    """One confirmed field booking/cancellation with an immutable observed visit."""

    installation_id: str
    original: VisitSnapshot
    action: ManagementAction
    intent: AppointmentIntent
    confirmed: bool

    def __post_init__(self) -> None:
        if (
            not _text(self.installation_id, 128)
            or not isinstance(self.original, VisitSnapshot)
            or not isinstance(self.action, ManagementAction) or self.action not in _CHANGES
            or not isinstance(self.intent, AppointmentIntent) or self.confirmed is not True
            or self.original.revision(self.installation_id) is None
        ):
            raise ManagementError("Choose a readable eligible maintenance visit")
        expected = AppointmentIntent.parse(self.action, {
            "appointment_ref": appointment_reference(self.installation_id, self.original.identity),
            "expected_revision": self.original.revision(self.installation_id),
            "date": self.intent.date, "slot": self.intent.slot,
            "reason": self.intent.reason, "confirm": True,
        })
        if expected != self.intent:
            raise ManagementError("Use the observed maintenance visit")

    @classmethod
    def create(cls, scope: VisitScope, original: VisitSnapshot,
               action: ManagementAction, values: Mapping[str, Any]) -> VisitChange:
        if not isinstance(scope, VisitScope) or not scope.can_manage:
            raise ManagementError("Maintenance changes are unavailable")
        return cls(scope.installation_id, original, action, AppointmentIntent.parse(action, values), True)

    def validate(self, current: object) -> VisitSnapshot:
        if (
            not isinstance(current, VisitSnapshot) or current.identity != self.original.identity
            or current.revision(self.installation_id) != self.intent.expected_revision
        ):
            raise ManagementError("The selected maintenance appointment changed")
        return current

    def matches(self, current: VisitSnapshot | None) -> bool:
        if self.action is ManagementAction.CANCEL_MAINTENANCE:
            return current is None or current.unscheduled
        if current is None or current.revision(self.installation_id) is None:
            return False
        fields = current.details()
        return (
            fields.get("date") == self.intent.date
            and slot_clock(appointment_slot(fields.get("slot"))) == slot_clock(self.intent.slot or "")
        )

    def variables(self, scope: VisitScope, current: object,
                  capacity: VisitCapacity | None) -> dict[str, Any]:
        selected = self.validate(current)
        if scope.installation_id != self.installation_id or not scope.can_manage or self.matches(selected):
            raise ManagementError("No maintenance change is available")
        fields: dict[str, Any] = {"maintenanceId": selected.identity}
        if self.action is ManagementAction.CANCEL_MAINTENANCE:
            if capacity is not None:
                raise ManagementError(_EXPIRED)
            return {**fields, "reason": self.intent.reason}
        if (
            not isinstance(capacity, VisitCapacity) or capacity.scope is not scope
            or capacity.original.identity != selected.identity
            or capacity.original.revision(self.installation_id) != self.intent.expected_revision
            or capacity.date_from != self.intent.date
            or not capacity.contains(self.intent.date or "", self.intent.slot or "")
        ):
            raise ManagementError("The selected appointment slot is no longer available")
        return {**fields, "date": self.intent.date, "slot": self.intent.slot}


@dataclass(frozen=True, repr=False)
class VisitRequest(PrivateRequest):
    """List, capacity, preflight, write and readback each own their exact proof."""

    scope: VisitScope
    phase: str
    edit: VisitChange | None = None
    original: VisitSnapshot | None = None
    capacity: VisitCapacity | None = None
    date_from: str | None = None

    def __post_init__(self) -> None:
        if (
            not isinstance(self.scope, VisitScope) or not isinstance(self.phase, str)
            or self.phase not in ("read", "capacity", "preflight", "preflight_slots", "write", "readback")
        ):
            raise ManagementError(_EXPIRED)
        if self.phase in ("read", "capacity"):
            if self.edit is not None:
                raise ManagementError(_EXPIRED)
        elif not isinstance(self.edit, VisitChange) or self.edit.installation_id != self.scope.installation_id:
            raise ManagementError(_EXPIRED)
        if self.phase in ("capacity", "preflight_slots", "write"):
            if (
                not self.scope.can_manage or not isinstance(self.original, VisitSnapshot)
                or self.original.revision(self.scope.installation_id) is None
            ):
                raise ManagementError(_EXPIRED)
        elif self.original is not None:
            raise ManagementError(_EXPIRED)
        if self.phase == "capacity":
            appointment_date(self.date_from)
        elif self.date_from is not None:
            raise ManagementError(_EXPIRED)
        if self.phase != "write" and self.capacity is not None:
            raise ManagementError(_EXPIRED)
        if self.phase == "preflight_slots":
            assert self.edit is not None
            if self.edit.action is not ManagementAction.SCHEDULE_MAINTENANCE:
                raise ManagementError(_EXPIRED)
            self.edit.validate(self.original)
        if self.phase == "write":
            assert self.edit is not None
            self.edit.variables(self.scope, self.original, self.capacity)

    @property
    def root(self) -> str:
        if self.phase == "write":
            assert self.edit is not None
            return "xSScheduleAppointment" if self.edit.action is ManagementAction.SCHEDULE_MAINTENANCE else "xSCancelAppointment"
        return "xSAppointmentCapacity" if self.phase in ("capacity", "preflight_slots") else "xSListAppointment"

    @property
    def variables(self) -> dict[str, Any]:
        if self.phase == "write":
            assert self.edit is not None
            return self.edit.variables(self.scope, self.original, self.capacity)
        if self.phase in ("capacity", "preflight_slots"):
            assert self.original is not None
            start = self.date_from if self.phase == "capacity" else self.edit.intent.date if self.edit is not None else None
            return {"maintenanceId": self.original.identity, "dateFrom": start}
        return {}


@dataclass(frozen=True, repr=False)
class VisitWriteAccepted:
    """One mutation ACK; only a separate authoritative list can confirm it."""

    scope: VisitScope


class VisitVerification(RequestSmsVerification):
    request_type = VisitRequest
    context_name = "maintenance"


class VisitVerificationRequired(ManagementError):
    def __init__(self, verification: VisitVerification) -> None:
        super().__init__("Verisure requires SMS for this private maintenance request")
        self.verification = verification


class VisitInterventionRequired(ManagementError):
    """Native proof stays in the official app; no phone/SMS fallback is implied."""
