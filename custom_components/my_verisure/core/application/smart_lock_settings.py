"""Admit, project and review settings for a selected Verisure lock."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from hashlib import sha256
from hmac import compare_digest
import json
import re
from typing import Protocol, TypedDict, TypeGuard

from .management import LEGACY_PANELS, PARTITION_PANELS, ManagementContext, ManagementError
from .smart_lock_status import SmartLockTarget

SMART_LOCK_SETTINGS_UNAVAILABLE = "The Verisure smart lock settings are unavailable"
SMART_LOCK_REVIEW_EXPIRED = "Read the Verisure lock settings again before changing them"
DOOR_ASSISTANT_TIMES = frozenset({0, 3, 5, 10, 15})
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


class SmartLockSettingsUnconfirmed(ManagementError):
    """A submitted change requires a fresh selected-lock read."""


def valid_assistant_time(value: object) -> TypeGuard[int]:
    return type(value) is int and value in DOOR_ASSISTANT_TIMES


def valid_autolock_time(value: object) -> TypeGuard[int]:
    return type(value) is int and str(value) in _AUTOLOCK_DELAYS


@dataclass(frozen=True, repr=False)
class SmartLockSnapshot:
    settings: SmartLockSettings
    calibration_type: int | None

    def autolock_available(self, scope: SmartLockSettingsScope) -> bool:
        return (scope.unique_installation_lock and scope.targets[0].identity is not None and self.calibration_type is not None
                and valid_assistant_time(self.settings["hold_back_latch_time"])
                and type(self.settings["autolock"]["active"]) is bool
                and valid_autolock_time(self.settings["autolock"]["timeout_seconds"]))


def lock_calibration(payload: Mapping[str, object]) -> int | None:
    features = payload.get("features")
    value = features.get("calibrationType") if isinstance(features, Mapping) else None
    return value if type(value) is int and -(2**31) <= value < 2**31 else None


@dataclass(frozen=True)
class SmartLockAutolockChange:
    active: bool | None = None
    timeout_seconds: int | None = None

    def __post_init__(self) -> None:
        if self.active is None:
            if not valid_autolock_time(self.timeout_seconds):
                raise ManagementError(SMART_LOCK_SETTINGS_UNAVAILABLE)
        elif type(self.active) is not bool or self.timeout_seconds is not None:
            raise ManagementError(SMART_LOCK_SETTINGS_UNAVAILABLE)

    def patch(self) -> dict[str, bool | str]:
        if self.active is not None:
            return {"autoLockActive": self.active}
        return {"autoLockTimeOut": str(self.timeout_seconds)}

    def matches(self, settings: SmartLockSettings) -> bool:
        autolock = settings["autolock"]
        if self.active is not None:
            return autolock["active"] == self.active
        return autolock["timeout_seconds"] == self.timeout_seconds


@dataclass(frozen=True, repr=False)
class SmartLockSettingsReview:
    token: str
    scope: SmartLockSettingsScope
    reference: str
    actor: str
    baseline: tuple[int | None, bool | None, int | None]
    deadline: float
    calibration_type: int | None = None

    def require(self, scope: SmartLockSettingsScope, reference: str, actor: str, token: str, now: float) -> None:
        if (scope != self.scope or reference != self.reference or actor != self.actor
                or now >= self.deadline or not compare_digest(self.token, token)):
            raise ManagementError(SMART_LOCK_REVIEW_EXPIRED)

    def input_for(self, current: SmartLockSettings, seconds: int) -> dict[str, int]:
        if (not valid_assistant_time(seconds) or not valid_assistant_time(current["hold_back_latch_time"])
                or self.baseline != lock_settings_baseline(current)):
            raise ManagementError(SMART_LOCK_REVIEW_EXPIRED)
        return {"holdBackLatchTime": seconds}

    def confirmed(self, observed: SmartLockSettings, seconds: int) -> bool:
        return lock_settings_baseline(observed) == (seconds, *self.baseline[1:])

    def autolock_input_for(
        self, current: SmartLockSnapshot, change: SmartLockAutolockChange,
    ) -> dict[str, bool | str | int]:
        hold_back = current.settings["hold_back_latch_time"]
        if (self.calibration_type is None or current.calibration_type != self.calibration_type
                or not current.autolock_available(self.scope) or not valid_assistant_time(hold_back)
                or lock_settings_baseline(current.settings) != self.baseline):
            raise ManagementError(SMART_LOCK_REVIEW_EXPIRED)
        return {"holdBackLatchTime": hold_back, "doorStatusCalibration": self.calibration_type, **change.patch()}

    def autolock_confirmed(self, observed: SmartLockSnapshot, change: SmartLockAutolockChange) -> bool:
        hold_back, active, timeout = self.baseline
        expected = (hold_back, active if change.active is None else change.active,
                    timeout if change.timeout_seconds is None else change.timeout_seconds)
        return observed.calibration_type == self.calibration_type and lock_settings_baseline(observed.settings) == expected


SmartLockChange = int | SmartLockAutolockChange


def lock_settings_baseline(settings: SmartLockSettings) -> tuple[int | None, bool | None, int | None]:
    return settings["hold_back_latch_time"], settings["autolock"]["active"], settings["autolock"]["timeout_seconds"]


def require_unique_lock(payload: Mapping[str, object], target: SmartLockTarget) -> None:
    """Prove that the installation-wide operation can affect only the reviewed lock."""
    devices = payload.get("devices")
    if not isinstance(devices, list) or len(devices) > 256 or target.identity is None:
        raise ManagementError(SMART_LOCK_SETTINGS_UNAVAILABLE)
    locks: list[Mapping[str, object]] = []
    for row in devices:
        if not isinstance(row, Mapping) or not isinstance(row.get("type"), str) or not row["type"]:
            raise ManagementError(SMART_LOCK_SETTINGS_UNAVAILABLE)
        if row["type"] == "DR":
            locks.append(row)
    if len(locks) != 1:
        raise ManagementError(SMART_LOCK_SETTINGS_UNAVAILABLE)
    lock = locks[0]
    if (lock.get("idService"), lock.get("type"), lock.get("id"), lock.get("code")) != (*target.identity, target.device_id):
        raise ManagementError(SMART_LOCK_SETTINGS_UNAVAILABLE)


class SmartLockSettingsRepository(Protocol):
    async def smart_lock_settings(
        self, context: ManagementContext, scope: SmartLockSettingsScope, reference: str, guard: Callable[[], None],
        *, include_calibration: bool = False,
    ) -> SmartLockSnapshot:
        ...

    async def change_smart_lock_settings(
        self, context: ManagementContext, review: SmartLockSettingsReview, change: SmartLockChange, guard: Callable[[], None],
    ) -> tuple[SmartLockSettings, bool]:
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
