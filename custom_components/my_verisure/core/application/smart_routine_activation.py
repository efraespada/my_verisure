"""Review and verify activation of a configured provider Smart Routine.

Generated with ha-integration@aurora-smart-home v1.1.0
https://github.com/tonylofgren/aurora-smart-home
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from hashlib import sha256
import json
import re
from typing import Any

from .management import ManagementError, management_reference
from .reminders import provider_calendar_date, reminder_name


_GROUP_TYPES = frozenset({"DAY", "NIGHT"})
_PROGRAM_ACTIONS = (
    "ARM", "DARM", "ARMNIGHT", "ARMDAY", "PERI", "00", "01", "02", "03", "04",
    "20", "21", "22", "23", "24", "25", "26", "30", "31", "32", "33", "34", "35", "36",
    "40", "41", "42", "43", "44", "45", "46",
)
_REMINDER_ACTIONS = ("TOTAL", "PARCIAL", "PERIMETRAL")
_CLOCK = re.compile(r"(?:[01][0-9]|2[0-3]):[0-5][0-9](?::[0-5][0-9])?")
_IDENTIFIER = re.compile(r"[A-Za-z0-9_-]{1,128}")
_UNAVAILABLE = "The Smart Routine definition is unavailable for activation"


def smart_routines_consent(payload: Mapping[str, Any]) -> bool | None:
    info = payload.get("additionalInfo")
    legal = info.get("legal") if isinstance(info, Mapping) else None
    return legal if type(legal) is bool else None


@dataclass(frozen=True, repr=False)
class SmartRoutineMember:
    kind: str
    identifier: str
    definition: tuple[Any, ...]
    active: bool

    @classmethod
    def from_row(cls, row: Mapping[str, Any]) -> SmartRoutineMember:
        kind = row.get("schedulerType")
        actions: tuple[str, ...]
        if kind == "SCHEDULER" and row.get("reminderInfo") is None:
            schedule, actions = row.get("schedulerInfo"), _PROGRAM_ACTIONS
        elif kind == "REMINDER" and row.get("schedulerInfo") is None:
            schedule, actions = row.get("reminderInfo"), _REMINDER_ACTIONS
        else:
            raise ManagementError(_UNAVAILABLE)
        if not isinstance(schedule, Mapping):
            raise ManagementError(_UNAVAILABLE)
        identifier, action, clock, days = (schedule.get(key) for key in ("idSch", "action", "time", "days"))
        if (not isinstance(identifier, str) or _IDENTIFIER.fullmatch(identifier) is None or action not in actions
                or not isinstance(clock, str) or _CLOCK.fullmatch(clock) is None
                or not isinstance(days, str) or re.fullmatch(r"[01]{7}", days) is None or "1" not in days
                or any(type(schedule.get(key)) is not bool for key in ("active", "repeat", "prenotification"))
                or "endDate" not in schedule or "partialArmId" not in schedule or schedule["partialArmId"] is not None):
            raise ManagementError(_UNAVAILABLE)
        device_scope: tuple[Any, ...] = ()
        if kind == "SCHEDULER":
            if not {"zones", "userId", "alarmType"}.issubset(schedule) or schedule["zones"] not in (None, []):
                raise ManagementError(_UNAVAILABLE)
            user, mode = schedule["userId"], schedule["alarmType"]
            if user is not None and not (type(user) is int or isinstance(user, str) and _IDENTIFIER.fullmatch(user) is not None):
                raise ManagementError(_UNAVAILABLE)
            if mode is not None and not (isinstance(mode, str) and _IDENTIFIER.fullmatch(mode) is not None):
                raise ManagementError(_UNAVAILABLE)
            device_scope = (user, mode)
        start, end = provider_calendar_date(schedule.get("startDate")), None
        if schedule["endDate"] is not None:
            end = provider_calendar_date(schedule["endDate"])
            if end < start:
                raise ManagementError(_UNAVAILABLE)
        assert isinstance(kind, str)
        definition = (reminder_name(schedule.get("description")), action, clock, days, start.isoformat(),
                      end.isoformat() if end is not None else None, schedule["repeat"], schedule["prenotification"], device_scope)
        return cls(kind, identifier, definition, schedule["active"])


@dataclass(frozen=True, repr=False)
class SmartRoutineGroup:
    identifier: int
    routine_type: str
    members: tuple[SmartRoutineMember, ...]
    active: bool
    positions: tuple[int, ...]

    @property
    def definition(self) -> tuple[Any, ...]:
        return (self.routine_type, tuple((member.kind, member.identifier, member.definition) for member in self.members))

    def review(self, reference: str) -> dict[str, Any]:
        state = ("smart-routine-review-v1", reference, self.definition, self.active, tuple(member.active for member in self.members))
        return {"routine_ref": reference, "routine_state": sha256(json.dumps(state).encode()).hexdigest(), "active": self.active}


def smart_routine_groups(installation_id: str, payload: Mapping[str, Any]) -> dict[str, SmartRoutineGroup]:
    """Retain complete Day/Night groups from an explicitly consented roster."""
    rows = payload.get("scheduledTasks")
    if smart_routines_consent(payload) is not True or not isinstance(rows, list) or not 1 <= len(rows) <= 256:
        return {}
    groups: dict[int, list[tuple[int, Mapping[str, Any]]]] = {}
    for position, row in enumerate(rows):
        if not isinstance(row, Mapping):
            return {}
        identifier = row.get("smartRoutineId")
        if type(identifier) is int and 1 <= identifier <= 2**31 - 1:
            groups.setdefault(identifier, []).append((position, row))
    result = {}
    for identifier, entries in groups.items():
        first = entries[0][1]
        routine_type, active = first.get("smartRoutineType"), first.get("active")
        if (not isinstance(routine_type, str) or routine_type not in _GROUP_TYPES or type(active) is not bool
                or any(row.get("smartRoutineType") != routine_type or row.get("active") is not active for _, row in entries)):
            continue
        try:
            members = tuple(sorted((SmartRoutineMember.from_row(row) for _, row in entries), key=lambda member: (member.kind, member.identifier)))
        except ManagementError:
            continue
        if len({member.identifier for member in members}) != len(members) or not any(member.kind == "SCHEDULER" for member in members):
            continue
        reference = sha256(f"smart-routine-v1\0{installation_id}\0{identifier}".encode()).hexdigest()
        result[reference] = SmartRoutineGroup(identifier, routine_type, members, active, tuple(position for position, _ in entries))
    return result


@dataclass(frozen=True, repr=False)
class SmartRoutineActivation:
    reference: str
    expected: str

    @classmethod
    def from_values(cls, values: Mapping[str, Any]) -> SmartRoutineActivation:
        if set(values) != {"routine_ref", "expected"}:
            raise ManagementError("Read the current Smart Routine before activating it")
        source = "the current Smart Routine activation review"
        return cls(management_reference(values["routine_ref"], source), management_reference(values["expected"], source))

    def target(self, groups: Mapping[str, SmartRoutineGroup]) -> SmartRoutineGroup:
        group = groups.get(self.reference)
        if group is None or group.review(self.reference)["routine_state"] != self.expected:
            raise ManagementError("The Smart Routine changed; read it again before activating it")
        return group

    def confirm(self, previous: SmartRoutineGroup, observed: SmartRoutineGroup | None) -> dict[str, Any]:
        if observed is None or not observed.active or observed.definition != previous.definition:
            raise ManagementError("Smart Routine activation could not be confirmed")
        return {**observed.review(self.reference), "changed": not previous.active}
