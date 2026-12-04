"""Admit and project read-only settings for a selected Verisure lock."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from hashlib import sha256
import json
import re
from typing import Protocol, TypedDict

from .management import LEGACY_PANELS, PARTITION_PANELS, ManagementContext, ManagementError
from .smart_lock_status import SmartLockTarget

SMART_LOCK_SETTINGS_UNAVAILABLE = "The Verisure smart lock settings are unavailable"
_SLOT = re.compile(r"(?:DR)?([0-9]{1,3})")
_AUTOLOCK_DELAYS = {str(value): value for value in (30, 60, 300, 600, 900, 1200, 1800)}


@dataclass(frozen=True, repr=False)
class SmartLockSettingsScope:
    binding: str
    targets: tuple[SmartLockTarget, ...]
    unique_installation_lock: bool

    @classmethod
    def open(
        cls, context: ManagementContext, session: object, targets: tuple[SmartLockTarget, ...],
        unique_installation_lock: bool,
    ) -> SmartLockSettingsScope:
        if (context.panel not in LEGACY_PANELS | PARTITION_PANELS or "519" not in context.services
                or not context.capabilities or not targets or not isinstance(session, str) or not session):
            raise ManagementError(SMART_LOCK_SETTINGS_UNAVAILABLE)
        unique = unique_installation_lock and len(targets) == 1 and context.panel in PARTITION_PANELS
        roster = [(target.reference, target.device_id) for target in targets]
        material = ("smart-lock-settings-v1", context.installation_id, context.panel, context.capabilities, session, roster, unique)
        return cls(sha256(json.dumps(material).encode()).hexdigest(), targets, unique)

    def require_context(self, context: ManagementContext, session: object) -> None:
        if self != self.open(context, session, self.targets, self.unique_installation_lock):
            raise ManagementError(SMART_LOCK_SETTINGS_UNAVAILABLE)

    def target(self, reference: str) -> SmartLockTarget:
        for target in self.targets:
            if target.reference == reference:
                return target
        raise ManagementError(SMART_LOCK_SETTINGS_UNAVAILABLE)


class LockAutoLock(TypedDict):
    active: bool | None
    timeout_seconds: int | None


class SmartLockSettings(TypedDict):
    hold_back_latch_time: int | None
    autolock: LockAutoLock


class SmartLockSettingsRepository(Protocol):
    async def smart_lock_settings(
        self, context: ManagementContext, scope: SmartLockSettingsScope, reference: str, guard: Callable[[], None],
    ) -> SmartLockSettings:
        ...


def _lock_slot(value: object) -> int | None:
    if type(value) is int:
        return value
    match = _SLOT.fullmatch(value) if isinstance(value, str) else None
    return int(match[1]) if match is not None else None


def lock_autolock(value: object) -> LockAutoLock:
    if not isinstance(value, Mapping):
        return {"active": None, "timeout_seconds": None}
    active, timeout = value.get("active"), value.get("timeout")
    if type(timeout) is int:
        timeout = str(timeout)
    return {
        "active": active if isinstance(active, bool) else None,
        "timeout_seconds": _AUTOLOCK_DELAYS.get(timeout) if isinstance(timeout, str) else None,
    }


def smart_lock_settings(
    payload: Mapping[str, object], target: SmartLockTarget, *, legacy: bool,
) -> tuple[SmartLockSettings, bool]:
    """Check device identity and distinguish an absent auto-lock field from an unknown value."""
    identity = payload.get("deviceNumber" if legacy else "zoneId")
    if _lock_slot(identity) != target.slot:
        raise ManagementError(SMART_LOCK_SETTINGS_UNAVAILABLE)
    features = payload.get("features")
    if features is None:
        features = {}
    if not isinstance(features, Mapping):
        raise ManagementError(SMART_LOCK_SETTINGS_UNAVAILABLE)
    delay = features.get("holdBackLatchTime")
    return {
        "hold_back_latch_time": delay if type(delay) is int and 0 <= delay <= 15 else None,
        "autolock": lock_autolock(features.get("autolock")),
    }, "autolock" not in features
