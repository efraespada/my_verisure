"""Bounded, session-scoped provider routine observations without persistence.

Generated with ha-integration@aurora-smart-home v1.1.0
https://github.com/tonylofgren/aurora-smart-home
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping
from copy import deepcopy
from dataclasses import dataclass
from datetime import date
from hashlib import sha256
import json
import math
import re
from typing import Any
from uuid import uuid4

from .legacy_program_activation import PROGRAM_DEFINITION_FIELDS, LegacyProgram, weekly_program_intent
from .legacy_program_membership import PROGRAM_CREATION_FIELDS, LegacyProgramCreation, LegacyProgramDeletion
from .management import (
    LEGACY_PANELS, LEGACY_PROGRAM_ACTIONS, PARTITION_PANELS, PROGRAM_EDIT_ACTIONS, PROGRAM_WRITE_ACTIONS,
    REMINDER_WRITE_ACTIONS, ManagementAction as A, ManagementContext, ManagementError, RoutineKind,
)
from .reminders import (
    REMINDER_CREATION_FIELDS, REMINDER_SCHEDULE_FIELDS, ReminderCreation, ReminderDeletion, ReminderSchedule,
    reminder_active, reminder_deletion_definition, reminder_edit_variables, reminder_name,
)
from .smart_routine_activation import SmartRoutineActivation

ROUTINE_ACTIONS = frozenset({A.LIST_ROUTINES, A.SET_ROUTINE_NOTIFICATIONS, A.ACTIVATE_SMART_ROUTINE, *PROGRAM_WRITE_ACTIONS, *REMINDER_WRITE_ACTIONS})
_FLAGS = ("active", "repeat", "prenotification", "onFly", "cancel", "postpone")
_TEXT = ("description", "startDate", "endDate", "time", "alarmType", "action")


def _clock(value: object) -> float:
    if not isinstance(value, (int, float)) or isinstance(value, bool) or value < 0 or value > 10**15 or not math.isfinite(value):
        raise ManagementError("Routine observation time is unavailable")
    return float(value)


def _digest(value: object) -> bool:
    return isinstance(value, str) and re.fullmatch(r"[a-f0-9]{64}", value) is not None


def _edit_fields(action: A) -> frozenset[str]:
    if action is A.SET_REMINDER_SCHEDULE:
        return REMINDER_SCHEDULE_FIELDS
    return frozenset({"active" if action is A.SET_REMINDER_ACTIVE else "name"})


def _reminder_receipt(action: A, wanted: Mapping[str, Any], result: Mapping[str, Any]) -> dict[str, Any]:
    if action is A.DELETE_REMINDER:
        expected = {"deleted": True, "reminder_ref": wanted["reminder_ref"], "deletion_state": wanted["expected"], "name": wanted["name"]}
        if result.get("deleted") is not True or result != expected:
            raise ManagementError("Conéctame reminder deletion was not confirmed")
        return expected
    creating = action is A.CREATE_REMINDER
    fields = REMINDER_CREATION_FIELDS if creating else _edit_fields(action)
    extra = {"created", "reminder_ref", "active"} if creating else {"changed"}
    if (set(result) != {"reminder_state", *fields, *extra} or not _digest(result["reminder_state"])
            or any(type(result[field]) is not type(wanted[field]) or result[field] != wanted[field] for field in fields)):
        raise ManagementError("Conéctame reminder was not confirmed")
    if creating:
        if result["created"] is not True or type(result["active"]) is not bool or not _digest(result["reminder_ref"]):
            raise ManagementError("Conéctame reminder creation was not confirmed")
        return dict(result)
    if type(result["changed"]) is not bool:
        raise ManagementError("Conéctame reminder was not confirmed")
    return {"reminder_ref": wanted["reminder_ref"], **result}


def _program_receipt(action: A, wanted: Mapping[str, Any], result: Mapping[str, Any]) -> dict[str, Any]:
    unconfirmed = "Weekly panel program changes could not be confirmed"
    if action is A.DELETE_PROGRAM:
        expected = {"deleted": True, "program_ref": wanted["program_ref"], "program_state": wanted["expected"], "name": wanted["name"]}
        if result.get("deleted") is not True or result != expected:
            raise ManagementError(unconfirmed)
        return expected
    creating = action is A.CREATE_PROGRAM
    fields = PROGRAM_CREATION_FIELDS if creating else ({"active"} if action is A.SET_PROGRAM_ACTIVE else PROGRAM_DEFINITION_FIELDS)
    extra = {"created", "active"} if creating else {"changed"}
    if (set(result) != {"program_ref", "program_state", *fields, *extra}
            or not _digest(result["program_ref"]) or not _digest(result["program_state"])
            or any(type(result[field]) is not type(wanted[field]) or result[field] != wanted[field] for field in fields)):
        raise ManagementError(unconfirmed)
    if creating:
        if result["created"] is not True or type(result["active"]) is not bool:
            raise ManagementError(unconfirmed)
    elif (result["program_ref"] != wanted["program_ref"] or result["changed"] is not wanted["changed"]
          or (result["program_state"] != wanted["expected"]) is not wanted["changed"]):
        raise ManagementError(unconfirmed)
    return dict(result)


def _text(value: object) -> str | None:
    return value if isinstance(value, str) and len(value) <= 128 and value.isprintable() else None


def _scalar(value: object) -> object:
    if type(value) is bool or value is None:
        return value
    if isinstance(value, (int, float)) and abs(value) <= 10**12 and math.isfinite(value):
        return value
    return _text(value)


def _schedule(row: Mapping[str, Any]) -> dict[str, Any]:
    result: dict[str, Any] = {key: _text(row[key]) for key in _TEXT if key in row}
    result.update({key: row[key] if type(row[key]) is bool else None for key in _FLAGS if key in row})
    for key in ("days", "postponeTime"):
        if key in row:
            value = row[key]
            result[key] = [_scalar(item) for item in value] if key == "days" and isinstance(value, list) and len(value) <= 7 else _scalar(value)
    return result


def _deletion_reference(value: object) -> str | None:
    if isinstance(value, Mapping) and set(value) == {"reminder_ref", "expected"} and _digest(value["reminder_ref"]) and _digest(value["expected"]):
        return value["reminder_ref"]
    return None


def _smart_review(value: object) -> dict[str, Any] | None:
    if (isinstance(value, Mapping) and set(value) == {"routine_ref", "routine_state", "active"}
            and _digest(value["routine_ref"]) and _digest(value["routine_state"]) and type(value["active"]) is bool):
        return dict(value)
    return None


def _reviewed_value(observation: Mapping[str, Any], now: float) -> Mapping[str, Any]:
    return observation["value"] if observation["state"] == "confirmed" and now < observation["expires_at"] else {}


def _program_roster(value: object) -> dict[str, Any] | None:
    if isinstance(value, Mapping) and set(value) == {"state", "actions"} and _digest(value["state"]):
        actions = value["actions"]
        if isinstance(actions, list) and actions == [choice for choice in LEGACY_PROGRAM_ACTIONS if choice in actions]:
            return {"state": value["state"], "actions": list(actions)}
    return None


def _program_row(observed: Mapping[str, Any], reference: str, expected: str) -> Mapping[str, Any]:
    row = next((item for item in observed.get("items", ()) if item.get("program_ref") == reference), None)
    if row is None or row["program_state"] != expected:
        raise ManagementError("Read the current weekly panel program before editing")
    return row


def _list(source: str, result: Mapping[str, Any]) -> tuple[dict[str, Any], bool | None]:
    allowed = {"items"}
    if source in ("smart", "legacy", "protect_me"):
        allowed.add("legal")
    if source == "legacy":
        allowed.update(("notify_only_failures", "program_roster"))
    if source == "protect_me":
        allowed.add("creation")
    if set(result) - allowed or not isinstance(rows := result.get("items"), list) or len(rows) > 256 or any(not isinstance(row, Mapping) for row in rows):
        raise ManagementError("Verisure returned an invalid routine list")
    legal = result.get("legal") if type(result.get("legal")) is bool else None
    identities = Counter(row["reminder_ref"] for row in rows if _digest(row.get("reminder_ref")))
    programs = Counter(row["program_ref"] for row in rows if _digest(row.get("program_ref")))
    deletions = Counter(reference for row in rows if (reference := _deletion_reference(row.get("deletion"))) is not None)
    items = []
    for row in rows:
        item: dict[str, Any]
        if source == "smart":
            item = {key: _text(row[key]) for key in ("smartRoutineType", "schedulerType") if key in row}
            if "active" in row:
                item["active"] = row["active"] if type(row["active"]) is bool else None
            for key in ("schedulerInfo", "reminderInfo"):
                if key in row:
                    item[key] = _schedule(row[key]) if isinstance(row[key], Mapping) else None
            if legal is True and (review := _smart_review(row.get("activation"))) is not None and review["active"] is item.get("active"):
                item["activation"] = review
        else:
            item = _schedule(row)
            if source == "legacy" and legal is True and _digest(row.get("program_ref")) and _digest(row.get("program_state")) and programs[row["program_ref"]] == 1:
                try:
                    LegacyProgram.from_row({**row, "idSch": "projection"})
                except ManagementError:
                    pass
                else:
                    item.update(program_ref=row["program_ref"], program_state=row["program_state"])
            if source == "protect_me" and legal is True and _digest(row.get("reminder_ref")) and _digest(row.get("reminder_state")) and identities[row["reminder_ref"]] == 1:
                try:
                    reminder_edit_variables({**item, "idSch": "projection"}, reminder_name(item.get("description")))
                except ManagementError:
                    pass
                else:
                    item.update(reminder_ref=row["reminder_ref"], reminder_state=row["reminder_state"])
            if source == "protect_me" and legal is True and (reference := _deletion_reference(row.get("deletion"))) is not None and deletions[reference] == 1:
                try:
                    reminder_deletion_definition(item)
                except ManagementError:
                    pass
                else:
                    item["deletion"] = dict(row["deletion"])
        items.append(item)
    data: dict[str, Any] = {"items": items}
    if source in ("legacy", "protect_me") or source == "smart" and "legal" in result:
        data["legal"] = legal
    if source == "legacy" and legal is True and (roster := _program_roster(result.get("program_roster"))) is not None:
        data["program_roster"] = roster
    creation = result.get("creation")
    if (source == "protect_me" and legal is True and isinstance(creation, Mapping)
            and set(creation) == {"expected", "conditions"} and _digest(creation["expected"])
            and creation["conditions"] in (["TOTAL", "PARCIAL"], ["TOTAL", "PARCIAL", "PERIMETRAL"])):
        data["creation"] = {"expected": creation["expected"], "conditions": list(creation["conditions"])}
    preference = result.get("notify_only_failures")
    return data, preference if type(preference) is bool else None


def _empty(previous: Mapping[str, Any] | None = None, state: str = "unknown") -> dict[str, Any]:
    return {"state": state, "value": None, "observed_at": None, "expires_at": None, "receipt": None,
            "last_confirmed": deepcopy(previous["last_confirmed"]) if previous is not None else None}


def _observed(value: Any, previous: Mapping[str, Any], now: float, wall: float, receipt: int) -> dict[str, Any]:
    return {"state": "unknown" if value is None else "confirmed", "value": deepcopy(value), "observed_at": wall, "expires_at": now + 300, "receipt": receipt if value is not None else None,
            "last_confirmed": deepcopy(previous["last_confirmed"] if value is None else {"value": value, "observed_at": wall})}


def _public(value: Mapping[str, Any]) -> dict[str, Any]:
    return {key: deepcopy(item) for key, item in value.items() if key != "expires_at"}


@dataclass(frozen=True, repr=False)
class RoutineIntent:
    scope: str
    source: str
    action: A
    desired: tuple[tuple[str, Any], ...]
    opened_at: float
    deadline: float


class RoutineSettingsState:
    """Independent dated collections, preference and last verified reminder edit."""

    def __init__(self) -> None:
        self._instance_id = uuid4().hex
        self._scope: str | None = None
        self._sources: dict[str, dict[str, Any]] = {}
        self._preference = _empty()
        self._change = _empty()
        self._smart_change = _empty()
        self._program_results = {action: _empty() for action in PROGRAM_WRITE_ACTIONS}
        self._pending: RoutineIntent | None = None
        self.revision = 0

    def clear(self) -> None:
        if self._scope is not None or self._sources or self._pending is not None:
            self.revision += 1
        self._scope = None
        self._sources.clear()
        self._preference = _empty()
        self._change = _empty()
        self._smart_change = _empty()
        self._program_results = {action: _empty() for action in PROGRAM_WRITE_ACTIONS}
        self._pending = None

    def synchronize(self, context: ManagementContext | None, session: object) -> bool:
        sources = []
        scope = None
        if (isinstance(context, ManagementContext) and isinstance(context.panel, str) and context.panel in LEGACY_PANELS | PARTITION_PANELS
            and isinstance(context.installation_id, str) and context.installation_id.strip() and len(context.installation_id) <= 128 and context.installation_id.isprintable()
            and isinstance(context.services, Mapping)
            and isinstance(context.capabilities, str) and context.capabilities.strip()
            and isinstance(session, str) and session.strip() and len(session) <= 16384):
            sources = [kind.value for kind in RoutineKind if context.supports_routines(kind)]
            if sources:
                identity = (context.installation_id, context.panel, context.capabilities, session, sources,
                            context.supports(A.SET_ROUTINE_NOTIFICATIONS, None), context.supports(A.RENAME_REMINDER, None),
                            context.supports(A.ACTIVATE_SMART_ROUTINE, None), context.supports(A.SET_PROGRAM_ACTIVE, None),
                            context.reminder_conditions(), context.program_actions())
                scope = sha256(json.dumps(identity).encode()).hexdigest()
        if scope is None or scope != self._scope:
            self.clear()
            self._scope = scope
            self._sources = {source: _empty() for source in sources} if scope is not None else {}
        return scope is not None

    def begin(self, context: ManagementContext, session: object, action: A, desired: Mapping[str, Any], *, now: float,
              today: date | None = None) -> RoutineIntent:
        opened = _clock(now)
        if (not self.synchronize(context, session) or not isinstance(action, A) or action not in ROUTINE_ACTIONS
            or not context.supports(action, None) or not isinstance(desired, Mapping)):
            raise ManagementError("Routine management scope is unavailable")
        if self._pending is not None:
            raise ManagementError("Another routine operation is already in progress")
        if action is A.LIST_ROUTINES:
            try:
                source = RoutineKind(desired.get("variant", "legacy")).value
            except (TypeError, ValueError):
                raise ManagementError("Choose one available routine source") from None
            if set(desired) - {"variant"} or source not in self._sources:
                raise ManagementError("Choose one available routine source")
        elif action is A.SET_ROUTINE_NOTIFICATIONS:
            source = "legacy"
            if set(desired) - {"only_failures", "expected"} or type(desired.get("only_failures")) is not bool or "expected" in desired and type(desired["expected"]) is not bool:
                raise ManagementError("Read the routine notification preference before editing")
        elif action is A.ACTIVATE_SMART_ROUTINE:
            source = "smart"
            intent = SmartRoutineActivation.from_values(desired)
            observed = _reviewed_value(self._sources[source], opened)
            reviews = [row["activation"] for row in observed.get("items", ())
                       if row.get("activation", {}).get("routine_ref") == intent.reference]
            if not reviews or reviews[0]["routine_state"] != intent.expected or any(review != reviews[0] for review in reviews):
                raise ManagementError("Read the current Smart Routine before activating it")
            desired = {**desired, "previous_active": reviews[0]["active"]}
        elif action in PROGRAM_EDIT_ACTIONS:
            source = "legacy"
            program_intent = weekly_program_intent(action, desired)
            observed = _reviewed_value(self._sources[source], opened)
            row = _program_row(observed, program_intent.reference, program_intent.expected)
            program = LegacyProgram.from_row({**row, "idSch": "projection"})
            desired = {**desired, "changed": program_intent.desired(program) != program}
        elif action is A.CREATE_PROGRAM:
            source = "legacy"
            program_creation = LegacyProgramCreation.from_values(desired, context.program_actions())
            observed = _reviewed_value(self._sources[source], opened)
            roster = observed.get("program_roster", {})
            if roster.get("state") != program_creation.expected or program_creation.mode not in roster["actions"] or today is None:
                raise ManagementError("Read the current weekly program list before creating a program")
            program_creation.require_date(today)
        elif action is A.DELETE_PROGRAM:
            source = "legacy"
            program_deletion = LegacyProgramDeletion.from_values(desired)
            observed = _reviewed_value(self._sources[source], opened)
            if observed.get("program_roster", {}).get("state") != program_deletion.roster:
                raise ManagementError("Read the current weekly program list before deleting a program")
            row = _program_row(observed, program_deletion.reference, program_deletion.expected)
            desired = {**desired, "name": row["description"]}
        elif action is A.CREATE_REMINDER:
            source = "protect_me"
            creation = ReminderCreation.from_values(desired, context.reminder_conditions())
            observed = _reviewed_value(self._sources[source], opened)
            if observed.get("creation", {}).get("expected") != creation.expected or today is None:
                raise ManagementError("Read the current Conéctame reminder list before creating a reminder")
            creation.require_date(today)
        elif action is A.DELETE_REMINDER:
            source = "protect_me"
            deletion = ReminderDeletion.from_values(desired)
            observed = _reviewed_value(self._sources[source], opened)
            review = {"reminder_ref": deletion.reference, "expected": deletion.expected}
            reminder_row = next((item for item in observed.get("items", ()) if item.get("deletion") == review), None)
            if reminder_row is None:
                raise ManagementError("Read the current Conéctame reminder before deleting it")
            desired = {**desired, "name": reminder_row["description"]}
        else:
            source = "protect_me"
            if (set(desired) - {"reminder_ref", "expected", *_edit_fields(action)} or not _digest(desired.get("reminder_ref"))
                or (action is not A.RENAME_REMINDER or "expected" in desired) and not _digest(desired.get("expected"))):
                raise ManagementError("Read the Conéctame reminder before editing")
            if action is A.SET_REMINDER_SCHEDULE:
                ReminderSchedule.from_values(desired)
            elif action is A.SET_REMINDER_ACTIVE:
                reminder_active(desired.get("active"))
            else:
                reminder_name(desired.get("name"))
        assert self._scope is not None
        token = RoutineIntent(self._scope, source, action, tuple(desired.items()), opened, opened + 300)
        if action is not A.SET_ROUTINE_NOTIFICATIONS:
            self._sources[source] = _empty(self._sources[source], "pending")
        if source == "legacy" and action not in PROGRAM_WRITE_ACTIONS:
            self._preference = _empty(self._preference, "pending")
        if action in REMINDER_WRITE_ACTIONS:
            self._change = _empty(self._change, "pending")
        if action is A.ACTIVATE_SMART_ROUTINE:
            self._smart_change = _empty(self._smart_change, "pending")
        if action in PROGRAM_WRITE_ACTIONS:
            self._program_results[action] = _empty(self._program_results[action], "pending")
        self._pending = token
        self.revision += 1
        return token

    def _current(self, token: RoutineIntent) -> bool:
        return isinstance(token, RoutineIntent) and self._pending is token and self._scope == token.scope

    def fail(self, token: RoutineIntent) -> bool:
        if not self._current(token):
            return False
        if token.action is not A.SET_ROUTINE_NOTIFICATIONS:
            self._sources[token.source] = _empty(self._sources[token.source], "unconfirmed")
        if token.source == "legacy" and token.action not in PROGRAM_WRITE_ACTIONS:
            self._preference = _empty(self._preference, "unconfirmed")
        if token.action in REMINDER_WRITE_ACTIONS:
            self._change = _empty(self._change, "unconfirmed")
        if token.action is A.ACTIVATE_SMART_ROUTINE:
            self._smart_change = _empty(self._smart_change, "unconfirmed")
        if token.action in PROGRAM_WRITE_ACTIONS:
            self._program_results[token.action] = _empty(self._program_results[token.action], "unconfirmed")
        self._pending = None
        self.revision += 1
        return True

    def confirm(self, token: RoutineIntent, result: Mapping[str, Any], *, now: float, observed_at: float) -> bool:
        if not self._current(token):
            return False
        try:
            current, wall = _clock(now), _clock(observed_at)
            if not token.opened_at <= current < token.deadline or not isinstance(result, Mapping):
                raise ManagementError("Routine result requires reconciliation")
            wanted = dict(token.desired)
            if token.action is A.LIST_ROUTINES:
                data, preference = _list(token.source, result)
                self._sources[token.source] = _observed(data, self._sources[token.source], current, wall, self.revision + 1)
                if token.source == "legacy":
                    self._preference = _observed(preference, self._preference, current, wall, self.revision + 1)
            elif token.action is A.SET_ROUTINE_NOTIFICATIONS:
                if set(result) != {"notify_only_failures", "changed"} or result["notify_only_failures"] is not wanted["only_failures"] or type(result["changed"]) is not bool:
                    raise ManagementError("Routine preference was not confirmed")
                self._preference = _observed(result["notify_only_failures"], self._preference, current, wall, self.revision + 1)
            elif token.action is A.ACTIVATE_SMART_ROUTINE:
                if (set(result) != {"routine_ref", "routine_state", "active", "changed"} or result["active"] is not True
                        or result["routine_ref"] != wanted["routine_ref"] or not _digest(result["routine_state"])
                        or result["changed"] is not (not wanted["previous_active"])):
                    raise ManagementError("Smart Routine activation could not be confirmed")
                self._sources[token.source] = _empty(self._sources[token.source], "stale")
                self._smart_change = _observed(dict(result), self._smart_change, current, wall, self.revision + 1)
            elif token.action in PROGRAM_WRITE_ACTIONS:
                program_receipt = _program_receipt(token.action, wanted, result)
                self._sources[token.source] = _empty(self._sources[token.source], "stale")
                self._program_results[token.action] = _observed(program_receipt, self._program_results[token.action], current, wall, self.revision + 1)
            else:
                receipt = _reminder_receipt(token.action, wanted, result)
                self._sources[token.source] = _empty(self._sources[token.source], "stale")
                self._change = _observed(receipt, self._change, current, wall, self.revision + 1)
            self._pending = None
            self.revision += 1
            return True
        except ManagementError:
            self.fail(token)
            return False

    def expire(self, *, now: float) -> None:
        current = _clock(now)
        if self._pending is not None and current >= self._pending.deadline:
            self.fail(self._pending)
        for item in [*self._sources.values(), self._preference, self._change, self._smart_change, *self._program_results.values()]:
            if item["expires_at"] is not None and current >= item["expires_at"]:
                item.update(state="stale", value=None, expires_at=None, receipt=None)
                self.revision += 1

    def next_expiry(self) -> float | None:
        deadlines = [x["expires_at"] for x in [*self._sources.values(), self._preference, self._change, self._smart_change, *self._program_results.values()] if x["expires_at"] is not None]
        if self._pending is not None:
            deadlines.append(self._pending.deadline)
        return min(deadlines) if deadlines else None

    def view(self, context: ManagementContext | None, session: object, *, now: float) -> dict[str, Any]:
        self.synchronize(context, session)
        self.expire(now=now)
        return {"instance_id": self._instance_id, "sources": {source: _public(value) for source, value in self._sources.items()},
                "notification_preference": _public(self._preference), "reminder_change": _public(self._change),
                "smart_activation": _public(self._smart_change),
                "program_activation": _public(self._program_results[A.SET_PROGRAM_ACTIVE]),
                "program_edit": _public(self._program_results[A.EDIT_PROGRAM]),
                "program_creation": _public(self._program_results[A.CREATE_PROGRAM]),
                "program_deletion": _public(self._program_results[A.DELETE_PROGRAM])}
