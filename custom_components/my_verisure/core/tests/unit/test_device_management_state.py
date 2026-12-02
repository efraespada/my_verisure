"""Synthetic shared device observation policy contracts.

Generated with ha-integration@aurora-smart-home v1.1.0
https://github.com/tonylofgren/aurora-smart-home
"""

from copy import deepcopy

import pytest

from ...application.device_inventory import physical_inventory, physical_reference
from ...application.device_management_state import DeviceManagementState, merge_confirmed_alias
from ...application.management import ManagementAction as A, ManagementError

REF = "physical_" + "a" * 64


@pytest.mark.parametrize("action,desired,result,field,value", [
    (A.RENAME_DEVICE, {"alias": "Example"}, {"alias": "Example"}, "alias", "Example"),
    (A.SET_DEVICE_CHIME, {"enabled": False}, {"enabled": False}, "chime", False),
    (A.GET_SENSOR_MODES, {}, {"partial_day": True, "partial_night": None, "total": None}, "partial_day", True),
    (A.SET_SENSOR_MODES, {"partial_night": False}, {"partial_day": True, "partial_night": False, "total": True}, "partial_night", False),
])
def test_pending_and_confirmed_fields_are_shared_and_private(action, desired, result, field, value):
    state = DeviceManagementState()
    token = state.begin(REF, action, desired, "PRIVATE_SESSION")
    assert state.view(REF, "PRIVATE_SESSION", now=0)[field]["state"] == "pending"
    assert "PRIVATE_SESSION" not in repr(token)
    assert state.confirm(token, result, now=10, observed_at=1000)
    view = state.view(REF, "PRIVATE_SESSION", now=11)
    assert view[field]["value"] == value
    assert view[field]["observed_at"] == 1000
    assert "PRIVATE_SESSION" not in repr(view)
    view[field]["value"] = "tampered"
    assert state.view(REF, "PRIVATE_SESSION", now=12)[field]["value"] == value


def test_null_program_values_remain_unknown():
    state = DeviceManagementState()
    token = state.begin(REF, A.GET_SENSOR_MODES, {}, "s")
    assert state.confirm(token, {"partial_day": None, "partial_night": False, "total": None}, now=0, observed_at=1)
    assert state.view(REF, "s", now=1)["partial_day"]["state"] == "unknown"


@pytest.mark.parametrize("action,desired,result", [
    (A.RENAME_DEVICE, {"alias": "Example"}, {"alias": "Other"}),
    (A.RENAME_DEVICE, {"alias": "Example"}, {"alias": 1}),
    (A.RENAME_DEVICE, {"alias": "Example"}, {"alias": "Example", "secret": "PRIVATE"}),
    (A.SET_DEVICE_CHIME, {"enabled": True}, {"enabled": 1}),
    (A.SET_DEVICE_CHIME, {"enabled": True}, {"enabled": False}),
    (A.GET_SENSOR_MODES, {}, {}),
    (A.GET_SENSOR_MODES, {}, {"partial_day": 1, "partial_night": False, "total": True}),
    (A.GET_SENSOR_MODES, {}, {"partial_day": True, "partial_night": False, "total": False}),
    (A.SET_SENSOR_MODES, {"partial_day": True}, {"partial_day": False, "partial_night": False, "total": True}),
    (A.SET_SENSOR_MODES, {"partial_day": True}, {"partial_day": True, "partial_night": None, "total": True}),
    (A.SET_SENSOR_MODES, {"partial_day": True}, {"partial_day": True, "partial_night": False, "total": None}),
])
def test_unconfirmed_or_mismatched_results_never_become_state(action, desired, result):
    state = DeviceManagementState()
    token = state.begin(REF, action, desired, "s")
    assert not state.confirm(token, result, now=0, observed_at=1)
    assert all(v["value"] is None and v["state"] == "unconfirmed" for v in state.view(REF, "s", now=1).values())
    assert "PRIVATE" not in repr(state.view(REF, "s", now=1))


@pytest.mark.parametrize("action,desired", [
    (A.RENAME_KEY, {}), ("rename_device", {"alias": "Example"}),
    (A.RENAME_DEVICE, {}), (A.RENAME_DEVICE, {"alias": "_invalid"}),
    (A.RENAME_DEVICE, {"alias": False}), (A.SET_DEVICE_CHIME, {"enabled": 1}),
    (A.GET_SENSOR_MODES, {"code": "PRIVATE"}), (A.SET_SENSOR_MODES, {}),
    (A.SET_SENSOR_MODES, {"partial_day": 1}), (A.SET_SENSOR_MODES, {"total": True}),
])
def test_only_valid_device_intents_are_accepted(action, desired):
    with pytest.raises(ManagementError):
        DeviceManagementState().begin(REF, action, desired, "s")


