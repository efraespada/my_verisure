"""Real HA dispatch shares routine observations without discovery requests.

Generated with ha-integration@aurora-smart-home v1.1.0
https://github.com/tonylofgren/aurora-smart-home
"""

# Imported shared pytest fixtures are intentionally shadowed by test arguments.
# flake8: noqa: F811

import asyncio
from copy import deepcopy
from datetime import timedelta
from unittest.mock import Mock

import pytest
import probatio
from homeassistant.exceptions import HomeAssistantError
from homeassistant.util import dt as dt_util

from custom_components.my_verisure.coordinator import MyVerisureDataUpdateCoordinator
from custom_components.my_verisure.core.application.key_rename import KeyRenameVerificationRequired
from custom_components.my_verisure.core.application.management import ManagementAction as A, ManagementError
from custom_components.my_verisure.core.application.management_access import ManagementVerificationRequired
from custom_components.my_verisure.core.const import CONF_AUTOMATION_ACTIONS, CONF_MANAGEMENT_ENABLED
from custom_components.my_verisure.core.tests.unit.test_legacy_program_activation import weekly_edit, weekly_program
from custom_components.my_verisure.core.tests.unit.test_legacy_program_membership import available_program_services, program_creation
from custom_components.my_verisure.management_websocket import management_catalog
from custom_components.my_verisure.tests.test_management_services import installation, admin, _call  # noqa: F401


def grant(coordinator):
    coordinator.data["detailed_installation"]["installation"]["services"].extend([
        {"id_service": code, "active": True, "visible": True} for code in ("60", "62")
    ])


async def test_catalog_is_local_then_explicit_reads_share_bounded_independent_results(hass, installation, admin):
    entry, _, coordinator, client = installation; grant(coordinator)
    before = deepcopy(dict(entry.data)), deepcopy(dict(entry.options)), deepcopy(coordinator.data)
    assert coordinator.management_routines() == {}
    selected = management_catalog(hass, entry.entry_id)["selected"]
    assert selected["routine_sources"] == ["smart", "legacy", "protect_me"]
    assert selected["routines"] == {}
    client.execute.assert_not_awaited()
    client.execute.return_value = {"items": [], "legal": True, "notify_only_failures": False}
    await _call(hass, A.LIST_ROUTINES, {"config_entry_id": entry.entry_id}, admin, response=True)
    first = management_catalog(hass, entry.entry_id)["selected"]["routines"]
    assert first["notification_preference"]["value"] is False
    assert first["sources"]["legacy"]["value"] == {"items": [], "legal": True}
    client.execute.return_value = {"items": [{"description": "Synthetic", "token": "PRIVATE"}], "legal": False}
    await _call(hass, A.LIST_ROUTINES, {"config_entry_id": entry.entry_id, "variant": "protect_me"}, admin, response=True)
    second = management_catalog(hass, entry.entry_id)["selected"]["routines"]
    assert second["sources"]["legacy"] == first["sources"]["legacy"]
    assert second["sources"]["protect_me"]["value"] == {"items": [{"description": "Synthetic"}], "legal": False}
    assert client.execute.await_count == 2 and "PRIVATE" not in repr(second)
    assert (entry.data, entry.options, coordinator.data) == before


@pytest.mark.parametrize("failure", ["session", "role", "permission", "stale", "closing"])
async def test_a_result_losing_current_authority_is_not_published(hass, installation, admin, failure):
    entry, _, coordinator, client = installation; grant(coordinator)

    async def execute(*args):
        if failure == "session": coordinator.get_session_hash.return_value = "other"
        elif failure == "role": coordinator.data["detailed_installation"]["installation"]["role"] = "GUEST"
        elif failure == "permission": coordinator.data["detailed_installation"]["installation"]["services"] = []
        elif failure == "stale": coordinator.last_update_success = False
        else: coordinator._closing = True
        return {"items": [{"description": "PRIVATE_LATE"}], "legal": True}

    client.execute.side_effect = execute
    with pytest.raises(HomeAssistantError):
        await _call(hass, A.LIST_ROUTINES, {"config_entry_id": entry.entry_id}, admin, response=True)
    assert "PRIVATE_LATE" not in repr(coordinator.management_routines())
    client.execute.assert_awaited_once()


