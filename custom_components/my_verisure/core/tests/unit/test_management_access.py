"""Management automation admission contracts.

Generated with ha-integration@aurora-smart-home v1.1.0
https://github.com/tonylofgren/aurora-smart-home
"""

import pytest

from ...application import management_access as access_module
from ...application.management import ManagementAction, ManagementError, PRIVATE_ACTIONS
from ...application.management_access import (
    AUTOMATION_WRITE_ACTIONS,
    ManagementAccess,
    ManagementInterventionRequired,
    ManagementOrigin,
    parse_automation_actions,
)


@pytest.mark.parametrize("enabled", [False, None, 1, "true"])
@pytest.mark.parametrize("origin", list(ManagementOrigin))
def test_disabled_management_rejects_all_origins(enabled, origin):
    access = ManagementAccess.from_settings(enabled, ["rename_key"])
    with pytest.raises(ManagementError, match="Enable installation management"):
        access.require(ManagementAction.LIST_KEYS, origin)


@pytest.mark.parametrize("origin", list(ManagementOrigin))
def test_public_read_requires_no_write_grant(origin):
    ManagementAccess.from_settings(True, []).require(ManagementAction.LIST_KEYS, origin)


def test_automation_write_catalog_requires_explicit_review():
    assert AUTOMATION_WRITE_ACTIONS == {
        ManagementAction.RENAME_DEVICE,
        ManagementAction.SET_SENSOR_MODES,
        ManagementAction.SET_DEVICE_CHIME,
        ManagementAction.SET_ENTRY_EXIT_DELAYS,
        ManagementAction.SET_PARTITION_DELAYS,
        ManagementAction.SET_COMFORT_THRESHOLDS,
        ManagementAction.RENAME_KEY,
        ManagementAction.SET_ROUTINE_NOTIFICATIONS,
        ManagementAction.ACTIVATE_SMART_ROUTINE,
        ManagementAction.SET_PROGRAM_ACTIVE,
        ManagementAction.EDIT_PROGRAM,
        ManagementAction.CREATE_PROGRAM,
        ManagementAction.DELETE_PROGRAM,
        ManagementAction.RENAME_REMINDER,
        ManagementAction.SET_REMINDER_ACTIVE,
        ManagementAction.SET_REMINDER_SCHEDULE,
        ManagementAction.CREATE_REMINDER,
        ManagementAction.DELETE_REMINDER,
        ManagementAction.SCHEDULE_MAINTENANCE,
        ManagementAction.CANCEL_MAINTENANCE,
    }


@pytest.mark.parametrize("action", sorted(AUTOMATION_WRITE_ACTIONS))
def test_automation_write_is_denied_until_its_exact_action_is_enabled(action):
    with pytest.raises(ManagementError, match="not enabled"):
        ManagementAccess.from_settings(True, []).require(action, ManagementOrigin.AUTOMATION)
    ManagementAccess.from_settings(True, [action.value]).require(action, ManagementOrigin.AUTOMATION)


def test_one_enabled_action_does_not_authorize_another():
    access = ManagementAccess.from_settings(True, ["rename_key"])
    with pytest.raises(ManagementError, match="not enabled"):
        access.require(ManagementAction.RENAME_DEVICE, ManagementOrigin.AUTOMATION)


@pytest.mark.parametrize("action", sorted(PRIVATE_ACTIONS))
def test_automation_cannot_use_private_phases_even_with_a_forged_grant(action):
    access = ManagementAccess(True, frozenset({action}))
    with pytest.raises(ManagementError, match="interactive administrator"):
        access.require(action, ManagementOrigin.AUTOMATION)


def test_catalog_revocation_blocks_a_previously_parsed_grant(monkeypatch):
    access = ManagementAccess.from_settings(True, ["rename_key"])
    monkeypatch.setattr(access_module, "AUTOMATION_WRITE_ACTIONS", frozenset())
    with pytest.raises(ManagementError, match="not enabled"):
        access.require(ManagementAction.RENAME_KEY, ManagementOrigin.AUTOMATION)


@pytest.mark.parametrize("action", list(ManagementAction))
def test_interactive_operations_keep_their_existing_admission(action):
    ManagementAccess.from_settings(True, []).require(action, ManagementOrigin.INTERACTIVE)


@pytest.mark.parametrize("value", [None, False, 1, "rename_key", {}, ("rename_key",)])
def test_malformed_stored_selection_grants_no_automation_write(value):
    with pytest.raises(ManagementError, match="supported automation actions"):
        parse_automation_actions(value)
    access = ManagementAccess.from_settings(True, value)
    assert access.automation_actions == frozenset()
    with pytest.raises(ManagementError, match="not enabled"):
        access.require(ManagementAction.RENAME_KEY, ManagementOrigin.AUTOMATION)


@pytest.mark.parametrize("value", [
    ["rename_key", "unknown"], ["list_keys"], ["send_key_rename_sms"],
    ["confirm_key_rename"], ["set_wifi_configuration"], [None], [False], [{}],
    ["RENAME_KEY"], ["rename_key"] * (len(AUTOMATION_WRITE_ACTIONS) + 1),
])
def test_unknown_private_read_or_oversized_selections_fail_closed(value):
    with pytest.raises(ManagementError, match="supported automation actions"):
        parse_automation_actions(value)
    assert ManagementAccess.from_settings(True, value).automation_actions == frozenset()


def test_valid_selection_is_deduplicated_and_empty_selection_revokes_all():
    assert parse_automation_actions(["rename_key", "rename_key"]) == {ManagementAction.RENAME_KEY}
    assert parse_automation_actions([]) == frozenset()


@pytest.mark.parametrize("action", [None, "rename_key", False])
def test_untyped_action_cannot_bypass_admission(action):
    with pytest.raises(ManagementError, match="Unsupported management action or caller"):
        ManagementAccess.from_settings(True, ["rename_key"]).require(action, ManagementOrigin.AUTOMATION)


@pytest.mark.parametrize("origin", [None, "interactive", "automation", False])
def test_untyped_origin_cannot_bypass_admission(origin):
    with pytest.raises(ManagementError, match="Unsupported management action or caller"):
        ManagementAccess.from_settings(True, ["rename_key"]).require(ManagementAction.RENAME_KEY, origin)


def test_intervention_result_contains_only_public_operation_codes():
    intervention = ManagementInterventionRequired(ManagementAction.RENAME_KEY)
    assert intervention.response() == {
        "outcome": "intervention_required",
        "reason": "sms_verification_required",
        "action": "rename_key",
    }
    assert "SMS verification" in str(intervention)
