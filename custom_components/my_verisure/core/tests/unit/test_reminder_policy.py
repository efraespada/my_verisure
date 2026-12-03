"""Conéctame mutation definitions, ordinary state and displayed conflicts.

Generated with ha-integration@aurora-smart-home v1.1.0
https://github.com/tonylofgren/aurora-smart-home
"""

from copy import deepcopy
from datetime import date

import pytest

from custom_components.my_verisure.core.api import management_queries as q
from custom_components.my_verisure.core.application.management import ManagementContext, ManagementError
from custom_components.my_verisure.core.application.reminders import (
    ReminderCreation, ReminderDeletion, ReminderSchedule, reminder_deletion_state, reminder_edit_variables, reminder_members, reminder_name,
    reminder_reference, reminder_roster_state, reminder_state,
)


def ordinary(**changes):
    return {"idSch": "synthetic-id", "description": "Synthetic reminder", "action": "PARCIAL",
            "active": False, "repeat": True, "prenotification": False, "startDate": "2028-02-29",
            "endDate": None, "days": "1000010", "time": "20:30", "onFly": False,
            "cancel": False, "postpone": False, "postponeTime": None, **changes}


def test_official_query_includes_every_mutation_eligibility_field():
    assert all(field in q.REMINDER_DETAILS.fields for field in ordinary())


@pytest.mark.parametrize("installation", [None, 1, "", " ", "x" * 129, "private\n"])
def test_invalid_installation_cannot_create_a_reference(installation):
    assert reminder_reference(installation, "id") is None
    with pytest.raises(ManagementError):
        reminder_state(installation, ordinary())


@pytest.mark.parametrize("identifier", [None, False, [], "", "bad id", "é", "x" * 129, "id\n"])
def test_invalid_provider_identity_is_never_an_editable_reference(identifier):
    assert reminder_reference("synthetic", identifier) is None
    with pytest.raises(ManagementError):
        reminder_edit_variables(ordinary(idSch=identifier), "Synthetic")


@pytest.mark.parametrize("name", [None, False, "", " ", "\n", "private\0", "x" * 129])
def test_names_fail_with_fixed_errors_without_echoing_input(name):
    with pytest.raises(ManagementError) as error:
        reminder_name(name)
    assert "private" not in str(error.value)
    with pytest.raises(ManagementError):
        reminder_edit_variables(ordinary(), name)


@pytest.mark.parametrize("row", [None, [], {}, {"idSch": "id"}])
def test_incomplete_or_unshaped_definition_is_never_a_mutation(row):
    with pytest.raises(ManagementError):
        reminder_edit_variables(row, "Synthetic")
    with pytest.raises(ManagementError):
        reminder_state("synthetic", row)


@pytest.mark.parametrize("missing", list(ordinary()))
def test_each_required_definition_field_must_be_observed(missing):
    row = ordinary(); row.pop(missing)
    # A name edit gets its explicit new name; the baseline additionally needs
    # the current description. Every remaining provider field is mandatory.
    if missing != "description":
        with pytest.raises(ManagementError):
            reminder_edit_variables(row, "Synthetic")
    with pytest.raises(ManagementError):
        reminder_state("synthetic", row)


@pytest.mark.parametrize("changes", [
    {"action": "ARM"}, {"active": 0}, {"repeat": 1}, {"prenotification": None},
    {"onFly": True}, {"cancel": True}, {"postpone": True}, {"postponeTime": 0},
    {"days": None}, {"days": "0000000"}, {"days": "100001"}, {"days": "1000020"},
    {"time": None}, {"time": "24:00"}, {"time": "01:60"}, {"time": "20:30\n"},
    {"time": "1١:30"}, {"startDate": 1}, {"startDate": "2027-02-29"},
    {"startDate": "2028-02-29T01:00:00Z"}, {"endDate": "2028-02-28"},
])
def test_unrepresentable_definition_or_override_is_denied(changes):
    with pytest.raises(ManagementError):
        reminder_edit_variables(ordinary(**changes), "Synthetic")


@pytest.mark.parametrize("start", ["0001-01-01", "2028-02-29T00:00:00Z", "2028-02-29T00:00:00.000Z"])
@pytest.mark.parametrize("end", [None, "9999-12-31"])
def test_supported_dates_and_flags_round_trip_without_timezone_conversion(start, end):
    row = ordinary(startDate=start, endDate=end, time="00:00:00", description="á" * 128)
    original = deepcopy(row)
    result = reminder_edit_variables(row, row["description"])
    assert result == {"idSch": "synthetic-id", "active": False, "actionSch": "PARCIAL",
        "startDate": "01-01-0001" if start.startswith("0001") else "29-02-2028",
        "timeSch": "00:00:00", "descSch": "á" * 128, "daysSch": "1000010",
        **({"endDate": "31-12-9999"} if end else {})}
    assert row == original and len(reminder_state("synthetic", row)) == 64