@pytest.mark.parametrize("failure", ["disabled", "stale", "foreign_runtime", "foreign_installation", "missing_capabilities", "unknown_panel"])
async def test_unavailable_cached_scope_denies_before_provider_access(hass, installation, admin, failure):
    entry, _, coordinator, client = installation; grant(coordinator)
    if failure == "disabled": hass.config_entries.async_update_entry(entry, options={CONF_MANAGEMENT_ENABLED: False})
    elif failure == "stale": coordinator.last_update_success = False
    elif failure == "foreign_runtime": coordinator.config_entry = Mock()
    elif failure == "foreign_installation": coordinator.installation_id = "other"
    elif failure == "missing_capabilities": coordinator.data["detailed_installation"]["installation"]["capabilities"] = ""
    else: coordinator.data["detailed_installation"]["installation"]["panel"] = "unknown"
    with pytest.raises(HomeAssistantError):
        await _call(hass, A.LIST_ROUTINES, {"config_entry_id": entry.entry_id}, admin, response=True)
    client.execute.assert_not_awaited()


async def test_pending_duplicate_cancellation_and_expiry_do_not_replay_a_provider_call(hass, installation):
    _, _, coordinator, client = installation; grant(coordinator)
    entered, release = asyncio.Event(), asyncio.Event()

    async def execute(*args):
        entered.set(); await release.wait()
        return {"items": [], "legal": True}

    client.execute.side_effect = execute
    task = asyncio.create_task(coordinator.async_manage_installation(A.LIST_ROUTINES, frozenset(), {}))
    try:
        await asyncio.wait_for(entered.wait(), 5)
        assert coordinator.management_routines()["sources"]["legacy"]["state"] == "pending"
        with pytest.raises(ManagementError):
            await coordinator.async_manage_installation(A.LIST_ROUTINES, frozenset(), {})
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)
        assert coordinator.management_routines()["sources"]["legacy"]["state"] == "unconfirmed"
        client.execute.assert_awaited_once()
    finally:
        release.set(); task.cancel(); await asyncio.gather(task, return_exceptions=True)
    client.execute.side_effect = None
    client.execute.return_value = {"items": [], "notify_only_failures": False}
    await coordinator.async_manage_installation(A.LIST_ROUTINES, frozenset(), {})
    runtime = coordinator._routine_settings_results
    runtime._state.expire(now=hass.loop.time() + 301)
    assert coordinator.management_routines()["notification_preference"]["state"] == "stale"
    assert runtime._timer is None and client.execute.await_count == 2


async def test_automation_opt_in_and_intervention_end_the_pending_result_without_sms(hass, installation):
    entry, _, coordinator, client = installation; grant(coordinator)
    values = {"config_entry_id": entry.entry_id, "only_failures": True, "expected": False}
    with pytest.raises(HomeAssistantError):
        await _call(hass, A.SET_ROUTINE_NOTIFICATIONS, values, response=True)
    client.execute.assert_not_awaited()
    hass.config_entries.async_update_entry(entry, options={**entry.options, CONF_AUTOMATION_ACTIONS: [A.SET_ROUTINE_NOTIFICATIONS.value]})
    client.execute.side_effect = KeyRenameVerificationRequired(Mock())
    response = await _call(hass, A.SET_ROUTINE_NOTIFICATIONS, values, response=True)
    assert response["outcome"] == "intervention_required"
    assert coordinator.management_routines()["notification_preference"]["state"] == "unconfirmed"
    client.execute.assert_awaited_once()


_SCHEDULE = {"start_date": "2028-02-29", "end_date": None, "time": "18:45", "days": "1010000"}