@pytest.mark.parametrize("reference,session", [("PRIVATE_ID", "s"), (None, "s"), (REF, ""), (REF, None), (REF, "s" * 1025)])
def test_missing_scope_or_nonopaque_target_is_denied(reference, session):
    with pytest.raises(ManagementError):
        DeviceManagementState().begin(reference, A.RENAME_DEVICE, {"alias": "Example"}, session)


def test_superseded_failed_and_foreign_session_intents_cannot_publish():
    state = DeviceManagementState()
    old = state.begin(REF, A.RENAME_DEVICE, {"alias": "Old"}, "s")
    new = state.begin(REF, A.RENAME_DEVICE, {"alias": "New"}, "s")
    assert not state.confirm(old, {"alias": "Old"}, now=0, observed_at=1)
    assert not state.fail(old)
    assert state.fail(new)
    assert not state.confirm(new, {"alias": "New"}, now=0, observed_at=1)
    current = state.begin(REF, A.RENAME_DEVICE, {"alias": "New"}, "s")
    assert state.view(REF, "other", now=0) == {}
    assert not state.confirm(current, {"alias": "New"}, now=0, observed_at=1)
    state.clear()
    assert state.next_expiry() is None


def test_expiry_never_restores_a_previous_value_or_expires_alias_metadata():
    state = DeviceManagementState()
    alias = state.begin(REF, A.RENAME_DEVICE, {"alias": "New"}, "s")
    state.confirm(alias, {"alias": "New"}, now=0, observed_at=1)
    chime = state.begin(REF, A.SET_DEVICE_CHIME, {"enabled": True}, "s")
    state.confirm(chime, {"enabled": True}, now=10, observed_at=2)
    assert state.next_expiry() == 310
    assert state.view(REF, "s", now=309)["chime"]["value"] is True
    expired = state.view(REF, "s", now=310)
    assert expired["chime"]["value"] is None and expired["chime"]["state"] == "stale"
    assert expired["alias"]["value"] == "New"
    assert state.next_expiry() is None
    assert state.view(REF, None, now=311) == {}


def test_resource_cache_is_bounded_and_evicted_intents_cannot_complete():
    state = DeviceManagementState()
    first = state.begin("physical_" + f"{0:064x}", A.RENAME_DEVICE, {"alias": "Old"}, "s")
    for i in range(1, 513):
        state.begin("physical_" + f"{i:064x}", A.RENAME_DEVICE, {"alias": "New"}, "s")
    assert state.view(first.reference, "s", now=0) == {}
    assert not state.confirm(first, {"alias": "Old"}, now=0, observed_at=1)


def snapshot():
    return {"alarm_status": {"kept": True}, "detailed_installation": {"installation": {
        "numinst": "test", "devices": [{"id_service": "1", "type": "MG", "id": "id", "code": "06", "name": "Old", "is_active": True}],
    }}}


def test_alias_merge_preserves_input_and_unrelated_snapshot_fields():
    original = snapshot()
    device = physical_inventory(original, "test")[0]
    updated = merge_confirmed_alias(original, "test", device, "New")
    assert updated["detailed_installation"]["installation"]["devices"][0]["name"] == "New"
    assert original["detailed_installation"]["installation"]["devices"][0]["name"] == "Old"
    assert updated["alarm_status"] == original["alarm_status"]


@pytest.mark.parametrize("change", ["foreign", "missing", "duplicate"])
def test_alias_merge_cannot_address_an_absent_or_ambiguous_resource(change):
    original = snapshot()
    device = physical_inventory(original, "test")[0]
    if change == "foreign":
        original["detailed_installation"]["installation"]["numinst"] = "other"
    elif change == "missing":
        original.clear()
    else:
        original["detailed_installation"]["installation"]["devices"].append(deepcopy(original["detailed_installation"]["installation"]["devices"][0]))
    assert merge_confirmed_alias(original, "test", device, "New") is None


def test_inventory_reconciles_alias_but_not_independent_program_values():
    original = snapshot()
    device = physical_inventory(original, "test")[0]
    ref = physical_reference("entry", "test", device)
    state = DeviceManagementState()
    token = state.begin(ref, A.RENAME_DEVICE, {"alias": "New"}, "s")
    state.confirm(token, {"alias": "New"}, now=0, observed_at=1)
    token = state.begin(ref, A.SET_DEVICE_CHIME, {"enabled": True}, "s")
    state.confirm(token, {"enabled": True}, now=0, observed_at=1)
    state.reconcile_aliases(original, "entry", "test", "s", observed_at=2)
    view = state.view(ref, "s", now=1)
    assert view["alias"]["value"] == "Old" and view["alias"]["source"] == "inventory"
    assert view["chime"]["value"] is True
    state.reconcile_aliases({}, "entry", "test", "s", observed_at=3)
    assert state.view(ref, "s", now=1) == {}