@pytest.mark.parametrize("changes", [{"idSch": "other"}, {"description": "Other"},
    {"active": True}, {"action": "TOTAL"}, {"startDate": "2028-02-28"},
    {"endDate": "2028-03-01"}, {"days": "1000001"}, {"time": "20:31"}])
def test_expected_digest_binds_each_supported_field_and_installation(changes):
    baseline = reminder_state("synthetic", ordinary())
    assert reminder_state("other", ordinary()) != baseline
    assert reminder_state("synthetic", ordinary(**changes)) != baseline
    assert reminder_state("synthetic", ordinary(startDate="2028-02-29T00:00:00Z")) == baseline
    assert reminder_state("synthetic", dict(reversed(list(ordinary().items())))) == baseline


_SCHEDULE = {"start_date": "2028-02-29", "end_date": "2028-03-05", "time": "18:45", "days": "1010000"}


@pytest.mark.parametrize("missing", _SCHEDULE)
def test_schedule_requires_all_fields_including_intentionally_indefinite_end(missing):
    with pytest.raises(ManagementError, match="Choose valid Conéctame"):
        ReminderSchedule.from_values({key: value for key, value in _SCHEDULE.items() if key != missing})


@pytest.mark.parametrize("change", [
    {"start_date": 1}, {"start_date": "2029-02-29"}, {"start_date": "2028-02-29T00:00:00Z"},
    {"end_date": "2028-02-29"}, {"end_date": "2028-02-28"}, {"end_date": ""},
    {"time": 1845}, {"time": "24:00"}, {"time": "18:45:00"}, {"time": "18:45\n"},
    {"days": None}, {"days": "1010200"}, {"days": "0000000"},
])
def test_schedule_rejects_malformed_or_empty_calendar_and_clock(change):
    with pytest.raises(ManagementError, match="Choose valid Conéctame"):
        ReminderSchedule.from_values({**_SCHEDULE, **change})


@pytest.mark.parametrize("end", [None, "2028-03-05"])
def test_schedule_serializes_dates_and_confirms_only_complete_supported_definition(end):
    values = {**_SCHEDULE, "end_date": end}
    schedule = ReminderSchedule.from_values(values)
    definition = reminder_edit_variables(ordinary(endDate="2028-03-01"), "Synthetic reminder")
    previous = deepcopy(definition)
    desired = schedule.update(definition)
    expected = {**previous, "startDate": "29-02-2028", "daysSch": "1010000", "timeSch": "18:45"}
    if end is None:
        del expected["endDate"]
    else:
        expected["endDate"] = "05-03-2028"
    assert definition == previous and desired == expected and schedule.values() == values
    assert schedule.matches(desired, desired)
    assert schedule.matches({**desired, "timeSch": "18:45:00"}, desired)
    assert not schedule.matches({**desired, "timeSch": "18:45:01"}, desired)
    assert not schedule.matches({**desired, "active": True}, desired)


@pytest.mark.parametrize("panel,services,conditions", [
    ("SDVFAST", {"62": {}}, ("TOTAL", "PARCIAL")),
    ("SDVFSW", {"62": {}, "33": {}}, ("TOTAL", "PARCIAL", "PERIMETRAL")),
    ("SDVFAST", {"33": {}}, ()), ("SDVECU", {"62": {}, "33": {}}, ()),
])
def test_creation_conditions_require_legacy_reminders_and_a_positive_perimeter_service(panel, services, conditions):
    assert ManagementContext("synthetic", panel, "permissions", services).reminder_conditions() == conditions


_CREATE = {**_SCHEDULE, "days": "0100000", "expected": "a" * 64, "condition": "PARCIAL", "name": "New synthetic reminder"}


@pytest.mark.parametrize("change", [
    {"unexpected": True}, {"expected": None}, {"expected": "bad digest"},
    {"condition": []}, {"condition": "PERIMETRAL"}, {"name": ""}, {"days": "1000000"},
])
def test_creation_validates_all_intent_fields_and_the_start_weekday(change):
    with pytest.raises(ManagementError):
        ReminderCreation.from_values({**_CREATE, **change}, ("TOTAL", "PARCIAL"))


@pytest.mark.parametrize("snapshot", [
    {"legal": False, "scheduleList": []}, {"legal": True}, {"legal": True, "scheduleList": [None]},
    {"legal": True, "scheduleList": [{"idSch": None}]}, {"legal": True, "scheduleList": [ordinary(), ordinary()]},
    {"legal": True, "scheduleList": [ordinary(idSch=str(index)) for index in range(257)]},
])
def test_creation_roster_rejects_incomplete_ambiguous_or_unconsented_membership(snapshot):
    assert reminder_members("synthetic", snapshot) is None


def test_creation_roster_scope_excludes_order_and_unrelated_row_details():
    first, second = ordinary(), ordinary(idSch="second", postpone=True)
    before = reminder_members("synthetic", {"legal": True, "scheduleList": [first, second]})
    after = reminder_members("synthetic", {"legal": True, "scheduleList": [second, {**first, "active": True}]})
    assert before is not None and after is not None
    assert len(before) == 2 and list(before) == list(reversed(after))
    assert reminder_roster_state("synthetic", before) == reminder_roster_state("synthetic", after)
    assert reminder_roster_state("synthetic", before) != reminder_roster_state("other", before)


