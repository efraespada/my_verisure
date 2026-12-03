"""Session-bound routine observations use only synthetic provider projections.

Generated with ha-integration@aurora-smart-home v1.1.0
https://github.com/tonylofgren/aurora-smart-home
"""

from dataclasses import replace
from datetime import date

import pytest

from custom_components.my_verisure.core.application.management import ManagementAction as A, ManagementContext, ManagementError
from custom_components.my_verisure.core.application.routine_settings_state import RoutineSettingsState
from custom_components.my_verisure.core.tests.unit.test_legacy_program_activation import weekly_edit, weekly_program
from custom_components.my_verisure.core.tests.unit.test_legacy_program_membership import available_program_services, program_creation


def context(**changes):
    return replace(ManagementContext("synthetic", "SDVFAST", "permissions", {"60": {}, "62": {}, "519": {}, "524": {}}), **changes)


def reminder(**changes):
    return {"description": "Synthetic reminder", "active": False, "action": "PARCIAL", "repeat": True,
        "prenotification": False, "startDate": "2028-02-29", "endDate": None, "days": "1000010", "time": "20:30",
        "onFly": False, "cancel": False, "postpone": False, "postponeTime": None,
        "reminder_ref": "a" * 64, "reminder_state": "b" * 64, **changes}


def view(state, ctx=None, now=0, session="PRIVATE_SESSION"):
    return state.view(ctx or context(), session, now=now)


def read(state, source="legacy", result=None, now=0):
    token = state.begin(context(), "PRIVATE_SESSION", A.LIST_ROUTINES, {"variant": source}, now=now)
    result = result if result is not None else {"items": [], "legal": True, "notify_only_failures": False}
    assert state.confirm(token, result, now=now, observed_at=1000 + now)
    return view(state, now=now)


_PROGRAM_REVIEW = {"program_ref": "a" * 64, "program_state": "b" * 64}


def _read_program_roster(state, preview, *, legal=True):
    ctx = context(services=available_program_services("PERI"))
    token = state.begin(ctx, "PRIVATE_SESSION", A.LIST_ROUTINES, {"variant": "legacy"}, now=0)
    assert state.confirm(token, {"items": [{**weekly_program(), **_PROGRAM_REVIEW}], "program_roster": preview,
                                 "legal": legal, "notify_only_failures": False}, now=1, observed_at=1001)
    return ctx


@pytest.mark.parametrize("preview", [
    {"state": "f" * 64, "actions": "PERI"},
    {"state": "f" * 64, "actions": ["ARM"]},
    {"state": "f" * 64, "actions": ["PERI", "PERI"]},
    {"state": "invalid", "actions": ["PERI"]},
    {"state": "f" * 64, "actions": ["PERI"], "private": "do not retain"},
])
def test_program_roster_projection_removes_invalid_membership_authority(preview):
    state = RoutineSettingsState()
    ctx = _read_program_roster(state, preview)
    collection = view(state, ctx, now=2)["sources"]["legacy"]["value"]
    assert "program_roster" not in collection
    assert collection["items"][0]["program_ref"] == _PROGRAM_REVIEW["program_ref"]


@pytest.mark.parametrize("problem", ["expired", "roster", "mode", "no_today", "past", "permission", "consent"])
def test_program_create_requires_a_current_roster_mode_and_civil_date(problem):
    state = RoutineSettingsState()
    ctx = _read_program_roster(state, {"state": "f" * 64, "actions": [] if problem == "mode" else ["PERI"]},
                               legal=problem != "consent")
    if problem == "permission":
        ctx = replace(ctx, services=available_program_services("ARMNIGHT"))
    values = program_creation(expected=("d" if problem == "roster" else "f") * 64)
    today = None if problem == "no_today" else date(2027, 2, 2 if problem == "past" else 1)
    with pytest.raises(ManagementError):
        state.begin(ctx, "PRIVATE_SESSION", A.CREATE_PROGRAM, values, today=today, now=301 if problem == "expired" else 2)


