"""Project reported quick-locking settings for registered VK readers."""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from hashlib import sha256
from hmac import compare_digest
import json
import re
from typing import Literal, Protocol, TypedDict

from .device_inventory import InventoryDevice, physical_reference
from .management import ManagementContext, ManagementError, PARTITION_PANELS

QUICK_LOCKING_UNAVAILABLE = "The Verisure reader quick-locking settings are unavailable"
QUICK_LOCKING_EXPIRED = "Read the current reader settings again before editing"
_LIMIT = 64


def _reader_code(value: object) -> int:
    return int(value) if isinstance(value, str) and re.fullmatch(r"[0-9]{1,16}", value) else 0


def _identity(row: Mapping[str, object]) -> tuple[object, object, object]:
    return row.get("idService"), row.get("type"), row.get("id")


@dataclass(frozen=True, repr=False)
class QuickLockingTarget:
    reference: str
    identity: tuple[str, str, str]
    code: int


def quick_locking_targets(
    entry: str, installation: str, devices: Sequence[InventoryDevice],
) -> tuple[QuickLockingTarget, ...]:
    candidates = [
        QuickLockingTarget(physical_reference(entry, installation, device), device.identity, code)
        for device in devices if device.family == "VK" and (code := _reader_code(device.code))
    ]
    if len(candidates) > _LIMIT:
        return ()
    counts = Counter(target.code for target in candidates)
    return tuple(sorted((target for target in candidates if counts[target.code] == 1), key=lambda target: target.reference))


@dataclass(frozen=True, repr=False)
class ReaderQuickLockingScope:
    binding: str
    targets: tuple[QuickLockingTarget, ...]

    @classmethod
    def open(
        cls, context: ManagementContext, session: object, targets: tuple[QuickLockingTarget, ...],
    ) -> ReaderQuickLockingScope:
        if (context.panel not in PARTITION_PANELS or not context.capabilities
                or not isinstance(session, str) or not session or not 1 <= len(targets) <= _LIMIT):
            raise ManagementError(QUICK_LOCKING_UNAVAILABLE)
        roster = tuple((target.reference, target.identity, target.code) for target in targets)
        material = ("reader-quick-locking-v1", context.installation_id, context.panel, context.capabilities, session, roster)
        return cls(sha256(json.dumps(material).encode()).hexdigest(), targets)

    def require_context(self, context: ManagementContext, session: object) -> None:
        if self != self.open(context, session, self.targets):
            raise ManagementError(QUICK_LOCKING_UNAVAILABLE)


class ReaderQuickLockingRow(TypedDict):
    reference: str
    enabled: bool | None


class ReaderQuickLocking(TypedDict):
    state: Literal["empty", "enabled", "disabled", "mixed", "unknown"]
    readers: list[ReaderQuickLockingRow]
    omitted: int


class QuickLockingUnconfirmed(ManagementError):
    """The reader roster needs a fresh read before another change."""


@dataclass(frozen=True, repr=False)
class QuickLockingSetting:
    reference: str
    zone: str
    enabled: bool


@dataclass(frozen=True, repr=False)
class QuickLockingSnapshot:
    reading: ReaderQuickLocking
    settings: tuple[QuickLockingSetting, ...] = ()


@dataclass(frozen=True, repr=False)
class QuickLockingReview:
    token: str
    scope: ReaderQuickLockingScope
    actor: str
    baseline: tuple[QuickLockingSetting, ...]
    deadline: float

    def require(self, scope: ReaderQuickLockingScope, actor: str, token: str, now: float) -> None:
        if scope != self.scope or actor != self.actor or now >= self.deadline or not compare_digest(self.token, token):
            raise ManagementError(QUICK_LOCKING_EXPIRED)

    def update(self, current: QuickLockingSnapshot, enabled: bool) -> list[dict[str, object]]:
        """Target every currently reviewed reader with the single requested flag."""
        if type(enabled) is not bool or not current.settings or current.settings != self.baseline:
            raise ManagementError(QUICK_LOCKING_EXPIRED)
        return [{"zoneId": row.zone, "config": {"flags": {"quickLocking": enabled}}} for row in current.settings]

    def confirmed(self, readback: QuickLockingSnapshot, enabled: bool) -> bool:
        desired = tuple(QuickLockingSetting(row.reference, row.zone, enabled) for row in self.baseline)
        return readback.settings == desired


class ReaderQuickLockingRepository(Protocol):
    async def reader_quick_locking(
        self, context: ManagementContext, scope: ReaderQuickLockingScope, guard: Callable[[], None],
    ) -> QuickLockingSnapshot:
        ...

    async def change_reader_quick_locking(
        self, context: ManagementContext, review: QuickLockingReview, enabled: bool, guard: Callable[[], None],
    ) -> tuple[QuickLockingSnapshot, bool]:
        ...


def _reported_flag(row: Mapping[str, object]) -> bool | None:
    config = row.get("config")
    flags = config.get("flags") if isinstance(config, Mapping) else None
    value = flags.get("quickLocking") if isinstance(flags, Mapping) else None
    return value if type(value) is bool else None


def reader_quick_locking(payload: Mapping[str, object], scope: ReaderQuickLockingScope) -> ReaderQuickLocking:
    return quick_locking_snapshot(payload, scope).reading


def quick_locking_snapshot(payload: Mapping[str, object], scope: ReaderQuickLockingScope) -> QuickLockingSnapshot:
    rows = payload.get("devices")
    if not isinstance(rows, list) or len(rows) > _LIMIT:
        raise ManagementError(QUICK_LOCKING_UNAVAILABLE)
    if not rows:
        return QuickLockingSnapshot({"state": "empty", "readers": [], "omitted": 0})
    candidates = [(_identity(row), _reader_code(row.get("code")), row) for row in rows
                  if isinstance(row, Mapping) and row.get("type") == "VK"]
    result: list[ReaderQuickLockingRow] = []
    settings: list[QuickLockingSetting] = []
    matched = 0
    for target in scope.targets:
        matches = [(identity, code, row) for identity, code, row in candidates
                   if identity == target.identity or code == target.code]
        enabled = None
        if len(matches) == 1:
            identity, code, row = matches[0]
            if identity == target.identity and code == target.code:
                enabled = _reported_flag(row)
                matched += 1
                if enabled is not None:
                    code_text = f"0{code}" if code < 10 else row["code"]
                    settings.append(QuickLockingSetting(target.reference, f"VK{code_text}", enabled))
        result.append({"reference": target.reference, "enabled": enabled})
    omitted = len(rows) - matched
    values = {row["enabled"] for row in result}
    if omitted or None in values:
        return QuickLockingSnapshot({"state": "unknown", "readers": result, "omitted": omitted})
    state: Literal["enabled", "disabled", "mixed"] = (
        "enabled" if values == {True} else "disabled" if values == {False} else "mixed"
    )
    return QuickLockingSnapshot({"state": state, "readers": result, "omitted": omitted}, tuple(settings))
