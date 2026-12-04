"""Preserve lock identity, reported state and observation time at the domain boundary."""

from dataclasses import replace

import pytest

from custom_components.my_verisure.core.application.device_inventory import InventoryDevice, physical_reference
from custom_components.my_verisure.core.application.management import ManagementContext, ManagementError
from custom_components.my_verisure.core.application.smart_lock_status import (
    SmartLockStatusScope, smart_lock_status, smart_lock_targets,
)


def lock(code, *, active=True, family="DR", alias="<b>Front</b>"):
    return InventoryDevice(("519", family, f"synthetic-private-{code}"), family, alias, code, active)


@pytest.fixture
def context():
    return ManagementContext("synthetic", "SDVFAST", "caps", {"519": {}, "52": {}})


@pytest.fixture
def targets():
    return smart_lock_targets("entry", "synthetic", (lock("01"), lock("12", alias=None)))


def test_target_scope_is_exact_entry_and_rejects_bad_inactive_and_ambiguous_slots():
    known = lock("03")
    roster = (lock("01"), lock("1", active=False), lock("2", family="MG"), lock("bad"), lock(None), lock("00"),
              lock("18", active=False), lock("99", alias="a\nb"), lock("6", alias="x" * 129), known)
    rows = smart_lock_targets("entry", "synthetic", roster)
    assert [row.slot for row in rows] == [3, 6, 99]
    assert [row.alias for row in rows] == ["<b>Front</b>", None, None]
    assert rows[0].reference == physical_reference("entry", "synthetic", known)
    assert rows[0].reference != smart_lock_targets("other", "synthetic", roster)[0].reference
    assert smart_lock_targets("entry", "synthetic", (known,) * 65) == ()


@pytest.mark.parametrize("panel", ["SDVFAST", "SDVECUD"])
def test_binding_tracks_owner_controls_provider_session_installation_and_roster(context, targets, panel):
    context = replace(context, panel=panel)
    scope = SmartLockStatusScope.open(context, "session", targets)
    scope.require_context(context, "session")
    assert SmartLockStatusScope.open(context, "session", targets[:1]).binding != scope.binding
    assert SmartLockStatusScope.open(replace(context, installation_id="different"), "session", targets).binding != scope.binding
    for changed, session, roster in [
        (replace(context, panel="unfamiliar"), "session", targets),
        (replace(context, services={"519": {}}), "session", targets),
        (replace(context, capabilities=""), "session", targets),
        (context, "session", ()), (context, None, targets), (context, "", targets),
    ]:
        with pytest.raises(ManagementError):
            SmartLockStatusScope.open(changed, session, roster)
    with pytest.raises(ManagementError):
        scope.require_context(context, "new-session")


@pytest.mark.parametrize(("code", "state"), [
    ("0", "unknown"), ("1", "unlocked"), (2, "locked"), ("3", "blocked"), ("4", "busy"),
    ("5", "connection_error"), ("6", "battery_error"), ("7", "timeout"),
])
def test_official_status_codes_are_reported_separately_from_the_door(context, targets, code, state):
    scope = SmartLockStatusScope.open(context, "session", targets)
    packet = {"smartlockInfo": [
        {"deviceId": "DR01", "lockStatus": code, "statusTimestamp": "1796343690123", "serial": "private"},
        {"deviceId": "12", "lockStatus": "1", "statusTimestamp": 1796343690001},
    ]}
    assert smart_lock_status(packet, scope) == [
        {"alias": "<b>Front</b>", "state": state, "reported_at": "2026-12-04T00:21:30.123+00:00"},
        {"alias": None, "state": "unlocked", "reported_at": "2026-12-04T00:21:30.001+00:00"},
    ]


@pytest.mark.parametrize("timestamp", [None, "2026-12-03", 1796343690, "1796343690", True, "0" * 13, 10**13])
def test_missing_or_unproven_timestamp_preserves_the_reported_state(context, targets, timestamp):
    scope = SmartLockStatusScope.open(context, "session", targets)
    reading = smart_lock_status({"smartlockInfo": [
        {"deviceId": "1", "lockStatus": "2", "statusTimestamp": timestamp},
    ]}, scope)
    assert reading[0] == {"alias": "<b>Front</b>", "state": "locked", "reported_at": None}
    assert reading[1]["state"] == "unknown"


@pytest.mark.parametrize("code", [True, -1, "8", None])
def test_unknown_state_and_cross_slot_contamination(context, targets, code):
    scope = SmartLockStatusScope.open(context, "session", targets)
    packet = {"smartlockInfo": [None, {"deviceId": 1},
        {"deviceId": "1", "lockStatus": "1"}, {"deviceId": "DR01", "lockStatus": "2"},
        {"deviceId": "112", "lockStatus": "1"}, {"deviceId": "MG12", "lockStatus": "1"},
        {"deviceId": "DR12", "lockStatus": code, "statusTimestamp": "1796343690123"},
    ]}
    expected = [{"alias": target.alias, "state": "unknown", "reported_at": None} for target in targets]
    assert smart_lock_status(packet, scope) == expected
    assert smart_lock_status({}, scope) == expected
    assert smart_lock_status({"smartlockInfo": []}, scope) == expected
    for bad in [{}, [{}] * 65]:
        with pytest.raises(ManagementError):
            smart_lock_status({"smartlockInfo": bad}, scope)
