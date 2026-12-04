"""Use synthetic programs to verify the exact activation policy."""

import pytest

from custom_components.my_verisure.core.application.legacy_program_activation import (
    LegacyProgram, LegacyProgramActivation, LegacyProgramDefinitionEdit, legacy_programs,
)
from custom_components.my_verisure.core.application.management import ManagementError


def weekly_program(**updates):
    return {
        "idSch": "synthetic-program", "description": "Synthetic weekly program", "action": "ARMNIGHT",
        "startDate": "2027-02-01T00:00:00Z", "endDate": None, "time": "20:30", "days": "1000010",
        "active": False, "repeat": True, "prenotification": True,
        "onFly": False, "cancel": False, "postpone": False, "postponeTime": None, **updates,
    }


def weekly_edit(**updates):
    return {
        "program_ref": "a" * 64, "expected": "b" * 64, "name": "Edited weekly program",
        "start_date": "2027-02-02", "end_date": "2027-03-01", "time": "06:45", "days": "0010010", **updates,
    }


@pytest.mark.parametrize("changes", [
    {"start_date": "2027-02-29"}, {"start_date": "2027-02-02T00:00:00Z"}, {"end_date": "2027-02-02"},
    {"time": "06:45:00"}, {"days": "0000000"}, {"name": "\nname"}, {"name": "  "}, {"name": "x" * 129},
    {"active": False}, {"action": "PERI"}, {"program_ref": "not a reference"}, {"expected": "bad digest"},
])
def test_program_edit_rejects_invalid_timing_and_fields_outside_the_definition(changes):
    with pytest.raises(ManagementError):
        LegacyProgramDefinitionEdit.from_values(weekly_edit(**changes))


def test_program_edit_preserves_action_activation_and_identity_and_confirms_all_reviewed_fields():
    original = LegacyProgram.from_row(weekly_program(active=True, time="20:30:00"))
    values = weekly_edit()
    edit = LegacyProgramDefinitionEdit.from_values(values)
    desired = edit.desired(original)
    assert desired.variables(desired.active) == {
        "idSch": "synthetic-program", "active": True, "actionSch": "ARMNIGHT", "descSch": "Edited weekly program",
        "startDate": "02-02-2027", "endDate": "01-03-2027", "timeSch": "06:45", "daysSch": "0010010",
    }
    readback = {
        "description": values["name"], "startDate": values["start_date"], "endDate": values["end_date"],
        "time": values["time"] + ":00", "days": values["days"], "active": True,
    }
    observed = LegacyProgram.from_row(weekly_program(**readback))
    result = edit.confirm(original, observed)
    assert result == {**observed.review(edit.reference), **{key: values[key] for key in ("name", "start_date", "end_date", "time", "days")}, "changed": True}
    for changed in [None, original, *(LegacyProgram.from_row(weekly_program(**{**readback, **overrides})) for overrides in (
        {"idSch": "other"}, {"action": "PERI"}, {"active": False}, {"time": "06:45:01"},
        {"description": "different"}, {"endDate": None}, {"days": "1010010"},
    ))]:
        with pytest.raises(ManagementError, match="could not be confirmed"):
            edit.confirm(original, changed)


@pytest.mark.parametrize("clock", ["20:30", "20:30:00"])
def test_program_edit_reports_a_same_minute_no_op_without_losing_the_existing_digest(clock):
    current = LegacyProgram.from_row(weekly_program(time=clock))
    expected = current.review("a" * 64)["program_state"]
    values = weekly_edit(expected=expected, name=current.name, start_date="2027-02-01", end_date=None, time="20:30", days=current.days)
    edit = LegacyProgramDefinitionEdit.from_values(values)
    assert edit.desired(current) is current
    result = edit.confirm(current, current)
    assert result["changed"] is False
    assert result["time"] == "20:30" and result["program_state"] == expected


@pytest.mark.parametrize("patch", [
    {"action": "ARM"}, {"action": "DARM"}, {"action": "24"}, {"active": 0},
    {"idSch": None}, {"idSch": "slot with spaces"}, {"description": ""}, {"description": "\nname"},
    {"repeat": False}, {"prenotification": False}, {"onFly": True}, {"cancel": None}, {"postpone": True},
    {"postponeTime": 0}, {"time": "25:00"}, {"days": "0000000"}, {"days": ["1"]},
    {"startDate": "2027-02-29"}, {"endDate": "2027-01-31"},
])
def test_program_rejects_reserved_and_non_preservable_definitions(patch):
    with pytest.raises(ManagementError, match="cannot be edited safely"):
        LegacyProgram.from_row(weekly_program(**patch))


@pytest.mark.parametrize("field", ["endDate", "postponeTime", "repeat", "prenotification", "cancel"])
def test_missing_values_never_default_to_a_writable_definition(field):
    row = weekly_program()
    del row[field]
    with pytest.raises(ManagementError, match="cannot be edited safely"):
        LegacyProgram.from_row(row)


@pytest.mark.parametrize("rows,legal", [(None, True), ([None], True), ([{}] * 257, True), ([weekly_program()], False),
                                        ([weekly_program(), weekly_program(action="ARM")], True)])
def test_invalid_or_duplicate_roster_targets_are_not_offered(rows, legal):
    assert legacy_programs("installation", {"legal": legal, "scheduleList": rows}) == {}


def test_review_does_not_depend_on_position_and_receipt_requires_same_definition():
    row = weekly_program(action="PERI", endDate="2027-03-01")
    invalid = weekly_program(action="ARM", idSch="other")
    original = {"legal": True, "scheduleList": [invalid, row]}
    programs = legacy_programs("installation", original)
    reference, (position, program) = next(iter(programs.items()))
    assert position == 1
    assert reference not in legacy_programs("another installation", original)
    assert set(programs) == set(legacy_programs("installation", {**original, "scheduleList": [row, invalid]}))
    expected = program.review(reference)["program_state"]
    intent = LegacyProgramActivation.from_values({"program_ref": reference, "expected": expected, "active": True})
    assert intent.target(programs) == program
    assert program.variables(True)["endDate"] == "01-03-2027"
    assert "endDate" not in LegacyProgram.from_row(weekly_program()).variables(False)
    confirmed = LegacyProgram.from_row({**row, "active": True, "startDate": "2027-02-01"})
    assert intent.confirm(program, confirmed) == {**confirmed.review(reference), "active": True, "changed": True}
    for changed in [None, program, LegacyProgram.from_row({**row, "active": True, "time": "21:45"})]:
        with pytest.raises(ManagementError, match="could not be confirmed"):
            intent.confirm(program, changed)
    for changed in [{}, {reference: (position, confirmed)}]:
        with pytest.raises(ManagementError, match="changed"):
            intent.target(changed)


@pytest.mark.parametrize("values", [{}, {"active": True}, {"program_ref": "a" * 64, "expected": "b" * 64, "active": 1},
    {"program_ref": "bad", "expected": "b" * 64, "active": True}, {"program_ref": "a" * 64, "expected": "bad", "active": False}])
def test_edits_require_only_an_opaque_current_review_and_an_explicit_boolean(values):
    with pytest.raises(ManagementError):
        LegacyProgramActivation.from_values(values)