@pytest.mark.parametrize("action,result_key,patch", [
    (A.CREATE_PROGRAM, "program_creation", {"active": 0}),
    (A.CREATE_PROGRAM, "program_creation", {"created": 1}),
    (A.CREATE_PROGRAM, "program_creation", {"name": "Other"}),
    (A.DELETE_PROGRAM, "program_deletion", {"deleted": 1}),
    (A.DELETE_PROGRAM, "program_deletion", {"name": "Other"}),
])
def test_program_membership_receipt_rejects_mismatched_results_and_other_concurrent_operations(action, result_key, patch):
    state = RoutineSettingsState()
    ctx = _read_program_roster(state, {"state": "f" * 64, "actions": ["PERI"]})
    values = program_creation(expected="f" * 64) if action is A.CREATE_PROGRAM else {
        "program_ref": "a" * 64, "expected": "b" * 64, "roster": "f" * 64,
    }
    token = state.begin(ctx, "PRIVATE_SESSION", action, values, today=date(2027, 2, 1), now=2)
    with pytest.raises(ManagementError, match="already in progress"):
        state.begin(ctx, "PRIVATE_SESSION", A.LIST_ROUTINES, {"variant": "legacy"}, now=3)
    if action is A.CREATE_PROGRAM:
        result = {key: value for key, value in values.items() if key != "expected"} | {
            "created": True, "active": True, "program_ref": "d" * 64, "program_state": "e" * 64,
        }
    else:
        result = {"deleted": True, **_PROGRAM_REVIEW, "name": weekly_program()["description"]}
    assert not state.confirm(token, {**result, **patch}, now=4, observed_at=1004)
    visible = view(state, ctx, now=4)
    assert visible[result_key]["state"] == "unconfirmed"
    assert visible["notification_preference"]["value"] is False


@pytest.mark.parametrize("condition", ["consent", "duplicate", "reserved", "bad_digest", "unstructured_date", "stale", "session", "wrong_review"])
def test_program_requires_a_single_recent_editable_row_in_the_current_scope(condition):
    state = RoutineSettingsState()
    row = {**weekly_program(), **_PROGRAM_REVIEW}
    if condition == "reserved":
        row["action"] = "ARM"
    if condition == "bad_digest":
        row["program_state"] = "incorrect"
    if condition == "unstructured_date":
        row["endDate"] = []
    items = [row] * (2 if condition == "duplicate" else 1)
    snapshot = read(state, result={"items": items, "legal": condition != "consent", "notify_only_failures": False})
    projected = snapshot["sources"]["legacy"]["value"]["items"]
    assert ("program_ref" in projected[0]) is (condition in {"stale", "session", "wrong_review"})
    assert "synthetic-program" not in repr(projected)
    values = {"program_ref": "a" * 64, "expected": ("c" if condition == "wrong_review" else "b") * 64, "active": True}
    with pytest.raises(ManagementError, match="Read the current weekly panel program"):
        state.begin(context(), "other" if condition == "session" else "PRIVATE_SESSION", A.SET_PROGRAM_ACTIVE,
                    values, now=301 if condition == "stale" else 2)


@pytest.mark.parametrize("outcome", ["changed", "no_op", "wrong_value", "wrong_ref", "wrong_changed", "wrong_digest", "expired", "failed"])
@pytest.mark.parametrize("action,result_key", [(A.SET_PROGRAM_ACTIVE, "program_activation"), (A.EDIT_PROGRAM, "program_edit")])
def test_program_receipt_keeps_independent_preference_and_rejects_late_or_wrong_results(outcome, action, result_key):
    state = RoutineSettingsState()
    original = weekly_program(time="20:30:00")
    read(state, result={"items": [{**original, **_PROGRAM_REVIEW}], "legal": True, "notify_only_failures": False})
    changed = outcome != "no_op"
    if action is A.EDIT_PROGRAM:
        values = weekly_edit() if changed else weekly_edit(name=original["description"], start_date="2027-02-01",
                                                          end_date=None, time="20:30", days=original["days"])
        wrong_value = {"time": "06:46"}
    else:
        values = {"program_ref": "a" * 64, "expected": "b" * 64, "active": changed}
        wrong_value = {"active": 1}
    token = state.begin(context(), "PRIVATE_SESSION", action, values, now=2)
    pending = view(state, now=2)
    assert pending["sources"]["legacy"]["state"] == pending[result_key]["state"] == "pending"
    assert pending["notification_preference"]["value"] is False
    with pytest.raises(ManagementError, match="already in progress"):
        state.begin(context(), "PRIVATE_SESSION", action, values, now=3)
    wanted = {key: value for key, value in values.items() if key != "expected"} | {
        "program_state": ("c" if changed else "b") * 64, "changed": changed,
    }
    wanted.update({
        "wrong_value": wrong_value, "wrong_ref": {"program_ref": "d" * 64},
        "wrong_changed": {"changed": False}, "wrong_digest": {"program_state": "b" * 64},
    }.get(outcome, {}))
    confirmed = outcome in ("changed", "no_op")
    if outcome == "failed":
        assert state.fail(token)
    now = 302 if outcome == "expired" else 4
    assert state.confirm(token, wanted, now=now, observed_at=1000 + now) is confirmed
    snapshot = view(state, now=now)
    assert snapshot[result_key]["value"] == (wanted if confirmed else None)
    assert snapshot[result_key]["state"] == ("confirmed" if confirmed else "unconfirmed")
    assert snapshot["sources"]["legacy"]["state"] == ("stale" if confirmed else "unconfirmed")
    if outcome != "expired":
        assert snapshot["notification_preference"]["value"] is False
    if confirmed:
        assert view(state, now=304)[result_key]["last_confirmed"]["value"] == wanted


