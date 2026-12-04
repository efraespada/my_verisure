"""Installation controls use shared routine permissions, contexts and receipts.

Generated with ha-integration@aurora-smart-home v1.1.0
https://github.com/tonylofgren/aurora-smart-home
"""

# Imported shared pytest fixtures are intentionally shadowed by test arguments.
# flake8: noqa: F811

import asyncio
from copy import deepcopy
import logging
from unittest.mock import Mock, AsyncMock

import pytest
from homeassistant.auth.const import GROUP_ID_USER
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import Context
from homeassistant.exceptions import HomeAssistantError, Unauthorized
from homeassistant.helpers import device_registry as dr, entity_registry as er, area_registry as ar
from homeassistant.helpers.device_registry import DeviceEntryDisabler
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
from pytest_homeassistant.common import MockConfigEntry

from custom_components.my_verisure.button import RoutineReadButton
from custom_components.my_verisure.coordinator import MyVerisureDataUpdateCoordinator
from custom_components.my_verisure.device import async_setup_device
from custom_components.my_verisure.switch import RoutineNotificationSwitch
from custom_components.my_verisure.routine_management_entities import (
    ConectameEditorButton, LegacyProgramEditorButton, SmartRoutineEditorButton, async_discover_routine_controls,
)
from custom_components.my_verisure.core.application.key_rename import KeyRenameVerificationRequired
from custom_components.my_verisure.core.application.management import ManagementAction as A
from custom_components.my_verisure.core.const import CONF_AUTOMATION_ACTIONS, DOMAIN
from custom_components.my_verisure.tests.test_management_services import installation, admin  # noqa: F401
from custom_components.my_verisure.tests.test_routine_observations import grant


def controls(hass, installation):
    entry, _, _, _ = installation
    entities = []

    def add(new):
        for entity in new:
            entity.hass = hass
        entities.extend(new)

    async_discover_routine_controls(hass, entry, add, RoutineReadButton)
    async_discover_routine_controls(hass, entry, add, RoutineNotificationSwitch)
    return entities


async def read(hass, installation, admin):
    entry, _, coordinator, client = installation; grant(coordinator)
    entities = controls(hass, installation)
    button = next(e for e in entities if e.read_control and e.source == "legacy")
    client.execute.return_value = {"items": [{"description": "PRIVATE_SCHEDULE"}], "legal": True, "notify_only_failures": False}
    button._context = admin
    await button.async_press()
    return next(e for e in entities if not e.read_control), entities


async def test_discovery_uses_the_same_installation_and_never_fetches(hass, installation):
    entry, _, coordinator, client = installation; grant(coordinator)
    coordinator.data["detailed_installation"]["installation"]["services"].extend([
        {"id_service": code, "active": True, "visible": True} for code in ("519", "524")
    ])
    hass.config_entries.async_update_entry(entry, options={"management_enabled": False})
    entities = controls(hass, installation)
    assert len(entities) == 5 and len({e.unique_id for e in entities}) == 5
    assert all(e.device_info["identifiers"] == {(DOMAIN, entry.entry_id)} for e in entities)
    assert not any(e.available for e in entities)
    assert next(e for e in entities if not e.read_control).is_on is None
    coordinator.async_update_listeners()
    assert len(entities) == 5
    client.execute.assert_not_awaited(); coordinator.async_login.assert_not_awaited()


async def test_no_routine_entitlement_creates_no_controls(hass, installation):
    assert controls(hass, installation) == []