@pytest.mark.parametrize("action,target", [(A.SET_REMINDER_ACTIVE, {"active": True}), (A.SET_REMINDER_SCHEDULE, _SCHEDULE)])
async def test_reminder_change_has_its_own_automation_grant_and_exact_intervention_result(hass, installation, action, target):
    entry, _, coordinator, client = installation
    grant(coordinator)
    values = {"config_entry_id": entry.entry_id, "reminder_ref": "a" * 64, "expected": "b" * 64, **target}
    hass.config_entries.async_update_entry(entry, options={**entry.options, CONF_AUTOMATION_ACTIONS: [A.RENAME_REMINDER.value]})
    with pytest.raises(HomeAssistantError):
        await _call(hass, action, values, response=True)
    client.execute.assert_not_awaited()
    hass.config_entries.async_update_entry(entry, options={**entry.options, CONF_AUTOMATION_ACTIONS: [action.value]})
    client.execute.side_effect = ManagementVerificationRequired(sms=True, operation_accepted=True)
    response = await _call(hass, action, values, response=True)
    assert response["outcome"] == "intervention_required"
    assert response["operation_accepted"] is True
    assert coordinator.management_routines()["reminder_change"]["state"] == "unconfirmed"
    client.execute.assert_awaited_once()


@pytest.mark.parametrize("action,target", [(A.SET_REMINDER_ACTIVE, {"active": False}), (A.SET_REMINDER_SCHEDULE, _SCHEDULE)])
async def test_reminder_change_service_requires_a_baseline_and_publishes_confirmation(hass, installation, admin, action, target):
    entry, _, coordinator, client = installation
    grant(coordinator)
    values = {"config_entry_id": entry.entry_id, "reminder_ref": "a" * 64, **target}
    with pytest.raises(probatio.MultipleInvalid, match="expected"):
        await _call(hass, action, values, admin, response=True)
    client.execute.assert_not_awaited()
    expected = {**target, "changed": True, "reminder_state": "c" * 64}
    client.execute.return_value = expected
    action_values = {**values, "expected": "b" * 64}
    assert await _call(hass, action, action_values, admin, response=True) == expected
    selected = management_catalog(hass, entry.entry_id)["selected"]
    assert selected["routines"]["reminder_change"]["value"] == {"reminder_ref": "a" * 64, **expected}
    assert client.execute.await_args.args[-1] == {"reminder_ref": "a" * 64, "expected": "b" * 64, **target}


@pytest.mark.parametrize("challenge", [False, True])
async def test_reminder_creation_service_uses_an_explicit_roster_and_its_own_automation_grant(hass, installation, admin, challenge):
    entry, _, coordinator, client = installation
    grant(coordinator)
    installation_ref = {"config_entry_id": entry.entry_id}
    desired = {"start_date": (dt_util.now().date() + timedelta(days=1)).isoformat(), "end_date": None,
               "name": "Synthetic reminder", "condition": "PARCIAL", "time": "18:45", "days": "1111111"}
    request = {**installation_ref, "expected": "a" * 64, **desired}
    with pytest.raises(HomeAssistantError):
        await _call(hass, A.CREATE_REMINDER, request, admin, response=True)
    client.execute.assert_not_awaited()
    assert A.CREATE_REMINDER.value in management_catalog(hass, entry.entry_id)["selected"]["actions"]
    client.execute.return_value = {"items": [], "legal": True, "creation": {"expected": "a" * 64, "conditions": ["TOTAL", "PARCIAL"]}}
    read = await _call(hass, A.LIST_ROUTINES, {**installation_ref, "variant": "protect_me"}, admin, response=True)
    assert read["creation"]["expected"] == request["expected"]
    hass.config_entries.async_update_entry(entry, options={**entry.options, CONF_AUTOMATION_ACTIONS: [A.SET_REMINDER_SCHEDULE.value]})
    with pytest.raises(HomeAssistantError):
        await _call(hass, A.CREATE_REMINDER, request, response=True)
    client.execute.assert_awaited_once()
    hass.config_entries.async_update_entry(entry, options={**entry.options, CONF_AUTOMATION_ACTIONS: [A.CREATE_REMINDER.value]})
    accepted = {**desired, "created": True, "active": False, "reminder_ref": "b" * 64, "reminder_state": "c" * 64}
    if challenge:
        client.execute.side_effect = ManagementVerificationRequired(sms=True, operation_accepted=True)
    else:
        client.execute.return_value = accepted
    response = await _call(hass, A.CREATE_REMINDER, request, response=True)
    assert client.execute.await_args.args[-1] == {"expected": "a" * 64, **desired}
    selected = management_catalog(hass, entry.entry_id)["selected"]
    receipt = selected["routines"]["reminder_change"]
    if challenge:
        assert response["outcome"] == "intervention_required" and response["operation_accepted"] is True
        assert receipt["state"] == "unconfirmed"
    else:
        assert response == accepted and receipt["value"] == accepted
        assert selected["routines"]["sources"]["protect_me"]["state"] == "stale"
    with pytest.raises(HomeAssistantError):
        await _call(hass, A.CREATE_REMINDER, request, response=True)
    assert client.execute.await_count == 2