def test_families_have_independent_receipts_and_expiry_without_query_or_private_ids():
    state = RoutineSettingsState()
    first = read(state)
    assert first["sources"]["legacy"]["value"] == {"items": [], "legal": True}
    assert first["notification_preference"]["value"] is False
    assert first["notification_preference"]["receipt"] == first["sources"]["legacy"]["receipt"] == 2
    read(state, "protect_me", {"items": [reminder(idSch="PRIVATE_ID", token="PRIVATE_TOKEN")], "legal": True}, now=100)
    snapshot = view(state, now=100)
    assert snapshot["sources"]["legacy"]["observed_at"] == 1000
    assert snapshot["sources"]["protect_me"]["observed_at"] == 1100
    assert snapshot["sources"]["protect_me"]["receipt"] > snapshot["sources"]["legacy"]["receipt"]
    assert all(value not in repr(vars(state)) + repr(snapshot) for value in ("PRIVATE_SESSION", "PRIVATE_ID", "PRIVATE_TOKEN"))
    assert state.next_expiry() == 300
    expired = view(state, now=300)
    assert expired["sources"]["legacy"]["state"] == "stale"
    assert expired["sources"]["legacy"]["value"] is None
    assert expired["sources"]["legacy"]["last_confirmed"]["observed_at"] == 1000
    assert expired["sources"]["protect_me"]["state"] == "confirmed"
    snapshot["sources"]["protect_me"]["value"]["items"][0]["description"] = "Changed locally"
    assert view(state, now=300)["sources"]["protect_me"]["value"]["items"][0]["description"] == "Synthetic reminder"


def test_preference_change_never_re_dates_the_collection_and_requires_exact_confirmation():
    state = RoutineSettingsState(); read(state)
    token = state.begin(context(), "PRIVATE_SESSION", A.SET_ROUTINE_NOTIFICATIONS, {"only_failures": True, "expected": False}, now=20)
    pending = view(state, now=20)
    assert pending["notification_preference"]["state"] == "pending" and pending["notification_preference"]["value"] is None
    assert pending["sources"]["legacy"]["state"] == "confirmed"
    assert state.confirm(token, {"notify_only_failures": True, "changed": True}, now=21, observed_at=1021)
    assert view(state, now=21)["notification_preference"]["observed_at"] == 1021
    assert view(state, now=21)["sources"]["legacy"]["observed_at"] == 1000
    assert view(state, now=21)["notification_preference"]["receipt"] > view(state, now=21)["sources"]["legacy"]["receipt"]
    token = state.begin(context(), "PRIVATE_SESSION", A.SET_ROUTINE_NOTIFICATIONS, {"only_failures": False}, now=22)
    assert not state.confirm(token, {"notify_only_failures": 0, "changed": True}, now=23, observed_at=1023)
    assert view(state, now=23)["notification_preference"]["state"] == "unconfirmed"
    assert not state.fail(token)


def test_rename_publishes_only_its_verified_receipt_and_requires_another_explicit_list():
    state = RoutineSettingsState(); read(state, "protect_me", {"items": [reminder()], "legal": True})
    values = {"reminder_ref": "a" * 64, "name": "New synthetic name", "expected": "b" * 64}
    token = state.begin(context(), "PRIVATE_SESSION", A.RENAME_REMINDER, values, now=10)
    values["name"] = "Changed locally"
    assert state.confirm(token, {"name": "New synthetic name", "changed": True, "reminder_state": "c" * 64}, now=11, observed_at=1011)
    result = view(state, now=11)
    assert result["sources"]["protect_me"]["state"] == "stale"
    assert result["sources"]["protect_me"]["last_confirmed"]["observed_at"] == 1000
    assert result["reminder_change"]["value"] == {"reminder_ref": "a" * 64, "name": "New synthetic name", "changed": True, "reminder_state": "c" * 64}
    assert not state.confirm(token, {}, now=11, observed_at=1011)


@pytest.mark.parametrize("change", [{"installation_id": "other"}, {"panel": "SDVECU"}, {"services": {"60": {}}},
                                    {"capabilities": "new-permissions"}])
