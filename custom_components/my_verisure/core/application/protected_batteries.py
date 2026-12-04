"""Private battery observations and fixed read-only source-bound requests.

Generated with ha-integration@aurora-smart-home v1.1.0
https://github.com/tonylofgren/aurora-smart-home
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

from .maintenance import maintenance_id
from .management import LEGACY_PANELS, PARTITION_PANELS, ManagementAction, ManagementContext, ManagementError
from .private_sms import PrivateRequest, RequestSmsVerification, private_time

_EXPIRED = 'Open a new private battery form'
_UNAVAILABLE = 'The private battery observation is unavailable'
_TASK_FIELDS = ('alias', 'name', 'state', 'remainingDays')
_DELIVERY_FIELDS = ('deliveryDeadlineDate', 'courierCompany')
_EVENT_FIELDS = ('date', 'status', 'incident')
_STATE_NAMES = {-1: 'PRE_DIY', 0: 'PROCESSING', 1: 'SENT', 2: 'TIMEOUT', 3: 'RECEIVED',
                4: 'MAINTENANCE_ENDED', 5: 'REMOTE_ASSISTANCE_REQUIRED', 6: 'ASSISTANCE_SCHEDULED', 8: 'PENDING_VALIDATION'}


def _text(value: object, limit: int) -> bool:
    return isinstance(value, str) and 0 < len(value) <= limit and value.isprintable() and bool(value.strip())


def batteries_available(context: object) -> bool:
    return bool(
        isinstance(context, ManagementContext)
        and _text(context.installation_id, 128)
        and isinstance(context.panel, str) and context.panel in LEGACY_PANELS | PARTITION_PANELS
        and _text(context.capabilities, 16384) and isinstance(context.services, Mapping)
        and context.supports(ManagementAction.LIST_BATTERY_REPLACEMENTS, None)
    )


def _binding(context: object, session: object) -> str:
    if not batteries_available(context) or not _text(session, 16384):
        raise ManagementError(_EXPIRED)
    assert isinstance(context, ManagementContext)
    return sha256(json.dumps([context.installation_id, context.panel, context.capabilities, session]).encode()).hexdigest()


@dataclass(frozen=True, repr=False)
class BatteryScope:
    binding: str
    instance: str
    installation_id: str
    opened_at: float
    deadline: float

    def __post_init__(self) -> None:
        if (
            not isinstance(self.binding, str) or re.fullmatch(r'[a-f0-9]{64}', self.binding) is None
            or not isinstance(self.instance, str) or re.fullmatch(r'[a-f0-9]{32}', self.instance) is None
            or not _text(self.installation_id, 128)
            or private_time(self.deadline, _EXPIRED) != private_time(self.opened_at, _EXPIRED) + 300
        ):
            raise ManagementError(_EXPIRED)

    def require_context(self, context: object, session: object) -> None:
        if not isinstance(context, ManagementContext) or context.installation_id != self.installation_id or self.binding != _binding(context, session):
            raise ManagementError(_EXPIRED)


class BatteryAuthority:
    """Registry identity cannot be cloned into authority for a tracking packet."""

    def __init__(self) -> None:
        self._active: dict[str, BatteryScope] = {}

    def _purge(self, now: float) -> None:
        self._active = {k: v for k, v in self._active.items() if now < v.deadline}

    def open(self, context: object, session: object, *, now: float) -> BatteryScope:
        current = private_time(now, _EXPIRED)
        self._purge(current)
        binding = _binding(context, session)
        assert isinstance(context, ManagementContext)
        if len(self._active) >= 64:
            raise ManagementError('Close an existing private battery form')
        scope = BatteryScope(binding, uuid4().hex, context.installation_id, current, current + 300)
        self._active[scope.instance] = scope
        return scope

    def require(self, scope: object, context: object, session: object, *, now: float) -> None:
        current = private_time(now, _EXPIRED)
        self._purge(current)
        if not isinstance(scope, BatteryScope) or self._active.get(scope.instance) is not scope or not scope.opened_at <= current < scope.deadline:
            raise ManagementError(_EXPIRED)
        scope.require_context(context, session)

    def release(self, scope: object) -> None:
        if isinstance(scope, BatteryScope) and self._active.get(scope.instance) is scope:
            self._active.pop(scope.instance)


def _bounded(value: object) -> Mapping[str, Any]:
    if not isinstance(value, Mapping):
        raise ManagementError(_UNAVAILABLE)
    try:
        if len(json.dumps(dict(value), allow_nan=False).encode()) > 2**20:
            raise ValueError
    except (ValueError, TypeError, RecursionError, OverflowError):
        raise ManagementError(_UNAVAILABLE) from None
    return value


def _scalar(value: object) -> bool:
    if value is None or type(value) is bool:
        return True
    if type(value) is int or type(value) is float:
        return -2**53 < value < 2**53 and math.isfinite(value)
    return isinstance(value, str) and len(value) <= 256


def _require_fields(value: object, names: tuple[str, ...]) -> None:
    if (
        type(value) is not tuple or len(value) > len(names)
        or any(type(pair) is not tuple or len(pair) != 2 or not isinstance(pair[0], str)
               or pair[0] not in names or not _scalar(pair[1]) for pair in value)
        or len(dict(value)) != len(value)
    ):
        raise ManagementError(_UNAVAILABLE)


def _fields(value: Mapping[str, Any], names: tuple[str, ...]) -> tuple[tuple[str, Any], ...]:
    return tuple((name, value[name]) for name in names if name in value)


@dataclass(frozen=True, repr=False)
class BatterySnapshot:
    scope: BatteryScope
    identity: str | None
    _details: tuple[tuple[str, Any], ...]

    def __post_init__(self) -> None:
        if not isinstance(self.scope, BatteryScope):
            raise ManagementError(_EXPIRED)
        if self.identity is not None and (not isinstance(self.identity, str) or maintenance_id(self.identity) != self.identity):
            raise ManagementError(_UNAVAILABLE)
        _require_fields(self._details, _TASK_FIELDS)

    @classmethod
    def parse(cls, scope: BatteryScope, value: object) -> BatterySnapshot:
        row = _bounded(value)
        return cls(scope, maintenance_id(row.get('idMant')), _fields(row, _TASK_FIELDS))

    def details(self) -> dict[str, Any]:
        return dict(self._details)

    @property
    def trackable(self) -> bool:
        state = self.details().get('state')
        return self.identity is not None and type(state) is int and state in (1, 2, 3)

    @property
    def state_name(self) -> str | None:
        state = self.details().get('state')
        return _STATE_NAMES.get(state) if type(state) is int else None


@dataclass(frozen=True, repr=False)
class BatteryRoster:
    scope: BatteryScope
    tasks: tuple[BatterySnapshot, ...] | None
    non_digital_count: int | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.scope, BatteryScope):
            raise ManagementError(_EXPIRED)
        if self.tasks is not None and (type(self.tasks) is not tuple or len(self.tasks) > 256 or any(not isinstance(row, BatterySnapshot) or row.scope is not self.scope for row in self.tasks)):
            raise ManagementError(_UNAVAILABLE)
        if self.non_digital_count is not None and (type(self.non_digital_count) is not int or not 0 <= self.non_digital_count <= 256):
            raise ManagementError(_UNAVAILABLE)

    @classmethod
    def parse(cls, scope: BatteryScope, value: object) -> BatteryRoster:
        row = _bounded(value)
        if row.get('res') != 'OK':
            raise ManagementError(_UNAVAILABLE)
        tasks = row.get('DIYList')
        if tasks is not None and (not isinstance(tasks, list) or len(tasks) > 256):
            raise ManagementError(_UNAVAILABLE)
        non_digital = row.get('noDigitalDIYList')
        if non_digital is not None and (not isinstance(non_digital, list) or len(non_digital) > 256 or any(not isinstance(v, Mapping) for v in non_digital)):
            raise ManagementError(_UNAVAILABLE)
        return cls(scope, None if tasks is None else tuple(BatterySnapshot.parse(scope, v) for v in tasks), None if non_digital is None else len(non_digital))

    def find(self, identity: str) -> BatterySnapshot | None:
        matches = [row for row in self.tasks or () if row.identity == identity]
        return matches[0] if len(matches) == 1 else None

    def eligible(self, selected: object) -> bool:
        return isinstance(selected, BatterySnapshot) and selected.trackable and self.find(str(selected.identity)) is selected


@dataclass(frozen=True, repr=False)
class BatteryRequest(PrivateRequest):
    scope: BatteryScope
    phase: str
    original: BatterySnapshot | None = None
    target: str | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.scope, BatteryScope):
            raise ManagementError(_EXPIRED)
        if self.phase not in ('list', 'check', 'recheck', 'delivery', 'history'):
            raise ManagementError(_UNAVAILABLE)
        if self.phase == 'list':
            if self.original is not None or self.target is not None:
                raise ManagementError(_UNAVAILABLE)
        elif not isinstance(self.original, BatterySnapshot) or self.original.scope is not self.scope or not self.original.trackable:
            raise ManagementError(_UNAVAILABLE)
        elif (self.phase in ('check', 'recheck') and self.target not in ('delivery', 'history')) or (self.phase in ('delivery', 'history') and self.target is not None):
            raise ManagementError(_UNAVAILABLE)

    @property
    def root(self) -> str:
        return {'delivery': 'xSDiyGetBatteriesTracking', 'history': 'xSDiyGetBatteriesTrackingDetails'}.get(self.phase, 'xSDiyList')

    @property
    def variables(self) -> dict[str, Any]:
        return {'maintenanceId': self.original.identity} if self.phase in ('delivery', 'history') and self.original is not None else {}


@dataclass(frozen=True, repr=False)
class BatteryDelivery:
    scope: BatteryScope
    identity: str
    _details: tuple[tuple[str, Any], ...]

    def __post_init__(self) -> None:
        if not isinstance(self.scope, BatteryScope) or not isinstance(self.identity, str) or maintenance_id(self.identity) != self.identity:
            raise ManagementError(_UNAVAILABLE)
        _require_fields(self._details, _DELIVERY_FIELDS)

    @classmethod
    def parse(cls, packet: BatteryRequest, value: object) -> BatteryDelivery:
        row = _bounded(value)
        if packet.phase != 'delivery' or packet.original is None or row.get('res') != 'OK' or maintenance_id(row.get('maintenanceId')) != packet.original.identity:
            raise ManagementError(_UNAVAILABLE)
        return cls(packet.scope, str(packet.original.identity), _fields(row, _DELIVERY_FIELDS))

    def details(self) -> dict[str, Any]:
        return dict(self._details)


@dataclass(frozen=True, repr=False)
class BatteryEvent:
    _details: tuple[tuple[str, Any], ...]

    def __post_init__(self) -> None:
        _require_fields(self._details, _EVENT_FIELDS)

    def details(self) -> dict[str, Any]:
        return dict(self._details)


@dataclass(frozen=True, repr=False)
class BatteryHistory:
    scope: BatteryScope
    identity: str
    events: tuple[BatteryEvent, ...] | None

    def __post_init__(self) -> None:
        if not isinstance(self.scope, BatteryScope) or not isinstance(self.identity, str) or maintenance_id(self.identity) != self.identity:
            raise ManagementError(_UNAVAILABLE)
        if self.events is not None and (type(self.events) is not tuple or len(self.events) > 256 or any(not isinstance(v, BatteryEvent) for v in self.events)):
            raise ManagementError(_UNAVAILABLE)

    @classmethod
    def parse(cls, packet: BatteryRequest, value: object) -> BatteryHistory:
        row = _bounded(value)
        if packet.phase != 'history' or packet.original is None or 'res' in row and row['res'] != 'OK':
            raise ManagementError(_UNAVAILABLE)
        events = row.get('tracking')
        if events is not None and (not isinstance(events, list) or len(events) > 256):
            raise ManagementError(_UNAVAILABLE)
        return cls(packet.scope, str(packet.original.identity), None if events is None else tuple(BatteryEvent(_fields(_bounded(v), _EVENT_FIELDS)) for v in events))


class BatteryVerification(RequestSmsVerification):
    request_type = BatteryRequest
    context_name = 'battery'


class BatteryVerificationRequired(ManagementError):
    def __init__(self, verification: BatteryVerification) -> None:
        super().__init__('Choose a private battery verification destination')
        self.verification = verification


class BatteryInterventionRequired(ManagementError):
    """A native or unusable proof has no alternative SMS path."""