@pytest.mark.parametrize("challenge", [False, True])
async def test_reminder_deletion_service_requires_a_fresh_target_and_its_own_automation_grant(hass, installation, admin, challenge):
    entry, _, coordinator, client = installation
    grant(coordinator)
    installation_ref = {"config_entry_id": entry.entry_id}
    review = {"reminder_ref": "a" * 64, "expected": "b" * 64}
    request = {**installation_ref, **review}
    with pytest.raises(HomeAssistantError):
        await _call(hass, A.DELETE_REMINDER, request, admin, response=True)
    client.execute.assert_not_awaited()
    assert A.DELETE_REMINDER.value in management_catalog(hass, entry.entry_id)["selected"]["actions"]
    row = {"description": "Synthetic reminder", "active": False, "action": "PARCIAL", "repeat": True,
           "prenotification": False, "startDate": "2028-02-29", "endDate": None, "days": "1000010", "time": "20:30",
           "onFly": False, "cancel": False, "postpone": True, "postponeTime": 5, "deletion": review}
    client.execute.return_value = {"items": [row], "legal": True}
    await _call(hass, A.LIST_ROUTINES, {**installation_ref, "variant": "protect_me"}, admin, response=True)
    hass.config_entries.async_update_entry(entry, options={**entry.options, CONF_AUTOMATION_ACTIONS: [A.CREATE_REMINDER.value]})
    with pytest.raises(HomeAssistantError):
        await _call(hass, A.DELETE_REMINDER, request, response=True)
    client.execute.assert_awaited_once()
    hass.config_entries.async_update_entry(entry, options={**entry.options, CONF_AUTOMATION_ACTIONS: [A.DELETE_REMINDER.value]})
    accepted = {"deleted": True, "reminder_ref": review["reminder_ref"], "deletion_state": review["expected"], "name": row["description"]}
    if challenge:
        client.execute.side_effect = ManagementVerificationRequired(sms=True, operation_accepted=True)
    else:
        client.execute.return_value = accepted
    response = await _call(hass, A.DELETE_REMINDER, request, response=True)
    assert client.execute.await_args.args[-1] == review
    selected = management_catalog(hass, entry.entry_id)["selected"]
    receipt = selected["routines"]["reminder_change"]
    if challenge:
        assert response["outcome"] == "intervention_required" and response["operation_accepted"] is True
        assert receipt["state"] == "unconfirmed"
    else:
        assert response == accepted and receipt["value"] == accepted
        assert selected["routines"]["sources"]["protect_me"]["state"] == "stale"
    with pytest.raises(HomeAssistantError):
        await _call(hass, A.DELETE_REMINDER, request, response=True)
    assert client.execute.await_count == 2


