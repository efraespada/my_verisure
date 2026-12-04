"""Project reported sensor suspensions without altering protection."""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from hashlib import sha256
import json
import re
from typing import Literal, Protocol, TypedDict

from .device_inventory import InventoryDevice, physical_reference
from .management import LEGACY_PANELS, PARTITION_PANELS, ManagementContext, ManagementError

SENSOR_SUSPENSIONS_UNAVAILABLE = "The Verisure sensor suspensions are unavailable"
_FAMILIES = frozenset({"SR", "QR", "QP", "MG", "MC", "YR", "XR", "YS", "YP", "XP", "MP", "MR"})
_LIMIT = 128
_DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
_LOCAL_DATE = re.compile(r"[0-9]{2}-[0-9]{2}-[0-9]{4}")
_CLOCK = re.compile(r"(?:[01][0-9]|2[0-3]):[0-5][0-9](?::[0-5][0-9])?")
_ZONE = re.compile(r"[A-Z]{2,3}[0-9]{2,16}")


@dataclass(frozen=True, repr=False)
class SuspensionTarget:
    reference: str
    zone: str


def suspension_targets(
    entry_id: str, installation_id: str, devices: Sequence[InventoryDevice],
) -> tuple[SuspensionTarget, ...]:
    candidates = []
    for device in devices:
        code = device.code
        if device.family not in _FAMILIES or code is None or re.fullmatch(r"[0-9]{1,16}", code) is None:
            continue
        number = int(code)
        if number:
            candidates.append((device.family + (f"{number:02}" if number < 10 else code), device))
    identities = Counter(zone for zone, _ in candidates)
    if len(candidates) > _LIMIT:
        return ()
    return tuple(sorted((
        SuspensionTarget(physical_reference(entry_id, installation_id, device), zone)
        for zone, device in candidates if identities[zone] == 1
    ), key=lambda target: target.reference))


@dataclass(frozen=True, repr=False)
class SensorSuspensionsScope:
    binding: str
    targets: tuple[SuspensionTarget, ...]

    @classmethod
    def open(
        cls, context: ManagementContext, session: object, targets: tuple[SuspensionTarget, ...],
    ) -> SensorSuspensionsScope:
        if (context.panel not in LEGACY_PANELS | PARTITION_PANELS or "98" not in context.services
                or not context.capabilities or not isinstance(session, str) or not session):
            raise ManagementError(SENSOR_SUSPENSIONS_UNAVAILABLE)
        roster = [(target.reference, target.zone) for target in targets]
        material = ("sensor-suspensions-v1", context.installation_id, context.panel, context.capabilities, session, roster)
        return cls(sha256(json.dumps(material).encode()).hexdigest(), targets)

    def require_context(self, context: ManagementContext, session: object) -> None:
        if self != self.open(context, session, self.targets):
            raise ManagementError(SENSOR_SUSPENSIONS_UNAVAILABLE)

    def target(self, reference: str | None) -> SuspensionTarget | None:
        if reference is None:
            return None
        for target in self.targets:
            if target.reference == reference:
                return target
        raise ManagementError(SENSOR_SUSPENSIONS_UNAVAILABLE)


class SuspensionRow(TypedDict):
    reference: str | None
    date: str | None
    time: str | None


class SensorSuspensions(TypedDict):
    state: Literal["active", "suspended", "unknown"] | None
    schedules: list[SuspensionRow]
    omitted: int


class SensorSuspensionsRepository(Protocol):
    async def sensor_suspensions(
        self, context: ManagementContext, scope: SensorSuspensionsScope, target: SuspensionTarget | None,
        guard: Callable[[], None],
    ) -> SensorSuspensions:
        ...


def _reported_date(value: object) -> str | None:
    if not isinstance(value, str):
        return None
    if _LOCAL_DATE.fullmatch(value):
        value = "-".join(reversed(value.split("-")))
    if not _DATE.fullmatch(value):
        return None
    try:
        return date.fromisoformat(value).isoformat()
    except ValueError:
        return None


def sensor_suspensions(
    payload: Mapping[str, object], scope: SensorSuspensionsScope, target: SuspensionTarget | None,
) -> SensorSuspensions:
    """Keep the per-device active flag independent of the installation list."""
    rows = payload.get("schList")
    if not isinstance(rows, list) or len(rows) > _LIMIT:
        raise ManagementError(SENSOR_SUSPENSIONS_UNAVAILABLE)
    roster = {device.zone: device.reference for device in scope.targets}
    schedules: list[SuspensionRow] = []
    omitted = 0
    for row in rows:
        zone = row.get("device") if isinstance(row, Mapping) else None
        if not isinstance(zone, str) or not _ZONE.fullmatch(zone):
            omitted += 1
            continue
        if target is not None and zone != target.zone:
            raise ManagementError(SENSOR_SUSPENSIONS_UNAVAILABLE)
        when = row.get("startHour")
        schedules.append({
            "reference": roster.get(zone),
            "date": _reported_date(row.get("startDate")),
            "time": when if isinstance(when, str) and _CLOCK.fullmatch(when) else None,
        })
    state: Literal["active", "suspended", "unknown"] | None = None
    if target is not None:
        active = payload.get("active")
        if omitted == 0 and active is True:
            state = "active"
        elif omitted == 0 and active is False and schedules:
            state = "suspended"
        else:
            state = "unknown"
    return {"state": state, "schedules": schedules, "omitted": omitted}