@pytest.mark.parametrize("factory,language,label,anchor", [
    (ConectameEditorButton, "es", "Gestionar avisos de Conéctame", "conectame-reminders"),
    (ConectameEditorButton, "en", "Manage Conéctame reminders", "conectame-reminders"),
    (SmartRoutineEditorButton, "es", "Revisar Smart Routines", "routine-smart"),
    (SmartRoutineEditorButton, "en", "Review Smart Routines", "routine-smart"),
    (LegacyProgramEditorButton, "es", "Gestionar programas semanales", "routine-legacy"),
    (LegacyProgramEditorButton, "en", "Manage weekly programs", "routine-legacy"),
])
async def test_native_routine_editor_opens_current_installation_and_requires_admin(
    hass, installation, admin, monkeypatch, factory, language, label, anchor,
):
    entry, _, coordinator, client = installation
    buttons = []
    async_discover_routine_controls(hass, entry, buttons.extend, factory)
    assert not buttons
    grant(coordinator)
    coordinator.async_update_listeners()
    coordinator.async_update_listeners()
    [button] = buttons
    button.hass = hass
    assert button.device_info["identifiers"] == {(DOMAIN, entry.entry_id)}
    assert button.available and button.extra_state_attributes == {}
    notify = Mock()
    monkeypatch.setattr("custom_components.my_verisure.routine_management_entities.async_create", notify)
    hass.config.language = language
    readonly = await hass.auth.async_create_user("Fixture", group_ids=[GROUP_ID_USER])
    for rejected in (None, Context(), Context(user_id=readonly.id), Context(user_id=admin.user_id, parent_id="workflow")):
        button._context = rejected
        with pytest.raises(HomeAssistantError):
            await button.async_press()
    notify.assert_not_called()
    button._context = admin
    await button.async_press()
    assert notify.call_args.args[1] == f"[{label}](/my-verisure?config_entry_id={entry.entry_id}#{anchor})"
    assert notify.call_args.kwargs["title"] == label
    coordinator.data["detailed_installation"]["installation"]["role"] = "MEMBER"
    assert not button.available
    with pytest.raises(HomeAssistantError):
        await button.async_press()
    client.execute.assert_not_awaited()


async def test_new_source_is_added_once_and_each_read_uses_its_explicit_family(hass, installation, admin):
    _, _, coordinator, client = installation; grant(coordinator)
    entities = controls(hass, installation)
    assert len(entities) == 4
    coordinator.data["detailed_installation"]["installation"]["services"].extend([
        {"id_service": code, "active": True, "visible": True} for code in ("519", "524")
    ])
    coordinator.async_update_listeners(); coordinator.async_update_listeners()
    assert len(entities) == 5
    client.execute.assert_not_awaited()
    client.execute.return_value = {"items": []}
    for entity in entities:
        if entity.read_control:
            entity._context = admin
            await entity.async_press()
            assert client.execute.await_args.args[-1] == {"variant": entity.source}
    assert client.execute.await_count == 4


async def test_two_installations_have_distinct_controls_receipts_and_provider_targets(hass, installation, admin):
    first, _ = await read(hass, installation, admin)
    entry, _, original, original_client = installation
    other = MockConfigEntry(domain=DOMAIN, state=ConfigEntryState.LOADED, data={"installation_id": "second"}, options={"management_enabled": True})
    other.add_to_hass(hass)
    coordinator = object.__new__(MyVerisureDataUpdateCoordinator)
    DataUpdateCoordinator.__init__(coordinator, hass, logging.getLogger(__name__), name="routine second", config_entry=other)
    coordinator.config_entry, coordinator.installation_id = other, "second"
    coordinator.data = deepcopy(original.data)
    coordinator.data["detailed_installation"]["installation"]["numinst"] = "second"
    coordinator.async_login = AsyncMock(return_value=True)
    coordinator.get_session_hash = Mock(return_value="second-session")
    coordinator._async_ensure_installation_context = AsyncMock(return_value=("SDVFAST", "permissions"))
    coordinator.async_cleanup = AsyncMock()
    coordinator.composition_root = Mock()
    client = Mock(execute=AsyncMock(return_value={"items": [], "notify_only_failures": True}))
    coordinator.composition_root.get.return_value = client
    other.runtime_data = coordinator
    await async_setup_device(hass, other)
    entities = controls(hass, (other, None, coordinator, client))
    button = next(e for e in entities if e.read_control and e.source == "legacy")
    button._context = admin
    try:
        await button.async_press()
        second = next(e for e in entities if not e.read_control)
        assert first.is_on is False and second.is_on is True
        assert first.unique_id != second.unique_id
        assert first.device_info["identifiers"] == {(DOMAIN, entry.entry_id)}
        assert second.device_info["identifiers"] == {(DOMAIN, other.entry_id)}
        assert client.execute.await_args.args[1].installation_id == "second"
        assert original_client.execute.await_count == client.execute.await_count == 1
    finally:
        coordinator._routine_settings_results.close()
        await coordinator.async_shutdown()


