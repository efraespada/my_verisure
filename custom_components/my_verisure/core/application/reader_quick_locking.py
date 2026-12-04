"""Project reported quick-locking settings for registered VK readers."""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from hashlib import sha256
import json
import re
from typing import Literal, Protocol, TypedDict

from .device_inventory import InventoryDevice, physical_reference
from .management import ManagementContext, ManagementError, PARTITION_PANELS

QUICK_LOCKING_UNAVAILABLE = "The Verisure reader quick-locking settings are unavailable"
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


class ReaderQuickLockingRepository(Protocol):
    async def reader_quick_locking(
        self, context: ManagementContext, scope: ReaderQuickLockingScope, guard: Callable[[], None],
    ) -> ReaderQuickLocking:
        ...


def _reported_flag(row: Mapping[str, object]) -> bool | None:
    config = row.get("config")
    flags = config.get("flags") if isinstance(config, Mapping) else None
    value = flags.get("quickLocking") if isinstance(flags, Mapping) else None
    return value if type(value) is bool else None


def reader_quick_locking(payload: Mapping[str, object], scope: ReaderQuickLockingScope) -> ReaderQuickLocking:
    rows = payload.get("devices")
    if not isinstance(rows, list) or len(rows) > _LIMIT:
        raise ManagementError(QUICK_LOCKING_UNAVAILABLE)
    if not rows:
        return {"state": "empty", "readers": [], "omitted": 0}
    candidates = [(_identity(row), _reader_code(row.get("code")), row) for row in rows
                  if isinstance(row, Mapping) and row.get("type") == "VK"]
    result: list[ReaderQuickLockingRow] = []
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
        result.append({"reference": target.reference, "enabled": enabled})
    omitted = len(rows) - matched
    values = {row["enabled"] for row in result}
    if omitted or None in values:
        return {"state": "unknown", "readers": result, "omitted": omitted}
    state: Literal["enabled", "disabled", "mixed"] = (
        "enabled" if values == {True} else "disabled" if values == {False} else "mixed"
    )
    return {"state": state, "readers": result, "omitted": omitted}