def test_scope_and_permission_changes_discard_history_and_late_results(change):
    state = RoutineSettingsState(); read(state)
    token = state.begin(context(), "PRIVATE_SESSION", A.LIST_ROUTINES, {}, now=1)
    snapshot = view(state, context(**change), now=2)
    assert all(item["last_confirmed"] is None for item in snapshot["sources"].values())
    assert not state.confirm(token, {"items": []}, now=2, observed_at=1002)


@pytest.mark.parametrize("active,result", [(True, True), (False, False), (False, 0), (False, True)])
def test_activation_receipt_requires_same_boolean_and_keeps_prior_list_separately_dated(active, result):
    state = RoutineSettingsState()
    read(state, "protect_me", {"items": [reminder()], "legal": True}, now=1)
    desired = {"reminder_ref": "a" * 64, "expected": "b" * 64, "active": active}
    token = state.begin(context(), "PRIVATE_SESSION", A.SET_REMINDER_ACTIVE, desired, now=2)
    with pytest.raises(ManagementError):
        state.begin(context(), "PRIVATE_SESSION", A.SET_REMINDER_ACTIVE, desired, now=3)
    assert view(state, now=2)["reminder_change"]["state"] == "pending"
    response = {"active": result, "changed": True, "reminder_state": "c" * 64}
    assert state.confirm(token, response, now=3, observed_at=1003) is (active is result)
    snapshot = view(state, now=3)
    source = snapshot["sources"]["protect_me"]
    assert source["last_confirmed"]["observed_at"] == 1001 and source["value"] is None
    if active is result:
        assert snapshot["reminder_change"]["value"] == {"reminder_ref": "a" * 64, **response}
        assert source["state"] == "stale"
    else:
        assert snapshot["reminder_change"]["state"] == "unconfirmed"


@pytest.mark.parametrize("changes", [{"expected": None}, {"active": 0}])
def test_invalid_activation_intent_does_not_create_pending_state(changes):
    state = RoutineSettingsState()
    with pytest.raises(ManagementError):
        state.begin(context(), "PRIVATE_SESSION", A.SET_REMINDER_ACTIVE, {
            "reminder_ref": "a" * 64, "expected": "b" * 64, "active": True, **changes,
        }, now=1)
    assert view(state, now=1)["reminder_change"]["state"] == "unknown"
    state.clear(); state.clear()


@pytest.mark.parametrize("failure", ["ok", "date", "mask", "extra", "expiry"])
def test_schedule_receipt_requires_every_reviewed_field_and_a_current_scope(failure):
    state = RoutineSettingsState()
    read(state, "protect_me", {"items": [reminder()], "legal": True}, now=1)
    schedule = {"start_date": "2028-02-29", "end_date": None, "time": "18:45", "days": "1010000"}
    desired = {"reminder_ref": "a" * 64, "expected": "b" * 64, **schedule}
    token = state.begin(context(), "PRIVATE_SESSION", A.SET_REMINDER_SCHEDULE, desired, now=2)
    response = {**schedule, "changed": True, "reminder_state": "c" * 64, **{
        "date": {"end_date": "2028-03-05"}, "mask": {"days": "0000001"}, "extra": {"active": True},
    }.get(failure, {})}
    now = 302 if failure == "expiry" else 3
    assert state.confirm(token, response, now=now, observed_at=1000 + now) is (failure == "ok")
    snapshot = view(state, now=now)
    if failure == "ok":
        assert snapshot["reminder_change"]["value"] == {"reminder_ref": "a" * 64, **response}
        assert snapshot["sources"]["protect_me"]["state"] == "stale"
    else:
        assert snapshot["reminder_change"]["state"] == "unconfirmed"


_CREATION = {"expected": "a" * 64, "conditions": ["TOTAL", "PARCIAL"]}
_NEW_REMINDER = {"start_date": "2028-02-29", "end_date": None, "time": "18:45", "days": "0100000",
                 "name": "Synthetic new reminder", "condition": "PARCIAL"}


@pytest.mark.parametrize("legal,preview", [(None, _CREATION), (False, _CREATION), (True, []),
    (True, {**_CREATION, "extra": "PRIVATE"}), (True, {**_CREATION, "expected": None}),
    (True, {**_CREATION, "conditions": ["PARCIAL"]}), (True, _CREATION)])
def test_creation_preview_requires_consent_and_the_bounded_roster_schema(legal, preview):
    state = RoutineSettingsState()
    result = read(state, "protect_me", {"items": [], "legal": legal, "creation": preview})
    value = result["sources"]["protect_me"]["value"]
    assert ("creation" in value) is (legal is True and preview == _CREATION)