@pytest.mark.parametrize("alias", [None, "A" * 129, "A\nB"])
def test_inventory_alias_projection_does_not_bypass_label_bounds(alias):
    original = snapshot()
    device = physical_inventory(original, "test")[0]
    ref = physical_reference("entry", "test", device)
    state = DeviceManagementState()
    old = state.begin(ref, A.RENAME_DEVICE, {"alias": "New"}, "s")
    original["detailed_installation"]["installation"]["devices"][0]["name"] = alias
    state.reconcile_aliases(original, "entry", "test", "s", observed_at=2)
    assert state.view(ref, "s", now=0)["alias"]["value"] is None
    assert not state.confirm(old, {"alias": "New"}, now=1, observed_at=3)


def test_inventory_does_not_supersede_a_pending_independent_chime_intent():
    original = snapshot()
    device = physical_inventory(original, "test")[0]
    ref = physical_reference("entry", "test", device)
    state = DeviceManagementState()
    chime = state.begin(ref, A.SET_DEVICE_CHIME, {"enabled": True}, "s")
    state.reconcile_aliases(original, "entry", "test", "s", observed_at=2)
    assert state.confirm(chime, {"enabled": True}, now=0, observed_at=3)
    alias = state.begin(ref, A.RENAME_DEVICE, {"alias": "New"}, "s")
    state.confirm(alias, {"alias": "New"}, now=1, observed_at=4)
    chime = state.begin(ref, A.SET_DEVICE_CHIME, {"enabled": False}, "s")
    state.reconcile_aliases(original, "entry", "test", "s", observed_at=5)
    assert state.confirm(chime, {"enabled": False}, now=2, observed_at=6)


def test_alias_merge_retains_other_and_malformed_rows_and_rejects_readdressing():
    original = snapshot()
    rows = original["detailed_installation"]["installation"]["devices"]
    rows.extend([None, {**rows[0], "id": "second", "code": "07"}])
    device = physical_inventory(original, "test")[0]
    updated = merge_confirmed_alias(original, "test", device, "New")
    assert updated["detailed_installation"]["installation"]["devices"][1:] == rows[1:]
    rows[2]["code"] = "06"
    assert merge_confirmed_alias(original, "test", device, "New") is None
    rows[0]["code"] = "other"
    assert merge_confirmed_alias(original, "test", device, "New") is None
    no_code = physical_inventory({"detailed_installation": {"installation": {"numinst": "test", "devices": [{**rows[0], "code": None}]}}}, "test")[0]
    assert merge_confirmed_alias(original, "test", no_code, "New") is None


@pytest.mark.parametrize("result", [None, [], "PRIVATE"])
def test_non_mapping_results_are_unconfirmed(result):
    state = DeviceManagementState()
    token = state.begin(REF, A.RENAME_DEVICE, {"alias": "New"}, "s")
    assert not state.confirm(token, result, now=0, observed_at=1)
    assert state.view(REF, "s", now=1)["alias"]["state"] == "unconfirmed"


def test_errors_and_expiry_keep_timestamped_history_without_publishing_it_as_current():
    state = DeviceManagementState()
    first = state.begin(REF, A.SET_DEVICE_CHIME, {"enabled": True}, "s")
    state.confirm(first, {"enabled": True}, now=0, observed_at=1)
    second = state.begin(REF, A.SET_DEVICE_CHIME, {"enabled": False}, "s")
    state.fail(second)
    view = state.view(REF, "s", now=1)["chime"]
    assert view["value"] is None and view["last_confirmed"] == {"value": True, "observed_at": 1, "source": "panel_confirmation"}
    view["last_confirmed"]["value"] = False
    assert state.view(REF, "s", now=2)["chime"]["last_confirmed"]["value"] is True
    read = state.begin(REF, A.GET_SENSOR_MODES, {}, "s")
    state.confirm(read, {"partial_day": True, "partial_night": False, "total": True}, now=2, observed_at=2)
    read = state.begin(REF, A.GET_SENSOR_MODES, {}, "s")
    state.confirm(read, {"partial_day": None, "partial_night": False, "total": None}, now=3, observed_at=3)
    assert state.view(REF, "s", now=4)["partial_day"]["last_confirmed"]["value"] is True
    expired = state.view(REF, "s", now=304)["partial_night"]
    assert expired["state"] == "stale" and expired["value"] is None
    assert expired["last_confirmed"]["observed_at"] == 3