@pytest.mark.parametrize("challenge", [False, True])
async def test_smart_activation_requires_a_consented_roster_and_its_own_automation_grant(hass, installation, admin, challenge):
    entry, _, coordinator, client = installation
    grant(coordinator)
    installation_ref = {"config_entry_id": entry.entry_id}
    request = {**installation_ref, "routine_ref": "a" * 64, "expected": "b" * 64}
    with pytest.raises(HomeAssistantError):
        await _call(hass, A.ACTIVATE_SMART_ROUTINE, request, admin, response=True)
    client.execute.assert_not_awaited()
    review = {"routine_ref": "a" * 64, "routine_state": "b" * 64, "active": False}
    client.execute.return_value = {"items": [{"active": False, "smartRoutineType": "DAY", "activation": review}], "legal": True}
    await _call(hass, A.LIST_ROUTINES, {**installation_ref, "variant": "smart"}, admin, response=True)
    hass.config_entries.async_update_entry(entry, options={**entry.options, CONF_AUTOMATION_ACTIONS: [A.SET_REMINDER_ACTIVE.value]})
    with pytest.raises(HomeAssistantError):
        await _call(hass, A.ACTIVATE_SMART_ROUTINE, request, response=True)
    client.execute.assert_awaited_once()
    hass.config_entries.async_update_entry(entry, options={**entry.options, CONF_AUTOMATION_ACTIONS: [A.ACTIVATE_SMART_ROUTINE.value]})
    accepted = {**review, "routine_state": "c" * 64, "active": True, "changed": True}
    if challenge:
        client.execute.side_effect = ManagementVerificationRequired(sms=True, operation_accepted=True)
    else:
        client.execute.return_value = accepted
    response = await _call(hass, A.ACTIVATE_SMART_ROUTINE, request, response=True)
    assert client.execute.await_args.args[-1] == {"routine_ref": "a" * 64, "expected": "b" * 64}
    selected = management_catalog(hass, entry.entry_id)["selected"]
    assert A.ACTIVATE_SMART_ROUTINE.value in selected["actions"]
    receipt = selected["routines"]["smart_activation"]
    if challenge:
        assert response["outcome"] == "intervention_required" and response["operation_accepted"] is True
        assert receipt["state"] == "unconfirmed"
    else:
        assert response == accepted and receipt["value"] == accepted
        assert selected["routines"]["sources"]["smart"]["state"] == "stale"
    with pytest.raises(HomeAssistantError):
        await _call(hass, A.ACTIVATE_SMART_ROUTINE, request, response=True)
    assert client.execute.await_count == 2


@pytest.mark.parametrize("challenge", [None, False, True])
@pytest.mark.parametrize("action,result_key", [(A.SET_PROGRAM_ACTIVE, "program_activation"), (A.EDIT_PROGRAM, "program_edit")])
async def test_program_edit_obeys_automation_scope_and_requires_a_new_read_after_attempt(hass, installation, admin, challenge, action, result_key):
    entry, _, coordinator, client = installation
    grant(coordinator)
    target = {"config_entry_id": entry.entry_id}
    action_values = weekly_edit() if action is A.EDIT_PROGRAM else {"program_ref": "a" * 64, "expected": "b" * 64, "active": True}
    with pytest.raises(HomeAssistantError):
        await _call(hass, action, {**target, **action_values}, admin, response=True)
    client.execute.assert_not_awaited()
    roster = {"items": [{**weekly_program(), "program_ref": "a" * 64, "program_state": "b" * 64}],
              "legal": True, "notify_only_failures": False}
    client.execute.return_value = roster
    await _call(hass, A.LIST_ROUTINES, target, admin, response=True)
    other_action = A.SET_PROGRAM_ACTIVE if action is A.EDIT_PROGRAM else A.EDIT_PROGRAM
    hass.config_entries.async_update_entry(entry, options={**entry.options, CONF_AUTOMATION_ACTIONS: [other_action.value]})
    with pytest.raises(HomeAssistantError):
        await _call(hass, action, {**target, **action_values}, response=True)
    client.execute.assert_awaited_once()
    hass.config_entries.async_update_entry(entry, options={**entry.options, CONF_AUTOMATION_ACTIONS: [action.value]})
    accepted = {key: value for key, value in action_values.items() if key != "expected"} | {"program_state": "c" * 64, "changed": True}
    client.execute.return_value = accepted
    if challenge is not None:
        client.execute.side_effect = ManagementVerificationRequired(sms=True, operation_accepted=challenge)
    response = await _call(hass, action, {**target, **action_values}, response=True)
    assert client.execute.await_args.args[-1] == action_values
    view = management_catalog(hass, entry.entry_id)["selected"]["routines"]
    if challenge is None:
        assert response == accepted and view[result_key]["value"] == accepted
    else:
        assert response["outcome"] == "intervention_required" and response.get("operation_accepted", False) is challenge
        assert view[result_key]["state"] == "unconfirmed"
    assert view["notification_preference"]["value"] is False
    with pytest.raises(HomeAssistantError):
        await _call(hass, action, {**target, **action_values}, response=True)
    assert client.execute.await_count == 2