@pytest.mark.parametrize("failure", ["missing", "changed", "expired", "no_date", "past", "session", "perimeter_grant"])
def test_creation_requires_a_fresh_local_roster_and_current_ha_civil_date(failure):
    state = RoutineSettingsState()
    if failure != "missing":
        read(state, "protect_me", {"items": [], "legal": True, "creation": _CREATION}, now=1)
    desired = {**_NEW_REMINDER, "expected": "b" * 64 if failure == "changed" else _CREATION["expected"]}
    today = None if failure == "no_date" else date(2028, 3, 1) if failure == "past" else date(2028, 2, 29)
    ctx = context()
    if failure == "perimeter_grant":
        ctx = replace(ctx, services={**ctx.services, "33": {}})
    with pytest.raises(ManagementError):
        state.begin(ctx, "other" if failure == "session" else "PRIVATE_SESSION", A.CREATE_REMINDER, desired,
                    now=301 if failure == "expired" else 2, today=today)
    assert view(state, ctx, now=2)["reminder_change"]["state"] == "unknown"


@pytest.mark.parametrize("bad", [{"active": 1}, {"created": False}, {"reminder_ref": "invalid"},
                                 {"time": "18:44"}, {"condition": "TOTAL"}, None])
def test_creation_publishes_only_a_matching_receipt_and_blocks_replays(bad):
    state = RoutineSettingsState()
    read(state, "protect_me", {"items": [], "legal": True, "creation": _CREATION}, now=1)
    today = date(2028, 2, 29)
    desired = {**_NEW_REMINDER, "expected": _CREATION["expected"]}
    token = state.begin(context(), "PRIVATE_SESSION", A.CREATE_REMINDER, desired, now=2, today=today)
    with pytest.raises(ManagementError, match="already in progress"):
        state.begin(context(), "PRIVATE_SESSION", A.CREATE_REMINDER, desired, now=2, today=today)
    result = {**_NEW_REMINDER, "created": True, "active": False, "reminder_ref": "b" * 64, "reminder_state": "c" * 64, **(bad or {})}
    assert state.confirm(token, result, now=3, observed_at=1003) is (bad is None)
    with pytest.raises(ManagementError, match="Read the current"):
        state.begin(context(), "PRIVATE_SESSION", A.CREATE_REMINDER, desired, now=4, today=today)
    post = view(state, now=4)
    if bad is None:
        assert post["sources"]["protect_me"]["state"] == "stale"
        assert post["reminder_change"]["value"] == result
    else:
        assert post["reminder_change"]["state"] == "unconfirmed"


_DELETION = {"reminder_ref": "a" * 64, "expected": "d" * 64}
_SMART = {"routine_ref": "a" * 64, "routine_state": "e" * 64, "active": False}


@pytest.mark.parametrize("legal,review,active", [
    (True, _SMART, False), (False, _SMART, False), (True, None, False), (True, {**_SMART, "token": "PRIVATE"}, False),
    (True, {**_SMART, "routine_ref": "bad"}, False), (True, {**_SMART, "routine_state": None}, False),
    (True, {**_SMART, "active": 0}, False), (True, _SMART, True),
])
def test_smart_review_requires_explicit_consent_and_the_observed_state(legal, review, active):
    state = RoutineSettingsState()
    data = read(state, "smart", {"items": [{"active": active, "activation": review}], "legal": legal})
    item = data["sources"]["smart"]["value"]["items"][0]
    assert ("activation" in item) is (legal is True and review is _SMART and active is False)


@pytest.mark.parametrize("failure", ["expired", "changed", "different_group", "ambiguous", "session"])
def test_smart_activation_requires_a_current_matching_group_in_the_same_session(failure):
    state = RoutineSettingsState()
    valid = {"active": False, "activation": _SMART}
    conflict = {**valid, "activation": {**_SMART, "routine_state": "c" * 64}}
    read(state, "smart", {"items": [valid, conflict] if failure == "ambiguous" else [valid], "legal": True}, now=1)
    values = {"routine_ref": "c" * 64 if failure == "different_group" else _SMART["routine_ref"],
              "expected": "c" * 64 if failure == "changed" else _SMART["routine_state"]}
    with pytest.raises(ManagementError):
        state.begin(context(), "other" if failure == "session" else "PRIVATE_SESSION", A.ACTIVATE_SMART_ROUTINE, values,
                    now=301 if failure == "expired" else 2)


