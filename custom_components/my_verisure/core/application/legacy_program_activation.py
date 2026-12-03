"""Review the supported weekly panel programs before changing activation."""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date
from hashlib import sha256
import json
import re
from typing import Any

from .management import ManagementError, management_reference
from .reminders import provider_calendar_date


_ACTIONS = ("ARMDAY", "ARMNIGHT", "PERI")
_IDENTIFIER = re.compile(r"[A-Za-z0-9_-]{1,128}")
_TIME = re.compile(r"(?:[01][0-9]|2[0-3]):[0-5][0-9](?::[0-5][0-9])?")
_UNAVAILABLE = "This weekly panel program cannot be edited safely"
_REVIEW = "the current weekly panel program"
_UNCONFIRMED = "Weekly panel program activation could not be confirmed"


def _wire_date(day: date) -> str:
    return f"{day.day:02}-{day.month:02}-{day.year:04}"


@dataclass(frozen=True, repr=False)
class LegacyProgram:
    identifier: str
    name: str
    action: str
    start: date
    end: date | None
    time: str
    days: str
    active: bool

    @classmethod
    def from_row(cls, row: Mapping[str, Any]) -> LegacyProgram:
        identifier, name, action, clock, days, active = (
            row.get(key) for key in ("idSch", "description", "action", "time", "days", "active")
        )
        if (
            not isinstance(identifier, str) or _IDENTIFIER.fullmatch(identifier) is None
            or not isinstance(name, str) or not name.strip() or len(name) > 128 or not name.isprintable()
            or action not in _ACTIONS or type(active) is not bool
            or row.get("repeat") is not True or row.get("prenotification") is not True
            or any(row.get(flag) is not False for flag in ("onFly", "cancel", "postpone"))
            or "postponeTime" not in row or row["postponeTime"] is not None
            or not isinstance(clock, str) or _TIME.fullmatch(clock) is None
            or not isinstance(days, str) or re.fullmatch(r"[01]{7}", days) is None or "1" not in days
            or "endDate" not in row
        ):
            raise ManagementError(_UNAVAILABLE)
        try:
            start = provider_calendar_date(row.get("startDate"))
            end = provider_calendar_date(row["endDate"]) if row["endDate"] is not None else None
        except ManagementError:
            raise ManagementError(_UNAVAILABLE) from None
        if end is not None and end < start:
            raise ManagementError(_UNAVAILABLE)
        return cls(identifier, name, action, start, end, clock, days, active)

    def variables(self, active: bool) -> dict[str, Any]:
        """Preserve the fields of the reviewed program in EditProgram."""
        values = {
            "idSch": self.identifier, "active": active, "actionSch": self.action,
            "startDate": _wire_date(self.start), "timeSch": self.time, "descSch": self.name, "daysSch": self.days,
        }
        if self.end is not None:
            values["endDate"] = _wire_date(self.end)
        return values

    def review(self, reference: str) -> dict[str, Any]:
        state = ("legacy-program-review-v1", reference, self.variables(self.active))
        return {"program_ref": reference, "program_state": sha256(json.dumps(state, sort_keys=True).encode()).hexdigest()}


def legacy_programs(installation_id: str, payload: Mapping[str, Any]) -> dict[str, tuple[int, LegacyProgram]]:
    """Keep editable rows by position without deriving identity from their names."""
    rows = payload.get("scheduleList")
    if payload.get("legal") is not True or not isinstance(rows, list) or len(rows) > 256 or any(not isinstance(row, Mapping) for row in rows):
        return {}
    counts = Counter(row["idSch"] for row in rows if isinstance(row.get("idSch"), str))
    result = {}
    for position, row in enumerate(rows):
        try:
            program = LegacyProgram.from_row(row)
        except ManagementError:
            continue
        if counts[program.identifier] == 1:
            reference = sha256(f"legacy-program-v1\0{installation_id}\0{program.identifier}".encode()).hexdigest()
            result[reference] = (position, program)
    return result


@dataclass(frozen=True, repr=False)
class LegacyProgramActivation:
    reference: str
    expected: str
    active: bool

    @classmethod
    def from_values(cls, values: Mapping[str, Any]) -> LegacyProgramActivation:
        if set(values) != {"program_ref", "expected", "active"} or type(values["active"]) is not bool:
            raise ManagementError("Read the current weekly panel program before changing activation")
        return cls(management_reference(values["program_ref"], _REVIEW),
                   management_reference(values["expected"], _REVIEW), values["active"])

    def target(self, programs: Mapping[str, tuple[int, LegacyProgram]]) -> LegacyProgram:
        target = programs.get(self.reference)
        if target is None or target[1].review(self.reference)["program_state"] != self.expected:
            raise ManagementError("The weekly panel program changed; read it again before editing")
        return target[1]

    def confirm(self, previous: LegacyProgram, observed: LegacyProgram | None) -> dict[str, Any]:
        if observed is None or observed.variables(observed.active) != previous.variables(self.active):
            raise ManagementError(_UNCONFIRMED)
        return {**observed.review(self.reference), "active": self.active, "changed": previous.active is not self.active}
