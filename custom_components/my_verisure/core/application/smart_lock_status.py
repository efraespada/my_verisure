"""Project Verisure's reported lock state for an entitled physical roster."""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, timezone
from hashlib import sha256
import json
import re
from typing import Protocol, TypedDict

from .device_inventory import InventoryDevice, physical_reference
from .management import LEGACY_PANELS, PARTITION_PANELS, ManagementContext, ManagementError


SMART_LOCK_STATUS_UNAVAILABLE = "The Verisure smart lock status is unavailable"
_LIMIT = 64
_CODE = re.compile(r"[0-9]{1,3}")
_DEVICE_ID = re.compile(r"(?:DR)?([0-9]{1,3})")
_EPOCH_MILLISECONDS = re.compile(r"[1-9][0-9]{12}")
_STATES = {
    "0": "unknown", "1": "unlocked", "2": "locked", "3": "blocked", "4": "busy",
    "5": "connection_error", "6": "battery_error", "7": "timeout",
}


@dataclass(frozen=True, repr=False)
class SmartLockTarget:
    reference: str
    slot: int
    alias: str | None
    device_id: str
    identity: tuple[str, str, str] | None = None


def smart_lock_targets(
    entry_id: str, installation_id: str, devices: Sequence[InventoryDevice],
) -> tuple[SmartLockTarget, ...]:
    """Use the inventory code, with inactive devices included in collision checks."""
    locks = [device for device in devices if device.family == "DR"]
    if len(locks) > _LIMIT:
        return ()
    candidates = [(int(device.code), device.code, device) for device in locks if device.code and _CODE.fullmatch(device.code)]
    counts = Counter(slot for slot, _, _ in candidates)
    return tuple(sorted((
        SmartLockTarget(physical_reference(entry_id, installation_id, device), slot, _valid_alias(device.alias), device_id, device.identity)
        for slot, device_id, device in candidates if slot and device.active and counts[slot] == 1
    ), key=lambda row: row.slot))


def _valid_alias(value: str | None) -> str | None:
    return value if value and len(value) <= 128 and value.isprintable() else None


@dataclass(frozen=True, repr=False)
class SmartLockStatusScope:
    binding: str
    targets: tuple[SmartLockTarget, ...]

    @classmethod
    def open(
        cls, context: ManagementContext, session: object, targets: tuple[SmartLockTarget, ...],
    ) -> SmartLockStatusScope:
        if (context.panel not in LEGACY_PANELS | PARTITION_PANELS or not {"519", "52"} <= context.services.keys()
                or not context.capabilities or not targets or not isinstance(session, str) or not session):
            raise ManagementError(SMART_LOCK_STATUS_UNAVAILABLE)
        roster = [(target.reference, target.slot, target.alias) for target in targets]
        material = ("smart-lock-status-v1", context.installation_id, context.panel, context.capabilities, session, roster)
        return cls(sha256(json.dumps(material).encode()).hexdigest(), targets)

    def require_context(self, context: ManagementContext, session: object) -> None:
        if self != self.open(context, session, self.targets):
            raise ManagementError(SMART_LOCK_STATUS_UNAVAILABLE)


class SmartLockStatus(TypedDict):
    alias: str | None
    state: str
    reported_at: str | None


class SmartLockStatusRepository(Protocol):
    async def smart_lock_status(
        self, context: ManagementContext, scope: SmartLockStatusScope, guard: Callable[[], None],
    ) -> list[SmartLockStatus]:
        ...


def _timestamp(value: object) -> str | None:
    if type(value) is int:
        value = str(value) if 10**12 <= value < 10**13 else None
    if not isinstance(value, str) or _EPOCH_MILLISECONDS.fullmatch(value) is None:
        return None
    seconds, milliseconds = divmod(int(value), 1000)
    return datetime.fromtimestamp(seconds, timezone.utc).replace(microsecond=milliseconds * 1000).isoformat(timespec="milliseconds")


def _observation(target: SmartLockTarget, row: Mapping[str, object] | None) -> SmartLockStatus:
    if row is not None:
        code = row.get("lockStatus")
        if type(code) is int and 0 <= code <= 7:
            code = str(code)
        if isinstance(code, str) and (state := _STATES.get(code)) is not None:
            return {"alias": target.alias, "state": state, "reported_at": _timestamp(row.get("statusTimestamp"))}
    return {"alias": target.alias, "state": "unknown", "reported_at": None}


def smart_lock_status(payload: Mapping[str, object], scope: SmartLockStatusScope) -> list[SmartLockStatus]:
    """Use exact normalized identities and never infer state from absent telemetry."""
    rows = payload.get("smartlockInfo")
    if rows is None:
        rows = []
    if not isinstance(rows, list) or len(rows) > _LIMIT:
        raise ManagementError(SMART_LOCK_STATUS_UNAVAILABLE)
    slots = {target.slot for target in scope.targets}
    by_slot: dict[int, Mapping[str, object] | None] = {}
    for row in rows:
        identity = row.get("deviceId") if isinstance(row, Mapping) else None
        match = _DEVICE_ID.fullmatch(identity) if isinstance(identity, str) else None
        if match is not None and (slot := int(match[1])) in slots:
            by_slot[slot] = None if slot in by_slot else row
    return [_observation(target, by_slot.get(target.slot)) for target in scope.targets]
