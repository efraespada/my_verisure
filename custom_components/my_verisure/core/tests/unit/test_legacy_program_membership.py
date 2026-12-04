"""Use synthetic Scheduler rosters to prove weekly membership changes."""

from datetime import date

import pytest

from custom_components.my_verisure.core.application.legacy_program_activation import LegacyProgram
from custom_components.my_verisure.core.application.legacy_program_membership import (
    MAX_WEEKLY_PROGRAMS, LegacyProgramCreation, LegacyProgramDeletion, legacy_program_members,
    legacy_program_roster_state, reviewed_program_members,
)
from custom_components.my_verisure.core.application.management import ManagementAction, ManagementContext, ManagementError
from custom_components.my_verisure.core.tests.unit.test_legacy_program_activation import weekly_edit, weekly_program


def available_program_services(*actions):
    return {"60": {"attributes": {"attributes": [{"name": action, "value": "synthetic"} for action in actions]}}}


def program_creation(**updates):
    values = weekly_edit(**({"start_date": "2027-02-01", "days": "1000010"} | updates))
    values.pop("program_ref")
    return {**values, "mode": updates.get("mode", "PERI")}


def roster(*rows, legal=True):
    return {"scheduleList": list(rows), "legal": legal}


def test_program_modes_follow_the_official_service_menu_for_legacy_panels():
    services = available_program_services("ARM", "PERI", "DARM", "ARMNIGHT", "PERI")
    services["60"]["attributes"]["attributes"].insert(0, None)
    ctx = ManagementContext("installation", "SDVFAST", "permissions", services)
    assert ctx.program_actions() == ("ARMNIGHT", "PERI")
    assert ctx.supports(ManagementAction.CREATE_PROGRAM, None)
    assert ctx.supports(ManagementAction.DELETE_PROGRAM, None)
    for panel, invalid in [("SDVECU", services), ("SDVFAST", {}), ("SDVFAST", {"60": {}}),
                           ("SDVFSW", {"60": {"attributes": {"attributes": {}}}}), ("SDVFSW", available_program_services("ARM"))]:
        ctx = ManagementContext("installation", panel, "permissions", invalid)
        assert ctx.program_actions() == ()
        assert not ctx.supports(ManagementAction.CREATE_PROGRAM, None)


@pytest.mark.parametrize("payload", [
    {"scheduleList": None, "legal": True}, roster(legal=False), roster(None),
    roster(weekly_program(idSch="invalid space")), roster(weekly_program(), weekly_program(action="ARM")),
    roster(*[weekly_program(idSch=f"program-{i}") for i in range(MAX_WEEKLY_PROGRAMS + 1)]),
])
def test_roster_requires_complete_unique_ids_and_consent(payload):
    assert legacy_program_members("installation", payload) is None
    with pytest.raises(ManagementError, match="list changed"):
        reviewed_program_members("installation", payload, "a" * 64)


def test_complete_roster_includes_noneditable_modes_and_has_order_independent_identity():
    one = weekly_program()
    two = weekly_program(idSch="reserved", action="ARM")
    members = legacy_program_members("installation", roster(one, two))
    assert list(members.values()) == [one, two]
    assert "reserved" not in repr(list(members))
    expected = legacy_program_roster_state("installation", members)
    assert reviewed_program_members("installation", roster(two, one), expected) == members
    with pytest.raises(ManagementError, match="list changed"):
        reviewed_program_members("other-installation", roster(two, one), expected)


@pytest.mark.parametrize("updates", [
    {"mode": "ARM"}, {"mode": 1}, {"name": " "}, {"expected": "wrong"}, {"days": "0101000"}, {"time": "25:01"}, {"active": False},
])
def test_create_limits_mode_date_and_schema(updates):
    values = {**program_creation(), **updates}
    with pytest.raises(ManagementError):
        LegacyProgramCreation.from_values(values, ("ARMDAY", "PERI"))


@pytest.mark.parametrize("active", [False, True])
def test_creation_verifies_exactly_one_new_complete_definition_and_provider_activation(active):
    original = weekly_program(action="ARM")
    created = weekly_program(idSch="created", action="PERI", active=active, description="Edited weekly program",
                             startDate="2027-02-01", endDate="2027-03-01", time="06:45:00")
    intent = LegacyProgramCreation.from_values(program_creation(), ("PERI",))
    intent.require_date(date(2027, 2, 1))
    with pytest.raises(ManagementError, match="today or later"):
        intent.require_date(date(2027, 2, 2))
    assert intent.variables() == {"actionSch": "PERI", "descSch": "Edited weekly program", "startDate": "01-02-2027",
                                  "endDate": "01-03-2027", "timeSch": "06:45", "daysSch": "1000010"}
    original_members = legacy_program_members("installation", roster(original))
    readback = legacy_program_members("installation", roster(original, created))
    result = intent.confirm(original_members, readback)
    assert result["active"] is active and result["created"] is True
    assert result["mode"] == "PERI" and result["program_ref"] not in original_members
    for rows in [(original,), (created,), (original, created, weekly_program(idSch="third")),
                 (original, {**created, "time": "06:45:01"}), (original, {**created, "action": "ARMNIGHT"})]:
        with pytest.raises(ManagementError):
            intent.confirm(original_members, legacy_program_members("installation", roster(*rows)))


def test_deletion_requires_the_reviewed_target_and_only_that_id_may_disappear():
    target = weekly_program()
    other = weekly_program(idSch="still-there", action="ARM")
    before = legacy_program_members("installation", roster(target, other))
    reference = next(iter(before))
    expected = LegacyProgram.from_row(target).review(reference)["program_state"]
    values = {"program_ref": reference, "expected": expected, "roster": legacy_program_roster_state("installation", before)}
    with pytest.raises(ManagementError):
        LegacyProgramDeletion.from_values({**values, "mode": "PERI"})
    intent = LegacyProgramDeletion.from_values(values)
    program = intent.target(before)
    for changed in [{}, {**before, reference: {**target, "active": True}}, {**before, reference: {**target, "action": "ARM"}}]:
        with pytest.raises(ManagementError):
            intent.target(changed)
    for rows in [(), (target, other), (other, weekly_program(idSch="new"))]:
        with pytest.raises(ManagementError):
            intent.confirm(before, legacy_program_members("installation", roster(*rows)), program)
    assert intent.confirm(before, legacy_program_members("installation", roster(other)), program) == {
        "deleted": True, "program_ref": reference, "program_state": expected, "name": target["description"],
    }
