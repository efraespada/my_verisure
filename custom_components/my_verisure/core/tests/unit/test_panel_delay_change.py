"""Verify exact legacy delay intents and conflict checks with synthetic settings.

Generated with ha-integration@aurora-smart-home v1.1.0
https://github.com/tonylofgren/aurora-smart-home
"""

from copy import deepcopy

import pytest

from custom_components.my_verisure.core.application.management import ManagementContext, ManagementError
from custom_components.my_verisure.core.application.panel_delay_change import LegacyDelayChange, PartitionDelayEdit

CURRENT = {"entry_time_total": 30, "exit_time_total": 60, "entry_time_partial": 45, "exit_time_partial": 90}


@pytest.fixture
def context():
    return ManagementContext("synthetic", "SDVFAST", "permissions", {"511": {}})


def test_whole_setting_intent_preserves_exact_values_and_copies_inputs(context):
    desired = {**CURRENT, "entry_time_total": 60, "expected": dict(CURRENT)}
    before = deepcopy(desired)
    change = LegacyDelayChange.parse(context, desired)
    desired["expected"]["exit_time_total"] = 120
    desired["entry_time_total"] = 45
    assert change.resolve(CURRENT) == {**CURRENT, "entry_time_total": 60}
    # A default object address can itself contain the digits of a setting.
    # Compare the representation contract instead of accidental hex digits.
    assert repr(change) == object.__repr__(change)
    assert before["expected"] == CURRENT


def test_existing_explicit_whole_setting_calls_need_no_expected_baseline(context):
    assert LegacyDelayChange.parse(context, CURRENT).resolve({**CURRENT, "entry_time_total": 45}) == CURRENT


@pytest.mark.parametrize("value", [None, [], {}, {**CURRENT, "extra": 1}, {**CURRENT, "exit_time_total": True}, {**CURRENT, "exit_time_total": 1.0}, {**CURRENT, "exit_time_total": -1}, {**CURRENT, "exit_time_total": 10000}])
def test_malformed_expected_baseline_never_becomes_an_authorized_intent(context, value):
    with pytest.raises(ManagementError):
        LegacyDelayChange.parse(context, {**CURRENT, "expected": value})


@pytest.mark.parametrize("value", [None, [], {}, {**CURRENT, "extra": 1}, {**CURRENT, "exit_time_total": None}, {**CURRENT, "exit_time_total": False}, {**CURRENT, "exit_time_total": -1}, {**CURRENT, "exit_time_total": 10000}])
def test_unknown_or_malformed_current_settings_cannot_be_overwritten(context, value):
    with pytest.raises(ManagementError, match="current panel times"):
        LegacyDelayChange.parse(context, CURRENT).resolve(value)


@pytest.mark.parametrize("values", [{**CURRENT, "extra": 1}, {**CURRENT, "entry_time_total": 31}, {**CURRENT, "exit_time_total": True}, {}])
def test_unoffered_or_unknown_fields_are_rejected(context, values):
    with pytest.raises(ManagementError):
        LegacyDelayChange.parse(context, values)


def test_conflicting_expected_values_fail_before_mutation_build(context):
    change = LegacyDelayChange.parse(context, {**CURRENT, "expected": CURRENT})
    with pytest.raises(ManagementError, match="changed"):
        change.resolve({**CURRENT, "exit_time_partial": 120})


def test_positive_legacy_write_entitlement_is_required():
    for panel, services in [("SDVFAST", {}), ("SDVECU", {"511": {}})]:
        with pytest.raises(ManagementError, match="unavailable"):
            LegacyDelayChange.parse(ManagementContext("synthetic", panel, "permissions", services), CURRENT)


def test_partition_edit_preserves_the_unedited_time_and_binds_expected_values():
    context = ManagementContext("synthetic", "SDVECU", "permissions", {"511": {}})
    source = {"entryTime": 30, "exitTime": 60}
    values = {"partition_id": "P1", "mode_id": "M1", "entry_time": 90,
              "expected": {"entry_time": 30, "exit_time": 60}}
    edit = PartitionDelayEdit.parse(context, values)
    values["expected"]["exit_time"] = 120
    assert edit.resolve(source) == {"entry_time": 90, "exit_time": 60}
    assert source == {"entryTime": 30, "exitTime": 60}
    assert edit.change.partition_id == "P1"
    with pytest.raises(ManagementError, match="changed"):
        edit.resolve({"entryTime": 30, "exitTime": 120})


@pytest.mark.parametrize("expected", [None, [], {}, {"entry_time": 30, "exit_time": True}, {"entry_time": 30, "exit_time": None}])
def test_partition_expected_baseline_must_be_complete_and_known(expected):
    context = ManagementContext("synthetic", "SDVECU", "permissions", {"511": {}})
    with pytest.raises(ManagementError):
        PartitionDelayEdit.parse(context, {"partition_id": "P1", "mode_id": "M1", "entry_time": 60, "expected": expected})


def test_partition_explicit_call_without_expected_preserves_unknown_unchanged_values():
    context = ManagementContext("synthetic", "SDVECU", "permissions", {"511": {}})
    edit = PartitionDelayEdit.parse(context, {"partition_id": "P1", "mode_id": "M1", "exit_time": 120})
    assert edit.resolve({"entryTime": None, "exitTime": 60}) == {"entry_time": None, "exit_time": 120}
    with pytest.raises(ManagementError):
        PartitionDelayEdit.parse(context, {"partition_id": "P1", "mode_id": "M1", "exit_time": 120, "extra": True})
    with pytest.raises(ManagementError):
        PartitionDelayEdit.parse(ManagementContext("synthetic", "SDVFAST", "permissions", {"511": {}}), {"partition_id": "P1", "mode_id": "M1", "exit_time": 120})


@pytest.mark.parametrize("current", [None, {}, {"entryTime": 30}, {"entryTime": False, "exitTime": 60}, {"entryTime": 30, "exitTime": -1}, {"entryTime": 30, "exitTime": 10000}])
def test_partition_edit_rejects_malformed_current_mode(current):
    context = ManagementContext("synthetic", "SDVECU", "permissions", {"511": {}})
    edit = PartitionDelayEdit.parse(context, {"partition_id": "P1", "mode_id": "M1", "entry_time": 60})
    with pytest.raises(ManagementError):
        edit.resolve(current)