@pytest.mark.parametrize("previous", [False, True])
@pytest.mark.parametrize("bad", [None, {"active": False}, {"changed": 0}, {"routine_ref": "b" * 64}, {"routine_state": None}, {"token": "PRIVATE"}])
def test_smart_receipt_validates_the_same_group_and_keeps_reminder_receipts_independent(previous, bad):
    state = RoutineSettingsState()
    reviewed = {**_SMART, "active": previous}
    read(state, "smart", {"items": [{"active": previous, "activation": reviewed}], "legal": True}, now=1)
    token = state.begin(context(), "PRIVATE_SESSION", A.ACTIVATE_SMART_ROUTINE,
                        {"routine_ref": reviewed["routine_ref"], "expected": reviewed["routine_state"]}, now=2)
    result = {**reviewed, "active": True, "changed": not previous, **(bad or {})}
    assert state.confirm(token, result, now=3, observed_at=1003) is (bad is None)
    snapshot = view(state, now=3)
    assert snapshot["reminder_change"]["state"] == "unknown"
    assert snapshot["smart_activation"]["state"] == ("confirmed" if bad is None else "unconfirmed")
    if bad is None:
        assert snapshot["smart_activation"]["value"] == result
        assert snapshot["sources"]["smart"]["state"] == "stale"


@pytest.mark.parametrize("failure", ["ok", "legal", "unknown", "extra", "ref", "digest", "duplicate", "invalid"])
def test_reminder_deletion_preview_requires_a_complete_and_unique_consent_scoped_row(failure):
    state = RoutineSettingsState()
    preview = {"unknown": [], "extra": {**_DELETION, "private": "PRIVATE"}, "ref": {**_DELETION, "reminder_ref": None},
               "digest": {**_DELETION, "expected": "bad"}}.get(failure, _DELETION)
    row = reminder(deletion=preview, postpone=True, postponeTime=5)
    if failure == "invalid":
        row.pop("postponeTime")
    result = read(state, "protect_me", {"items": [row, row] if failure == "duplicate" else [row], "legal": failure != "legal"})
    items = result["sources"]["protect_me"]["value"]["items"]
    assert all(("deletion" in item) is (failure == "ok") for item in items)
    assert all("reminder_state" not in item for item in items)


@pytest.mark.parametrize("failure", ["missing", "expired", "changed", "wrong_resource", "wrong_session"])
def test_reminder_deletion_requires_the_exact_current_projection(failure):
    state = RoutineSettingsState()
    if failure != "missing":
        read(state, "protect_me", {"items": [reminder(deletion=_DELETION)], "legal": True}, now=1)
    desired = {**_DELETION, **{"changed": {"expected": "b" * 64}, "wrong_resource": {"reminder_ref": "b" * 64}}.get(failure, {})}
    with pytest.raises(ManagementError):
        state.begin(context(), "other" if failure == "wrong_session" else "PRIVATE_SESSION", A.DELETE_REMINDER, desired,
                    now=301 if failure == "expired" else 2)
    assert view(state, now=2)["reminder_change"]["state"] == "unknown"


@pytest.mark.parametrize("changes", [{"deleted": 1}, {"name": "Different"}, {"deletion_state": "e" * 64}, {"extra": "PRIVATE"}, None])
def test_reminder_deletion_receipt_matches_name_and_reference_or_requires_reconciliation(changes):
    state = RoutineSettingsState()
    row = reminder(deletion=_DELETION)
    read(state, "protect_me", {"items": [row], "legal": True}, now=1)
    token = state.begin(context(), "PRIVATE_SESSION", A.DELETE_REMINDER, _DELETION, now=2)
    response = {"deleted": True, "reminder_ref": _DELETION["reminder_ref"], "deletion_state": _DELETION["expected"],
                "name": row["description"], **(changes or {})}
    assert state.confirm(token, response, now=3, observed_at=1003) is (changes is None)
    with pytest.raises(ManagementError, match="Read the current"):
        state.begin(context(), "PRIVATE_SESSION", A.DELETE_REMINDER, _DELETION, now=4)
    observed = view(state, now=4)
    if changes is None:
        assert observed["sources"]["protect_me"]["state"] == "stale"
        assert observed["reminder_change"]["value"] == response
    else:
        assert observed["reminder_change"]["state"] == "unconfirmed"


def test_duplicate_pending_failure_expiry_and_recovery_are_single_use():
    state = RoutineSettingsState(); read(state)
    token = state.begin(context(), "PRIVATE_SESSION", A.LIST_ROUTINES, {}, now=10)
    with pytest.raises(ManagementError):
        state.begin(context(), "PRIVATE_SESSION", A.LIST_ROUTINES, {}, now=11)
    assert state.next_expiry() == 310
    state.expire(now=310)
    assert view(state, now=310)["sources"]["legacy"]["state"] == "unconfirmed"
    assert not state.confirm(token, {"items": []}, now=310, observed_at=1310)
    assert read(state, now=311)["sources"]["legacy"]["state"] == "confirmed"


