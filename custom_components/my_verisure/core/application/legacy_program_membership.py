"""Verify exactly one addition or removal in the legacy Scheduler roster."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date
from hashlib import sha256
import json
from typing import Any

from .legacy_program_activation import (
    PROGRAM_DEFINITION_FIELDS, LegacyProgram, legacy_program_reference, program_definition_values, valid_legacy_program_id,
)
from .management import ManagementError, management_reference
from .reminders import ReminderSchedule


MAX_WEEKLY_PROGRAMS = 256
PROGRAM_CREATION_FIELDS = PROGRAM_DEFINITION_FIELDS | {"mode"}
_ROSTER_REVIEW = "the current weekly program list"


def legacy_program_members(installation_id: str, payload: Mapping[str, Any]) -> dict[str, Mapping[str, Any]] | None:
    """Include all provider IDs, even programs this integration cannot edit."""
    rows = payload.get("scheduleList")
    if payload.get("legal") is not True or not isinstance(rows, list) or len(rows) > MAX_WEEKLY_PROGRAMS:
        return None
    members = {}
    for row in rows:
        if not isinstance(row, Mapping) or not valid_legacy_program_id(identifier := row.get("idSch")):
            return None
        reference = legacy_program_reference(installation_id, identifier)
        if reference in members:
            return None
        members[reference] = row
    return members


def legacy_program_roster_state(installation_id: str, members: Mapping[str, Any]) -> str:
    review = ("legacy-program-roster-v1", installation_id, sorted(members))
    return sha256(json.dumps(review).encode()).hexdigest()


def reviewed_program_members(
    installation_id: str, payload: Mapping[str, Any], expected: str,
) -> dict[str, Mapping[str, Any]]:
    members = legacy_program_members(installation_id, payload)
    if members is None or legacy_program_roster_state(installation_id, members) != expected:
        raise ManagementError("The weekly program list changed; read it again before editing")
    return members


@dataclass(frozen=True, repr=False)
class LegacyProgramCreation:
    expected: str
    mode: str
    name: str
    schedule: ReminderSchedule

    @classmethod
    def from_values(cls, values: Mapping[str, Any], actions: tuple[str, ...]) -> LegacyProgramCreation:
        if set(values) != {"expected", *PROGRAM_CREATION_FIELDS}:
            raise ManagementError("Read the current weekly program list before creating a program")
        expected = management_reference(values["expected"], _ROSTER_REVIEW)
        mode = values["mode"]
        if not isinstance(mode, str) or mode not in actions:
            raise ManagementError("Choose a weekly program mode available on this installation")
        name, schedule = program_definition_values(values)
        if schedule.days[schedule.start.weekday()] != "1":
            raise ManagementError("Choose a start date on a selected weekday")
        return cls(expected, mode, name, schedule)

    def require_date(self, today: date) -> None:
        if self.schedule.start < today:
            raise ManagementError("Choose a weekly program start date today or later")

    def variables(self) -> dict[str, Any]:
        return self.schedule.update({"actionSch": self.mode, "descSch": self.name})

    def confirm(self, previous: Mapping[str, Any], current: Mapping[str, Mapping[str, Any]]) -> dict[str, Any]:
        added = current.keys() - previous.keys()
        if len(added) != 1 or previous.keys() - current.keys():
            raise ManagementError("Could not identify one new weekly program")
        reference = added.pop()
        program = LegacyProgram.from_row(current[reference])
        definition = {"name": self.name, **self.schedule.values()}
        if program.action != self.mode or program.definition() != definition:
            raise ManagementError("The new weekly program definition could not be confirmed")
        return {**program.review(reference), **definition, "created": True, "mode": self.mode, "active": program.active}


@dataclass(frozen=True, repr=False)
class LegacyProgramDeletion:
    reference: str
    expected: str
    roster: str

    @classmethod
    def from_values(cls, values: Mapping[str, Any]) -> LegacyProgramDeletion:
        if set(values) != {"program_ref", "expected", "roster"}:
            raise ManagementError("Read the current weekly program before deleting it")
        return cls(management_reference(values["program_ref"], _ROSTER_REVIEW),
                   management_reference(values["expected"], _ROSTER_REVIEW),
                   management_reference(values["roster"], _ROSTER_REVIEW))

    def target(self, previous: Mapping[str, Mapping[str, Any]]) -> LegacyProgram:
        row = previous.get(self.reference)
        if row is None:
            raise ManagementError("The weekly program changed; read it again before deleting it")
        program = LegacyProgram.from_row(row)
        if program.review(self.reference)["program_state"] != self.expected:
            raise ManagementError("The weekly program changed; read it again before deleting it")
        return program

    def confirm(self, previous: Mapping[str, Any], current: Mapping[str, Any], target: LegacyProgram) -> dict[str, Any]:
        if current.keys() != previous.keys() - {self.reference}:
            raise ManagementError("The weekly program deletion could not be confirmed")
        return {"deleted": True, "program_ref": self.reference, "program_state": self.expected, "name": target.name}
