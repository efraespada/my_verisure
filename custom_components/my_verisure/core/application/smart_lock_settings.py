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


class SmartLockAssistantUnconfirmed(ManagementError):
    """A submitted change requires a fresh selected-lock read."""


def valid_assistant_time(value: object) -> TypeGuard[int]:
    return type(value) is int and value in DOOR_ASSISTANT_TIMES


@dataclass(frozen=True, repr=False)
class SmartLockAssistantReview:
    token: str
    scope: SmartLockSettingsScope
    reference: str
    actor: str
    baseline: tuple[int | None, bool | None, int | None]
    deadline: float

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


def lock_settings_baseline(settings: SmartLockSettings) -> tuple[int | None, bool | None, int | None]:
    return settings["hold_back_latch_time"], settings["autolock"]["active"], settings["autolock"]["timeout_seconds"]


class SmartLockSettingsRepository(Protocol):
    async def smart_lock_settings(
        self, context: ManagementContext, scope: SmartLockSettingsScope, reference: str, guard: Callable[[], None],
    ) -> SmartLockSettings:
        ...

    async def change_smart_lock_assistant(
        self, context: ManagementContext, review: SmartLockAssistantReview, seconds: int, guard: Callable[[], None],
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
