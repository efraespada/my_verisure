"""Synthetic consent and identity policies for configured Smart Routines."""

import pytest

from custom_components.my_verisure.core.application.management import ManagementError
from custom_components.my_verisure.core.application.smart_routine_activation import (
    SmartRoutineActivation, smart_routine_groups, smart_routines_consent,
)


def smart_row(*, kind="SCHEDULER", active=False, group=7, routine_type="DAY", **changes):
    schedule = {
        "idSch": "synthetic-program" if kind == "SCHEDULER" else "synthetic-reminder",
        "description": "Synthetic program" if kind == "SCHEDULER" else "Synthetic reminder",
        "action": "ARMNIGHT" if kind == "SCHEDULER" else "PARCIAL", "time": "20:30:00", "days": "1000010",
        "startDate": "2028-02-29", "endDate": None, "active": active, "repeat": True, "prenotification": kind == "SCHEDULER",
        "partialArmId": None,
        **({"zones": None, "userId": None, "alarmType": None} if kind == "SCHEDULER" else {}), **changes,
    }
    return {"smartRoutineId": group, "smartRoutineType": routine_type, "schedulerType": kind, "active": active,
            "schedulerInfo" if kind == "SCHEDULER" else "reminderInfo": schedule}


def smart_payload(rows, legal=True):
    return {"res": "OK", "scheduledTasks": rows, "additionalInfo": {"legal": legal}}


@pytest.mark.parametrize("value,expected", [({}, None), ({"additionalInfo": False}, None),
    ({"additionalInfo": {"legal": "true"}}, None), (smart_payload([], False), False), (smart_payload([], True), True)])
def test_smart_consent_requires_an_explicit_provider_boolean(value, expected):
    assert smart_routines_consent(value) is expected


@pytest.mark.parametrize("rows", [None, [], [None], [smart_row()] * 257, [smart_row(group=True)],
    [smart_row(group=2**31)], [smart_row(group=0)], [smart_row(group=None)], [smart_row(routine_type=[])],
    [smart_row(routine_type="USER")], [smart_row(active=0)], [smart_row(kind="REMINDER")],
    [smart_row(), smart_row(idSch="changed", active=True)], [smart_row(), smart_row(idSch="changed", routine_type="NIGHT")],
    [smart_row(), smart_row()], [{**smart_row(), "reminderInfo": {}}, smart_row()],
    [{**smart_row(kind="REMINDER"), "schedulerInfo": {}}, smart_row()], [smart_row(), smart_row(kind="SMARTLOCK")],
    [{**smart_row(), "schedulerInfo": None}]])
def test_only_configured_consistent_and_uniquely_identified_groups_receive_a_review(rows):
    assert smart_routine_groups("synthetic", smart_payload(rows)) == {}


@pytest.mark.parametrize("change", [{"idSch": None}, {"idSch": "bad space"}, {"action": "UNKNOWN"},
    {"time": 1234}, {"time": "24:80"}, {"days": None}, {"days": "0000000"}, {"days": "0000030"},
    {"repeat": 1}, {"prenotification": None}, {"partialArmId": "other-profile"}, {"startDate": "invalid"},
    {"endDate": "2028-02-28"}, {"zones": ["door"]}, {"userId": []}, {"userId": "bad user"},
    {"alarmType": 1}, {"alarmType": "bad mode"}, {"description": ""}])
def test_review_declines_unavailable_member_definitions(change):
    assert smart_routine_groups("synthetic", smart_payload([smart_row(**change)])) == {}


@pytest.mark.parametrize("key", ["zones", "partialArmId", "endDate", "alarmType"])
def test_missing_member_fields_cannot_authorize_activation(key):
    row = smart_row()
    del row["schedulerInfo"][key]
    assert smart_routine_groups("synthetic", smart_payload([row])) == {}


@pytest.mark.parametrize("user,mode", [(None, None), (2, "PARTIAL"), ("synthetic-user", "PARTIAL")])
def test_group_review_preserves_definition_and_checks_activation_of_every_member(user, mode):
    rows = [smart_row(userId=user, alarmType=mode, zones=[], endDate="2028-03-08"), smart_row(kind="REMINDER")]
    assert not smart_routine_groups("synthetic", smart_payload(rows, legal=False))
    [(reference, group)] = smart_routine_groups("synthetic", smart_payload(rows)).items()
    assert group.positions == (0, 1) and not group.active
    assert group.review(reference) == smart_routine_groups("synthetic", smart_payload(list(reversed(rows))))[reference].review(reference)
    assert reference not in smart_routine_groups("other", smart_payload(rows))
    expected = group.review(reference)["routine_state"]
    intent = SmartRoutineActivation.from_values({"routine_ref": reference, "expected": expected})
    assert intent.target({reference: group}) is group
    turned_on = [{**row, "active": True} for row in rows]
    confirmed = smart_routine_groups("synthetic", smart_payload(turned_on))[reference]
    assert confirmed.review(reference)["routine_state"] != expected
    assert intent.confirm(group, confirmed) == {**confirmed.review(reference), "changed": True}
    assert intent.confirm(confirmed, confirmed) == {**confirmed.review(reference), "changed": False}
    wrong_schedule = {**turned_on[0], "schedulerInfo": {**turned_on[0]["schedulerInfo"], "time": "20:31"}}
    changed = smart_routine_groups("synthetic", smart_payload([wrong_schedule, turned_on[1]]))[reference]
    for candidate in (None, group, changed):
        with pytest.raises(ManagementError):
            intent.confirm(group, candidate)
    for roster in ({}, {reference: confirmed}):
        with pytest.raises(ManagementError):
            intent.target(roster)
    for values in ({}, {"routine_ref": reference, "expected": "missing"}):
        with pytest.raises(ManagementError):
            SmartRoutineActivation.from_values(values)