@pytest.mark.parametrize("session", [None, "", " ", 1, "x" * 16385])
def test_invalid_session_has_no_observations_or_authority(session):
    state = RoutineSettingsState(); read(state)
    assert state.view(context(), session, now=0)["sources"] == {}
    with pytest.raises(ManagementError):
        state.begin(context(), session, A.LIST_ROUTINES, {}, now=0)


@pytest.mark.parametrize("changes", [{"panel": "unknown"}, {"panel": []}, {"installation_id": None},
    {"installation_id": " "}, {"installation_id": "x" * 129}, {"installation_id": "bad\0"},
    {"capabilities": None}, {"capabilities": " "}, {"services": None}, {"services": {}}])
def test_unknown_or_malformed_context_cannot_keep_observations(changes):
    state = RoutineSettingsState(); read(state)
    assert not state.synchronize(context(**changes), "PRIVATE_SESSION")
    assert state.view(None, None, now=0)["sources"] == {}
    assert state.next_expiry() is None
    assert not state.fail(None)


@pytest.mark.parametrize("action,values", [
    ("list_routines", {}), (A.GET_COMFORT, {}), (A.LIST_ROUTINES, None),
    (A.LIST_ROUTINES, {"variant": []}), (A.LIST_ROUTINES, {"variant": "unknown"}),
    (A.LIST_ROUTINES, {"password": "PRIVATE"}),
    (A.SET_ROUTINE_NOTIFICATIONS, {}), (A.SET_ROUTINE_NOTIFICATIONS, {"only_failures": 1}),
    (A.SET_ROUTINE_NOTIFICATIONS, {"only_failures": True, "expected": None}),
    (A.SET_ROUTINE_NOTIFICATIONS, {"only_failures": True, "extra": "PRIVATE"}),
    (A.RENAME_REMINDER, {"reminder_ref": "bad", "name": "Synthetic"}),
    (A.RENAME_REMINDER, {"reminder_ref": "a" * 64, "name": "Synthetic", "expected": None}),
    (A.RENAME_REMINDER, {"reminder_ref": "a" * 64, "name": "Synthetic", "extra": "PRIVATE"}),
    (A.RENAME_REMINDER, {"reminder_ref": "a" * 64, "name": ""}),
])
def test_invalid_intents_are_fixed_and_never_publish_their_inputs(action, values):
    state = RoutineSettingsState()
    with pytest.raises(ManagementError) as error:
        state.begin(context(), "PRIVATE_SESSION", action, values, now=0)
    assert "PRIVATE" not in str(error.value) + repr(view(state))


def test_each_source_and_write_needs_its_own_current_entitlement():
    state = RoutineSettingsState(); ctx = context(services={"60": {}})
    with pytest.raises(ManagementError):
        state.begin(ctx, "PRIVATE_SESSION", A.LIST_ROUTINES, {"variant": "protect_me"}, now=0)
    with pytest.raises(ManagementError):
        state.begin(ctx, "PRIVATE_SESSION", A.RENAME_REMINDER, {"reminder_ref": "a" * 64, "name": "Synthetic"}, now=0)
    token = state.begin(ctx, "PRIVATE_SESSION", A.SET_ROUTINE_NOTIFICATIONS, {"only_failures": False}, now=0)
    assert state.confirm(token, {"notify_only_failures": False, "changed": False}, now=0, observed_at=1000)


@pytest.mark.parametrize("result", [None, [], {}, {"items": None}, {"items": [None]},
    {"items": [{}] * 257}, {"items": [], "secret": "PRIVATE"}])
def test_unshaped_lists_never_publish_private_or_ambiguous_values(result):
    state = RoutineSettingsState(); read(state)
    token = state.begin(context(), "PRIVATE_SESSION", A.LIST_ROUTINES, {}, now=5)
    assert not state.confirm(token, result, now=5, observed_at=1005)
    assert view(state, now=5)["sources"]["legacy"]["state"] == "unconfirmed"
    assert "PRIVATE" not in repr(view(state, now=5))