@pytest.mark.parametrize("active", [True, False])
def test_creation_keeps_provider_activation_authoritative_and_compares_every_reviewed_field(active):
    intent = ReminderCreation.from_values(_CREATE, ("TOTAL", "PARCIAL"))
    intent.require_date(date(2028, 2, 29))
    with pytest.raises(ManagementError, match="today or later"):
        intent.require_date(date(2028, 3, 1))
    old = ordinary()
    new = ordinary(idSch="new", description=_CREATE["name"], time="18:45:00", days="0100000", endDate="2028-03-05", active=active)
    previous = {"old": old}
    current = {"old": old, "new": new}
    assert intent.variables() == {"actionSch": "PARCIAL", "descSch": _CREATE["name"], "startDate": "29-02-2028",
                                  "endDate": "05-03-2028", "daysSch": "0100000", "timeSch": "18:45"}
    assert intent.confirm("synthetic", previous, current) == {
        **{key: value for key, value in _CREATE.items() if key != "expected"}, "active": active, "created": True,
        "reminder_ref": "new", "reminder_state": reminder_state("synthetic", new),
    }
    for changed in [{"days": "0000001"}, {"action": "TOTAL"}, {"time": "18:45:09"}, {"endDate": None}, {"repeat": False}]:
        with pytest.raises(ManagementError):
            intent.confirm("synthetic", previous, {**current, "new": {**new, **changed}})
    for uncertain in ({"new": new}, {"old": old}, {**current, "extra": new}):
        with pytest.raises(ManagementError, match="one new"):
            intent.confirm("synthetic", previous, uncertain)


@pytest.mark.parametrize("change", [
    {"idSch": "another"}, {"description": "Other"}, {"action": "TOTAL"}, {"time": "20:30:01"},
    {"days": "0000000"}, {"startDate": "2028-02-28"}, {"endDate": "2028-03-01"},
    {"active": True}, {"repeat": False}, {"prenotification": True}, {"onFly": True},
    {"cancel": True}, {"postpone": True}, {"postponeTime": "20:35:00"}, {"postponeTime": 5},
])
def test_reminder_deletion_digest_binds_complete_preview_and_existing_provider_overrides(change):
    expected = reminder_deletion_state("synthetic", ordinary())
    assert reminder_deletion_state("synthetic", ordinary(**change)) != expected
    assert reminder_deletion_state("other", ordinary()) != expected
    assert reminder_deletion_state("synthetic", ordinary(startDate="2028-02-29T00:00:00.000Z")) == expected


@pytest.mark.parametrize("change", [{"idSch": None}, {"description": ""}, {"action": "UNKNOWN"},
    {"days": []}, {"days": "0000123"}, {"time": None}, {"time": "99:99"}, {"active": 1},
    {"postponeTime": -1}, {"postponeTime": True}, {"postponeTime": 10**12 + 1}, {"postponeTime": "PRIVATE_TEXT"},
    {"startDate": "invalid"}, {"endDate": "2028-02-28"}])
def test_reminder_deletion_cannot_review_unknown_definition_fields(change):
    with pytest.raises(ManagementError):
        reminder_deletion_state("synthetic", ordinary(**change))


@pytest.mark.parametrize("field", ["postponeTime", "endDate", "active", "cancel", "onFly", "prenotification"])
def test_reminder_deletion_rejects_missing_preview_fields(field):
    row = ordinary()
    del row[field]
    with pytest.raises(ManagementError):
        reminder_deletion_state("synthetic", row)


def test_reminder_deletion_requires_the_same_target_and_preserves_every_other_identity():
    row = ordinary(postpone=True, postponeTime=5)
    reference = reminder_reference("synthetic", row["idSch"])
    expected = reminder_deletion_state("synthetic", row)
    intent = ReminderDeletion.from_values({"reminder_ref": reference, "expected": expected})
    before = {reference: row, "other": ordinary(idSch="other")}
    assert intent.target("synthetic", before) == row
    assert intent.confirm(before, {"other": before["other"], "new": ordinary(idSch="new")}, row) == {
        "deleted": True, "reminder_ref": reference, "deletion_state": expected, "name": row["description"],
    }
    for changed in ({}, {reference: {**row, "postponeTime": 6}}):
        with pytest.raises(ManagementError, match="changed"):
            intent.target("synthetic", changed)
    for readback in ({}, before):
        with pytest.raises(ManagementError, match="could not be confirmed"):
            intent.confirm(before, readback, row)
    for invalid in ({}, {"reminder_ref": "invalid", "expected": expected}, {"reminder_ref": reference, "expected": None}):
        with pytest.raises(ManagementError):
            ReminderDeletion.from_values(invalid)