@pytest.mark.parametrize("challenge", [None, True])
@pytest.mark.parametrize("action,result_key", [(A.CREATE_PROGRAM, "program_creation"), (A.DELETE_PROGRAM, "program_deletion")])
async def test_program_membership_obeys_individual_automation_grants_and_current_roster(hass, installation, admin, challenge, action, result_key):
    entry, _, coordinator, client = installation
    grant(coordinator)
    service = next(item for item in coordinator.data["detailed_installation"]["installation"]["services"] if item["id_service"] == "60")
    service.update(available_program_services("PERI")["60"])
    target = {"config_entry_id": entry.entry_id}
    creating = action is A.CREATE_PROGRAM
    robot_mode = A.DELETE_PROGRAM if creating else A.CREATE_PROGRAM
    start = dt_util.now().date() + timedelta(days=1)
    days = "".join("1" if index == start.weekday() else "0" for index in range(7))
    values = program_creation(expected="d" * 64, start_date=start.isoformat(), days=days, end_date=None) if creating else {
        "program_ref": "a" * 64, "expected": "b" * 64, "roster": "d" * 64,
    }
    with pytest.raises(HomeAssistantError):
        await _call(hass, action, {**target, **values}, admin, response=True)
    client.execute.assert_not_awaited()
    existing = weekly_program(program_ref="a" * 64, program_state="b" * 64)
    client.execute.return_value = {"items": [existing], "legal": True, "notify_only_failures": False,
                                   "program_roster": {"state": "d" * 64, "actions": ["PERI"]}}
    await _call(hass, A.LIST_ROUTINES, target, admin, response=True)
    hass.config_entries.async_update_entry(entry, options={**entry.options, CONF_AUTOMATION_ACTIONS: [robot_mode.value]})
    with pytest.raises(HomeAssistantError):
        await _call(hass, action, {**target, **values}, response=True)
    client.execute.assert_awaited_once()
    hass.config_entries.async_update_entry(entry, options={**entry.options, CONF_AUTOMATION_ACTIONS: [action.value]})
    accepted = {key: value for key, value in values.items() if key != "expected"} | {
        "program_ref": "c" * 64, "program_state": "f" * 64, "created": True, "active": True,
    } if creating else {"program_ref": "a" * 64, "program_state": "b" * 64, "deleted": True, "name": existing["description"]}
    client.execute.return_value = accepted
    if challenge:
        client.execute.side_effect = ManagementVerificationRequired(sms=True, operation_accepted=True)
    result = await _call(hass, action, {**target, **values}, response=True)
    assert client.execute.await_args.args[-1] == values
    current = management_catalog(hass, entry.entry_id)["selected"]["routines"]
    assert current["notification_preference"]["value"] is False
    if challenge:
        assert result["outcome"] == "intervention_required" and result["operation_accepted"] is True
        assert current[result_key]["state"] == "unconfirmed"
    else:
        assert result == accepted and current[result_key]["value"] == accepted
    with pytest.raises(HomeAssistantError):
        await _call(hass, action, {**target, **values}, response=True)
    assert client.execute.await_count == 2


async def test_real_coordinator_cleanup_closes_the_owned_routine_runtime(hass, installation, admin):
    entry, _, coordinator, client = installation; grant(coordinator)
    client.execute.return_value = {"items": [], "legal": True}
    await _call(hass, A.LIST_ROUTINES, {"config_entry_id": entry.entry_id}, admin, response=True)
    runtime = coordinator._routine_settings_results
    timer = runtime._timer
    assert timer is not None
    await MyVerisureDataUpdateCoordinator.async_cleanup(coordinator)
    assert timer.cancelled() and runtime._timer is None
    assert runtime.view()["sources"] == {}