def test_smart_details_are_bounded_nullable_and_do_not_create_actions_or_provider_ids():
    state = RoutineSettingsState()
    result = {"items": [{"smartRoutineType": "DAY", "schedulerType": "SCHEDULER", "active": 0,
        "smartRoutineId": "PRIVATE_ID", "schedulerInfo": {"description": "<literal>", "active": True,
            "repeat": "unknown", "days": [0, False, None, float("nan"), {}, "Mon", 10**1000],
            "postponeTime": 0, "time": 123, "startDate": "x" * 129, "token": "PRIVATE_TOKEN"},
        "reminderInfo": None}, {"schedulerInfo": {"days": [0] * 8, "postponeTime": float("inf")}}]}
    data = read(state, "smart", result)["sources"]["smart"]["value"]["items"]
    assert data[0] == {"smartRoutineType": "DAY", "schedulerType": "SCHEDULER", "active": None,
        "schedulerInfo": {"description": "<literal>", "active": True, "repeat": None,
            "days": [0, False, None, None, None, "Mon", None], "postponeTime": 0, "time": None, "startDate": None}, "reminderInfo": None}
    assert data[1] == {"schedulerInfo": {"days": None, "postponeTime": None}}
    assert "PRIVATE_" not in repr(data)
    token = state.begin(context(), "PRIVATE_SESSION", A.LIST_ROUTINES, {"variant": "door_lock"}, now=1)
    assert state.confirm(token, {"items": [{"days": "1000001", "active": False}]}, now=1, observed_at=1001)
    assert view(state, now=1)["sources"]["door_lock"]["value"] == {"items": [{"days": "1000001", "active": False}]}


@pytest.mark.parametrize("legal,rows", [(False, [reminder()]), (None, [reminder()]),
    ("true", [reminder()]), (True, [reminder(reminder_state="bad")]), (True, [reminder(reminder_ref="bad")]),
    (True, [reminder(postpone=True)]), (True, [reminder(), reminder()])])
def test_unconsented_ambiguous_or_unrepresentable_rows_have_no_edit_handles(legal, rows):
    state = RoutineSettingsState()
    result = read(state, "protect_me", {"items": rows, "legal": legal})
    data = result["sources"]["protect_me"]["value"]
    assert data["legal"] is (legal if type(legal) is bool else None)
    assert all("reminder_ref" not in row and "reminder_state" not in row for row in data["items"])


def test_absent_preference_is_unknown_and_preserves_a_separately_dated_history():
    state = RoutineSettingsState(); read(state)
    current = read(state, result={"items": [], "notify_only_failures": 0}, now=1)["notification_preference"]
    assert current["state"] == "unknown" and current["value"] is None
    assert current["observed_at"] == 1001 and current["last_confirmed"] == {"value": False, "observed_at": 1000}


@pytest.mark.parametrize("result", [{}, {"name": "Wrong", "changed": True, "reminder_state": "c" * 64},
    {"name": "New", "changed": 1, "reminder_state": "c" * 64},
    {"name": "New", "changed": False, "reminder_state": "bad"}])
def test_rename_rejects_mismatched_results_and_can_recover_after_failure(result):
    state = RoutineSettingsState()
    token = state.begin(context(), "PRIVATE_SESSION", A.RENAME_REMINDER, {"reminder_ref": "a" * 64, "name": "New"}, now=0)
    assert not state.confirm(token, result, now=1, observed_at=1001)
    assert view(state, now=1)["reminder_change"]["state"] == "unconfirmed"
    assert view(state, now=1)["sources"]["protect_me"]["state"] == "unconfirmed"
    assert read(state, "protect_me", {"items": [], "legal": True}, now=2)["sources"]["protect_me"]["state"] == "confirmed"


@pytest.mark.parametrize("clock", [None, True, -1, float("nan"), float("inf"), 10**1000])
def test_invalid_clocks_never_authorize_an_intent_or_late_result(clock):
    state = RoutineSettingsState()
    with pytest.raises(ManagementError):
        state.begin(context(), "PRIVATE_SESSION", A.LIST_ROUTINES, {}, now=clock)
    token = state.begin(context(), "PRIVATE_SESSION", A.LIST_ROUTINES, {}, now=0)
    assert not state.confirm(token, {"items": []}, now=clock, observed_at=1000)
    token = state.begin(context(), "PRIVATE_SESSION", A.LIST_ROUTINES, {}, now=0)
    assert not state.confirm(token, {"items": []}, now=0, observed_at=clock)


@pytest.mark.parametrize("finished", [-1, 300])
def test_result_outside_its_original_operation_window_is_unconfirmed(finished):
    state = RoutineSettingsState()
    token = state.begin(context(), "PRIVATE_SESSION", A.LIST_ROUTINES, {}, now=0)
    assert not state.confirm(token, {"items": []}, now=finished, observed_at=1000)
