"""Verify exact scope, identity and reported lock settings."""

from dataclasses import replace

import pytest

from custom_components.my_verisure.core.application.management import ManagementContext, ManagementError
from custom_components.my_verisure.core.application.smart_lock_settings import (
    SmartLockSettingsScope, lock_autolock, smart_lock_settings,
)
from custom_components.my_verisure.core.application.smart_lock_status import SmartLockTarget

_TARGET = SmartLockTarget("physical_synthetic", 3, "Synthetic lock", "03")
_CONTEXT = ManagementContext("synthetic", "SDVECUD", "caps", {"519": {}})


def test_scope_binds_exact_roster_account_panel_and_aggregate_grant():
    scope = SmartLockSettingsScope.open(_CONTEXT, "session", (_TARGET,), True)
    assert scope.unique_installation_lock and scope.target(_TARGET.reference) is _TARGET
    scope.require_context(_CONTEXT, "session")
    assert "session" not in repr(scope)
    with pytest.raises(ManagementError):
        scope.target("unrelated")
    for context, session, targets, unique in (
        (replace(_CONTEXT, installation_id="other"), "session", (_TARGET,), True),
        (replace(_CONTEXT, panel="SDVFAST"), "session", (_TARGET,), True),
        (replace(_CONTEXT, capabilities="other"), "session", (_TARGET,), True),
        (_CONTEXT, "rotated", (_TARGET,), True),
        (_CONTEXT, "session", (replace(_TARGET, device_id="003"),), True),
        (_CONTEXT, "session", (_TARGET,), False),
        (_CONTEXT, "session", (_TARGET, replace(_TARGET, reference="other", device_id="04", slot=4)), True),
    ):
        changed = SmartLockSettingsScope.open(context, session, targets, unique)
        assert changed.binding != scope.binding
    assert not SmartLockSettingsScope.open(replace(_CONTEXT, panel="SDVECUW"), "session", (_TARGET,), False).unique_installation_lock
    with pytest.raises(ManagementError):
        scope.require_context(_CONTEXT, "changed")


@pytest.mark.parametrize(("panel", "services", "caps", "session", "targets"), [
    ("unknown", {"519": {}}, "caps", "session", (_TARGET,)),
    ("SDVECUD", {"52": {}}, "caps", "session", (_TARGET,)),
    ("SDVECUD", {"519": {}}, "", "session", (_TARGET,)),
    ("SDVECUD", {"519": {}}, "caps", "session", ()),
    ("SDVECUD", {"519": {}}, "caps", None, (_TARGET,)),
    ("SDVECUD", {"519": {}}, "caps", "", (_TARGET,)),
])
def test_settings_require_supported_panel_grant_and_an_available_target(panel, services, caps, session, targets):
    with pytest.raises(ManagementError):
        SmartLockSettingsScope.open(ManagementContext("synthetic", panel, caps, services), session, targets, True)


@pytest.mark.parametrize(("identity", "legacy"), [("DR03", False), ("03", False), (3, True), ("03", True)])
def test_project_settings_for_exact_device(identity, legacy):
    wire = {"deviceNumber" if legacy else "zoneId": identity, "features": {
        "holdBackLatchTime": 0, "autolock": {"active": False, "timeout": "30"}, "private": "omitted",
    }, "serialNumber": "synthetic-private"}
    assert smart_lock_settings(wire, _TARGET, legacy=legacy) == (
        {"hold_back_latch_time": 0, "autolock": {"active": False, "timeout_seconds": 30}}, False,
    )


@pytest.mark.parametrize("identity", [None, False, "DR103", "DD03", "DR0003", 3.0, ["03"]])
def test_foreign_or_malformed_identity_cannot_supply_settings(identity):
    with pytest.raises(ManagementError):
        smart_lock_settings({"zoneId": identity}, _TARGET, legacy=False)


@pytest.mark.parametrize(("features", "latch", "missing"), [
    (None, None, True), ({}, None, True), ({"autolock": None}, None, False),
    ({"holdBackLatchTime": 15}, 15, True), ({"holdBackLatchTime": 16}, None, True),
    ({"holdBackLatchTime": -1}, None, True), ({"holdBackLatchTime": True}, None, True),
])
def test_missing_settings_remain_unknown_and_distinguish_absence(features, latch, missing):
    assert smart_lock_settings({"zoneId": "DR03", "features": features}, _TARGET, legacy=False) == (
        {"hold_back_latch_time": latch, "autolock": {"active": None, "timeout_seconds": None}}, missing,
    )


def test_corrupt_feature_root_is_rejected():
    with pytest.raises(ManagementError):
        smart_lock_settings({"zoneId": "DR03", "features": []}, _TARGET, legacy=False)


@pytest.mark.parametrize(("value", "active", "timeout"), [
    (True, None, None), ({"active": "true", "timeout": True}, None, None),
    ({"active": True, "timeout": 1800}, True, 1800), ({"active": None, "timeout": "300"}, None, 300),
    ({"active": False, "timeout": "999"}, False, None),
])
def test_auto_lock_explicit_values_do_not_convert_missing_or_make_up_presets(value, active, timeout):
    assert lock_autolock(value) == {"active": active, "timeout_seconds": timeout}
