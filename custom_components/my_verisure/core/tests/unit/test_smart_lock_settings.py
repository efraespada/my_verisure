"""Verify exact scope, identity and reported lock settings."""

from dataclasses import replace
from unittest.mock import Mock

import pytest

from custom_components.my_verisure.core.api.management_client import ManagementClient
from custom_components.my_verisure.core.application.management import ManagementContext, ManagementError
from custom_components.my_verisure.core.application.smart_lock_settings import (
    SmartLockAutolockChange, SmartLockSettingsReview, SmartLockSettingsScope, SmartLockSnapshot, lock_autolock,
    lock_calibration, lock_settings_baseline, require_unique_lock, smart_lock_settings, valid_assistant_time,
)
from custom_components.my_verisure.core.application.smart_lock_status import SmartLockTarget

_TARGET = SmartLockTarget("physical_synthetic", 3, "Synthetic lock", "03", ("519", "DR", "synthetic-lock"))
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


def test_review_targets_only_the_official_assistant_presets_and_binds_the_baseline():
    scope = SmartLockSettingsScope.open(_CONTEXT, "session", (_TARGET,), True)
    baseline = smart_lock_settings({"zoneId": "DR03", "features": {
        "holdBackLatchTime": 5, "autolock": {"active": False, "timeout": 1800},
    }}, _TARGET, legacy=False)[0]
    review = SmartLockSettingsReview("0" * 32, scope, _TARGET.reference, "actor", lock_settings_baseline(baseline), 300)
    review.require(scope, _TARGET.reference, "actor", "0" * 32, 299)
    for offered in (0, 3, 5, 10, 15):
        assert review.input_for(baseline, offered) == {"holdBackLatchTime": offered}
    for invalid in ("15", True, 4, -1, 16, None):
        assert not valid_assistant_time(invalid)
    with pytest.raises(ManagementError):
        review.input_for(baseline, 4)
    with pytest.raises(ManagementError):
        review.input_for({**baseline, "hold_back_latch_time": 10}, 15)
    for presented in (
        (replace(scope, binding="other"), _TARGET.reference, "actor", "0" * 32, 1),
        (scope, "other", "actor", "0" * 32, 1), (scope, _TARGET.reference, "other", "0" * 32, 1),
        (scope, _TARGET.reference, "actor", "1" * 32, 1), (scope, _TARGET.reference, "actor", "0" * 32, 300),
    ):
        with pytest.raises(ManagementError):
            review.require(*presented)


async def test_protected_transport_refuses_legacy_patch_before_provider_admission():
    legacy = replace(_CONTEXT, panel="SDVFAST")
    scope = SmartLockSettingsScope.open(legacy, "session", (_TARGET,), False)
    review = SmartLockSettingsReview("0" * 32, scope, _TARGET.reference, "actor", (5, False, 1800), 300)
    guard = Mock()
    with pytest.raises(ManagementError):
        await ManagementClient(Mock()).change_smart_lock_settings(legacy, review, 10, guard)
    guard.assert_not_called()


@pytest.mark.parametrize("value", [{"active": 1}, {"active": True, "timeout_seconds": 30}, {},
                                  {"timeout_seconds": "30"}, {"timeout_seconds": 15}])
def test_autolock_change_encodes_only_one_approved_field(value):
    with pytest.raises(ManagementError):
        SmartLockAutolockChange(**value)


@pytest.mark.parametrize(("features", "result"), [(None, None), ({"calibrationType": 2}, 2),
                                                  ({"calibrationType": True}, None), ({"calibrationType": 2**31}, None)])
def test_private_calibration_observation_is_an_exact_graphql_integer(features, result):
    assert lock_calibration({"features": features}) == result


def test_installation_wide_autolock_requires_fresh_and_unique_matching_roster():
    lock = {"idService": "519", "type": "DR", "id": "synthetic-lock", "code": "03"}
    contact = {"idService": "426", "type": "MG", "id": "unrelated-synthetic", "code": "07"}
    require_unique_lock({"devices": [lock, contact]}, _TARGET)
    for rows in (None, [], [lock] * 257, [lock, lock], [lock, {}], [lock, 1], [lock, {"type": ""}],
                 [{**lock, "id": "replaced-lock"}], [{**lock, "code": "04"}]):
        with pytest.raises(ManagementError):
            require_unique_lock({"devices": rows}, _TARGET)
    with pytest.raises(ManagementError):
        require_unique_lock({"devices": [lock]}, replace(_TARGET, identity=None))


def test_autolock_review_checks_exact_calibration_and_unchanged_counterpart():
    scope = SmartLockSettingsScope.open(_CONTEXT, "session", (_TARGET,), True)
    settings = {"hold_back_latch_time": 5, "autolock": {"active": False, "timeout_seconds": 1800}}
    observed = SmartLockSnapshot(settings, 2)
    review = SmartLockSettingsReview("0" * 32, scope, _TARGET.reference, "actor", lock_settings_baseline(settings), 300, 2)
    update = SmartLockAutolockChange(active=True)
    assert observed.autolock_available(scope)
    assert not observed.autolock_available(replace(scope, targets=(replace(_TARGET, identity=None),)))
    assert not SmartLockSnapshot({**settings, "autolock": {"active": False, "timeout_seconds": None}}, 2).autolock_available(scope)
    assert review.autolock_input_for(observed, update) == {"holdBackLatchTime": 5, "doorStatusCalibration": 2, "autoLockActive": True}
    changed = {**settings, "autolock": {"active": True, "timeout_seconds": 1800}}
    assert review.autolock_confirmed(SmartLockSnapshot(changed, 2), update)
    assert not review.autolock_confirmed(SmartLockSnapshot(changed, 1), update)
    assert not review.autolock_confirmed(SmartLockSnapshot({**changed, "autolock": {"active": True, "timeout_seconds": 30}}, 2), update)
    for current in (SmartLockSnapshot(settings, 1), SmartLockSnapshot({**settings, "hold_back_latch_time": 4}, 2),
                    SmartLockSnapshot({**settings, "hold_back_latch_time": 10}, 2)):
        with pytest.raises(ManagementError):
            review.autolock_input_for(current, update)


async def test_installation_wide_edit_without_unique_scope_fails_before_provider_admission():
    scope = SmartLockSettingsScope.open(_CONTEXT, "session", (_TARGET,), False)
    review = SmartLockSettingsReview("0" * 32, scope, _TARGET.reference, "actor", (5, False, 1800), 300, 2)
    guard = Mock()
    with pytest.raises(ManagementError):
        await ManagementClient(Mock()).change_smart_lock_settings(_CONTEXT, review, SmartLockAutolockChange(active=False), guard)
    guard.assert_not_called()
