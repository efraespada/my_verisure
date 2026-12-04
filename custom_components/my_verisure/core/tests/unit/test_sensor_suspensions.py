"""Verify exact identities, current scope and independent active and schedule data."""

from dataclasses import replace

import pytest

from custom_components.my_verisure.core.api.management_client import ManagementClient
from custom_components.my_verisure.core.application.device_inventory import InventoryDevice
from custom_components.my_verisure.core.application.management import ManagementContext, ManagementError
from custom_components.my_verisure.core.application.sensor_suspensions import (
    SensorSuspensionsScope, SuspensionTarget, sensor_suspensions, suspension_targets,
)

_CONTEXT = ManagementContext("installation", "SDVFAST", "permissions", {"98": {}})
_TARGET = SuspensionTarget("physical_synthetic", "MG06")


def _scope():
    return SensorSuspensionsScope.open(_CONTEXT, "session", (_TARGET,))


def _device(family, code, id="one", active=True):
    return InventoryDevice(("1", family, id), family, "Synthetic detector", code, active)


def test_official_device_selection_preserves_inactive_entries_and_rejects_collisions():
    devices = [_device("MG", "6", "first", False), _device("MG", "7"), _device("MG", "07", "duplicate"),
               _device("MR", "14"), _device("VK", "22"), _device("MG", None), _device("MG", " 12"), _device("MG", "0")]
    assert {target.zone for target in suspension_targets("entry", "installation", devices)} == {"MG06", "MR14"}
    assert not suspension_targets("entry", "installation", [_device("MG", str(index)) for index in range(1, 130)])


@pytest.mark.parametrize(("panel", "services", "caps", "session"), [
    ("unknown", {"98": {}}, "caps", "session"), ("SDVFAST", {"508": {}}, "caps", "session"),
    ("SDVFAST", {"98": {}}, "", "session"), ("SDVFAST", {"98": {}}, "caps", False),
    ("SDVFAST", {"98": {}}, "caps", ""),
])
def test_invalid_scope_cannot_open(panel, services, caps, session):
    with pytest.raises(ManagementError):
        SensorSuspensionsScope.open(ManagementContext("installation", panel, caps, services), session, ())


def test_current_scope_binds_exact_installation_session_permissions_and_roster():
    scope = _scope()
    scope.require_context(_CONTEXT, "session")
    assert scope.target(None) is None and scope.target(_TARGET.reference) is _TARGET
    with pytest.raises(ManagementError):
        scope.target("unrelated")
    with pytest.raises(ManagementError):
        scope.require_context(_CONTEXT, "different")
    for context in (replace(_CONTEXT, installation_id="other"), replace(_CONTEXT, panel="SDVECUD"),
                    replace(_CONTEXT, capabilities="changed")):
        assert SensorSuspensionsScope.open(context, "session", (_TARGET,)).binding != scope.binding
    assert SensorSuspensionsScope.open(_CONTEXT, "session", ()).binding != scope.binding


def test_all_schedule_is_independent_of_active_flags_and_sanitizes_ambiguous_rows():
    result = sensor_suspensions({"active": True, "schList": [
        {"device": "MG06", "startDate": "29-03-2026", "startHour": "02:08:23", "idSch": "synthetic-only"},
        {"device": "MG06", "startDate": "2026-03-30", "startHour": "00:00"},
        {"device": "MC07", "startDate": "2026-02-29", "startHour": "24:00"},
        {"device": "YP30", "startDate": "30/03/2026", "startHour": 100}, {"device": "bad"}, None,
    ]}, _scope(), None)
    assert result == {"state": None, "omitted": 2, "schedules": [
        {"reference": _TARGET.reference, "date": "2026-03-29", "time": "02:08:23"},
        {"reference": _TARGET.reference, "date": "2026-03-30", "time": "00:00"},
        {"reference": None, "date": None, "time": None}, {"reference": None, "date": None, "time": None},
    ]}


@pytest.mark.parametrize(("flag", "rows", "state"), [
    (True, [], "active"), (False, [], "unknown"), (None, [], "unknown"),
    (True, [{"device": "MG06"}], "active"), (False, [{"device": "MG06"}], "suspended"),
    ("false", [{"device": "MG06"}], "unknown"), (False, [{"device": "MG06"}, {}], "unknown"),
    (True, [{}], "unknown"),
])
def test_selected_state_requires_explicit_flag_and_structurally_complete_data(flag, rows, state):
    result = sensor_suspensions({"active": flag, "schList": rows}, _scope(), _TARGET)
    assert result["state"] == state
    assert len(result["schedules"]) + result["omitted"] == len(rows)


@pytest.mark.parametrize("rows", [None, {}, [None] * 129, [{"device": "MG16", "startDate": "2026-12-01"}]])
def test_incomplete_or_foreign_selected_result_fails_closed(rows):
    with pytest.raises(ManagementError):
        sensor_suspensions({"active": False, "schList": rows}, _scope(), _TARGET)


async def test_adapter_rejects_unscoped_target_before_asking_for_credentials():
    client = object.__new__(ManagementClient)
    with pytest.raises(ManagementError):
        await client.sensor_suspensions(_CONTEXT, _scope(), SuspensionTarget("another", "MG16"), lambda: None)
