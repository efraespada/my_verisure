"""Exact whole-setting legacy delay intents and stale-edit checks.

Generated with ha-integration@aurora-smart-home v1.1.0
https://github.com/tonylofgren/aurora-smart-home
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from .management import ManagementAction, ManagementContext, ManagementError, PartitionDelayChange, validate_delays

LEGACY_DELAY_FIELDS = ("entry_time_total", "exit_time_total", "entry_time_partial", "exit_time_partial")
PARTITION_DELAY_FIELDS = ("entry_time", "exit_time")


def _known_program(value: object, fields: tuple[str, ...] = LEGACY_DELAY_FIELDS) -> bool:
    return (
        isinstance(value, Mapping) and set(value) == set(fields)
        and all(type(item) is int and 0 <= item <= 9999 for item in value.values())
    )


@dataclass(frozen=True, repr=False)
class LegacyDelayChange:
    """Keep the explicit edit independent from mutable caller snapshots."""

    desired: tuple[tuple[str, int], ...]
    expected: tuple[tuple[str, int], ...] | None

    @classmethod
    def parse(cls, context: ManagementContext, values: Mapping[str, Any]) -> LegacyDelayChange:
        if not context.supports(ManagementAction.SET_ENTRY_EXIT_DELAYS, None):
            raise ManagementError("Legacy panel times are unavailable")
        validate_delays(context, values)
        if set(values) - {*LEGACY_DELAY_FIELDS, "expected"}:
            raise ManagementError("Unsupported panel time fields")
        expected = None
        if "expected" in values:
            if not _known_program(values["expected"]):
                raise ManagementError("Provide the complete expected panel times")
            expected = tuple((field, values["expected"][field]) for field in LEGACY_DELAY_FIELDS)
        return cls(tuple((field, values[field]) for field in LEGACY_DELAY_FIELDS), expected)

    def resolve(self, current: Mapping[str, Any]) -> dict[str, int]:
        if not _known_program(current):
            raise ManagementError("Read the current panel times before applying a change")
        if self.expected is not None and dict(self.expected) != current:
            raise ManagementError("Panel times changed. Read them again before applying your edit")
        return dict(self.desired)


@dataclass(frozen=True, repr=False)
class PartitionDelayEdit:
    """Preserve a fresh mode while binding an optional complete UI baseline."""

    change: PartitionDelayChange
    expected: tuple[tuple[str, int], ...] | None

    @classmethod
    def parse(cls, context: ManagementContext, values: Mapping[str, Any]) -> PartitionDelayEdit:
        if not context.supports(ManagementAction.SET_PARTITION_DELAYS, None):
            raise ManagementError("Partition panel times are unavailable")
        change = PartitionDelayChange.parse(context, values)
        if set(values) - {"partition_id", "mode_id", *PARTITION_DELAY_FIELDS, "expected"}:
            raise ManagementError("Unsupported partition time fields")
        expected = None
        if "expected" in values:
            if not _known_program(values["expected"], PARTITION_DELAY_FIELDS):
                raise ManagementError("Provide the complete expected partition times")
            expected = tuple((field, values["expected"][field]) for field in PARTITION_DELAY_FIELDS)
        return cls(change, expected)

    def resolve(self, current: Mapping[str, Any]) -> dict[str, int | None]:
        wire = ("entryTime", "exitTime")
        if not isinstance(current, Mapping) or any(
            key not in current or current[key] is not None and (type(current[key]) is not int or not 0 <= current[key] <= 9999)
            for key in wire
        ):
            raise ManagementError("Read the current partition times before applying a change")
        baseline = dict(zip(PARTITION_DELAY_FIELDS, (current[key] for key in wire), strict=True))
        if self.expected is not None and dict(self.expected) != baseline:
            raise ManagementError("Partition times changed. Read them again before applying your edit")
        return {
            "entry_time": self.change.entry_time if self.change.entry_time is not None else baseline["entry_time"],
            "exit_time": self.change.exit_time if self.change.exit_time is not None else baseline["exit_time"],
        }