@pytest.mark.parametrize("desired", [True, False])
async def test_native_preference_forwards_exact_baseline_and_original_context(hass, installation, admin, desired):
    entity, entities = await read(hass, installation, admin)
    assert entity.is_on is False and entity.available
    assert all("PRIVATE_SCHEDULE" not in repr(e.extra_state_attributes) for e in entities)
    entry, _, _, client = installation
    seen = []
    unsubscribe = hass.bus.async_listen("call_service", lambda event: seen.append(event))
    client.execute.return_value = {"notify_only_failures": desired, "changed": desired}
    entity._context = admin
    try:
        await (entity.async_turn_on() if desired else entity.async_turn_off())
        await hass.async_block_till_done()
    finally:
        unsubscribe()
    assert entity.is_on is desired
    assert client.execute.await_args.args[-1] == {"only_failures": desired, "expected": False}
    call = next(e for e in seen if e.data.get("service") == A.SET_ROUTINE_NOTIFICATIONS.value)
    assert call.context == admin and call.data["service_data"]["config_entry_id"] == entry.entry_id


@pytest.mark.parametrize("failure", ["disabled", "registry", "removed", "stale", "role", "closing", "unloaded", "runtime", "installation", "session", "expiry", "busy", "capability"])
async def test_revoked_or_unknown_native_preference_cannot_dispatch(hass, installation, admin, failure):
    entity, _ = await read(hass, installation, admin)
    entry, _, coordinator, client = installation
    client.execute.reset_mock()
    device = dr.async_get(hass).async_get_device_by_identifier((DOMAIN, entry.entry_id), entry.entry_id)
    if failure == "disabled": hass.config_entries.async_update_entry(entry, options={"management_enabled": False})
    elif failure == "registry": dr.async_get(hass).async_update_device(device.id, disabled_by=DeviceEntryDisabler.USER)
    elif failure == "removed": dr.async_get(hass).async_remove_device(device.id)
    elif failure == "stale": coordinator.last_update_success = False
    elif failure == "role": coordinator.data["detailed_installation"]["installation"]["role"] = "MEMBER"
    elif failure == "closing": coordinator._closing = True
    elif failure == "unloaded": entry._async_set_state(hass, ConfigEntryState.NOT_LOADED, None)
    elif failure == "runtime": entry.runtime_data = None
    elif failure == "installation": hass.config_entries.async_update_entry(entry, data={"installation_id": "other"})
    elif failure == "session": coordinator.get_session_hash.return_value = "other"
    elif failure == "expiry": coordinator._routine_settings_results._state.expire(now=hass.loop.time() + 301)
    elif failure == "busy": entity._busy = True
    else: coordinator.data["detailed_installation"]["installation"]["capabilities"] = None
    assert not entity.available
    with pytest.raises(HomeAssistantError):
        await entity.async_turn_on()
    client.execute.assert_not_awaited()


async def test_native_non_admin_and_automation_keep_shared_admission_and_intervention(hass, installation, admin):
    entity, _ = await read(hass, installation, admin)
    entry, _, _, client = installation; client.execute.reset_mock()
    user = await hass.auth.async_create_user("Synthetic reader", group_ids=[GROUP_ID_USER])
    entity._context = Context(user_id=user.id)
    with pytest.raises(Unauthorized): await entity.async_turn_on()
    entity._context = Context()
    with pytest.raises(HomeAssistantError): await entity.async_turn_on()
    client.execute.assert_not_awaited()
    hass.config_entries.async_update_entry(entry, options={**entry.options, CONF_AUTOMATION_ACTIONS: [A.SET_ROUTINE_NOTIFICATIONS.value]})
    client.execute.side_effect = KeyRenameVerificationRequired(Mock())
    with pytest.raises(HomeAssistantError, match="verification"):
        await entity.async_turn_on()
    client.execute.assert_awaited_once()
    assert entity.is_on is None


async def test_pending_duplicate_and_failed_native_write_do_not_optimistically_change_value(hass, installation, admin):
    entity, _ = await read(hass, installation, admin)
    _, _, _, client = installation
    entered, release = asyncio.Event(), asyncio.Event()

    async def execute(*args):
        entered.set(); await release.wait()
        return {"notify_only_failures": False, "changed": True}

    client.execute.side_effect = execute; entity._context = admin
    task = asyncio.create_task(entity.async_turn_on())
    try:
        await asyncio.wait_for(entered.wait(), 5)
        assert entity.is_on is None and not entity.available
        with pytest.raises(HomeAssistantError): await entity.async_turn_on()
        release.set()
        with pytest.raises(HomeAssistantError): await task
        assert entity.is_on is None and not entity.available
    finally:
        release.set(); task.cancel(); await asyncio.gather(task, return_exceptions=True)


async def test_real_native_dispatch_keeps_registry_customization_and_excludes_schedule_data(hass, installation, admin, enable_custom_integrations):
    entry, _, coordinator, client = installation; grant(coordinator)
    device_registry = dr.async_get(hass)
    device = device_registry.async_get_device_by_identifier((DOMAIN, entry.entry_id), entry.entry_id)
    area = ar.async_get(hass).async_create("Synthetic area")
    device_registry.async_update_device(device.id, name_by_user="Local installation", area_id=area.id)
    hass.config.components.add(DOMAIN)
    await hass.config_entries.async_forward_entry_setups(entry, ["button", "switch"])
    await hass.async_block_till_done()
    client.execute.assert_not_awaited()
    registry = er.async_get(hass)
    switch = next(row for row in er.async_entries_for_config_entry(registry, entry.entry_id) if row.unique_id.endswith("_routine_notifications"))
    button = next(row for row in er.async_entries_for_config_entry(registry, entry.entry_id) if row.unique_id.endswith("_routine_read_legacy"))
    editor = next(row for row in er.async_entries_for_config_entry(registry, entry.entry_id)
                  if row.unique_id.endswith("_open_conectame_editor"))
    assert hass.states.get(editor.entity_id).state != "unavailable"
    program_editor = next(row for row in er.async_entries_for_config_entry(registry, entry.entry_id)
                          if row.unique_id.endswith("_open_legacy_program_editor"))
    assert hass.states.get(program_editor.entity_id).state != "unavailable"
    identity = switch.unique_id
    assert hass.states.get(switch.entity_id).state == "unavailable"
    registry.async_update_entity(switch.entity_id, name="Local preference")
    client.execute.return_value = {"items": [{"description": "PRIVATE_SCHEDULE"}], "legal": True, "notify_only_failures": False}
    await hass.services.async_call("button", "press", {"entity_id": button.entity_id}, context=admin, blocking=True)
    await hass.async_block_till_done()
    assert hass.states.get(switch.entity_id).state == "off"
    client.execute.return_value = {"notify_only_failures": True, "changed": True}
    await hass.services.async_call("switch", "turn_on", {"entity_id": switch.entity_id}, context=admin, blocking=True)
    await hass.async_block_till_done()
    assert hass.states.get(switch.entity_id).state == "on"
    assert registry.async_get(switch.entity_id).unique_id == identity
    assert hass.states.get(switch.entity_id).attributes["friendly_name"].endswith("Local preference")
    assert device_registry.async_get(device.id).area_id == area.id
    assert device_registry.async_get(device.id).name_by_user == "Local installation"
    assert "PRIVATE_SCHEDULE" not in repr([state.attributes for state in hass.states.async_all()])
    assert client.execute.await_count == 2
    assert await hass.config_entries.async_unload_platforms(entry, ["button", "switch"])
    await hass.async_block_till_done()
    assert hass.states.get(switch.entity_id).state == "unavailable"
