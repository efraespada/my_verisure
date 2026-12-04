"""Verify native controls use the same scoped services and observations as the panel.

Generated with ha-integration@aurora-smart-home v1.1.0
https://github.com/tonylofgren/aurora-smart-home
"""

# Imported shared pytest fixtures are intentionally shadowed by test arguments.
# flake8: noqa: F811

from copy import deepcopy

from homeassistant.core import Context
from homeassistant.exceptions import HomeAssistantError, Unauthorized
from homeassistant.auth.const import GROUP_ID_USER
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.device_registry import DeviceEntryDisabler
import pytest

from custom_components.my_verisure.management_entities import async_discover_controls
from custom_components.my_verisure.text import DeviceAliasText
from custom_components.my_verisure.switch import DeviceSettingSwitch
from custom_components.my_verisure.button import DeviceProgramButton
from custom_components.my_verisure.tests.test_management_services import installation, admin  # noqa: F401


def controls(hass, installation):
    entry, _, coordinator, _ = installation
    entities = []
    async_discover_controls(hass, entry, entities.extend, DeviceAliasText)
    async_discover_controls(hass, entry, entities.extend, DeviceSettingSwitch)
    async_discover_controls(hass, entry, entities.extend, DeviceProgramButton)
    for entity in entities:
        entity.hass = hass
    return entities


async def test_controls_share_identity_and_confirmed_false_states(hass, installation, admin):
    entry, device_id, coordinator, client = installation
    entities = controls(hass, installation)
    assert len(entities) == 5
    assert {e.setting for e in entities} == {"alias", "partial_day", "partial_night", "chime", "read_program"}
    assert len({e.unique_id for e in entities}) == 5
    reference = next(v for d, v in dr.async_get(hass).async_get(device_id).identifiers if d == "my_verisure")
    assert all(e.device_info["identifiers"] == {("my_verisure", reference)} for e in entities)
    alias = next(e for e in entities if e.setting == "alias")
    day = next(e for e in entities if e.setting == "partial_day")
    read = next(e for e in entities if e.setting == "read_program")
    assert day.is_on is None
    client.execute.return_value = {"partial_day": False, "partial_night": True, "total": True}
    read._context = admin
    await read.async_press()
    assert day.is_on is False
    assert day.extra_state_attributes["observation"]["source"] == "device_program"
    assert read.extra_state_attributes["settings"]["partial_day"]["value"] is False
    assert set(read.extra_state_attributes["settings"]) == {"partial_day", "partial_night", "total"}
    client.execute.return_value = {"alias": "Demo"}
    alias._context = admin
    await alias.async_set_value("Demo")
    assert alias.native_value == "Demo"
    assert "alias" not in read.extra_state_attributes["settings"]
    assert day.is_on is False
    assert coordinator.management_device_settings(reference)["alias"]["value"] == "Demo"
    assert all(e.available for e in entities)


@pytest.mark.parametrize("setting,method,result,args", [
    ("partial_day", "async_turn_on", {"partial_day": True, "partial_night": False, "total": True}, {"partial_day": True}),
    ("partial_night", "async_turn_off", {"partial_day": True, "partial_night": False, "total": True}, {"partial_night": False}),
    ("chime", "async_turn_off", {"enabled": False}, {"enabled": False}),
])
async def test_native_switches_forward_exact_fields_and_context(hass, installation, admin, setting, method, result, args):
    _, device_id, _, client = installation
    entity = next(e for e in controls(hass, installation) if e.setting == setting)
    entity._context = admin
    client.execute.return_value = result
    await getattr(entity, method)()
    assert client.execute.call_args.args[-1] == args
    assert entity.is_on is result["enabled" if setting == "chime" else setting]


async def test_automation_and_non_admin_keep_existing_admission(hass, installation, admin):
    _, _, _, client = installation
    entity = next(e for e in controls(hass, installation) if e.setting == "alias")
    entity._context = Context()
    with pytest.raises(HomeAssistantError):
        await entity.async_set_value("Demo")
    user = await hass.auth.async_create_user("Member", group_ids=[GROUP_ID_USER])
    entity._context = Context(user_id=user.id)
    with pytest.raises(Unauthorized):
        await entity.async_set_value("Demo")
    client.execute.assert_not_awaited()


@pytest.mark.parametrize("failure", ["disabled", "registry", "removed", "stale", "role", "closing"])
async def test_revoked_controls_cannot_execute(hass, installation, admin, failure):
    entry, device_id, coordinator, client = installation
    entity = next(e for e in controls(hass, installation) if e.setting == "alias")
    entity._context = admin
    if failure == "disabled":
        hass.config_entries.async_update_entry(entry, options={"management_enabled": False})
    elif failure == "registry":
        dr.async_get(hass).async_update_device(device_id, disabled_by=DeviceEntryDisabler.USER)
    elif failure == "removed":
        dr.async_get(hass).async_remove_device(device_id)
    elif failure == "stale":
        coordinator.last_update_success = False
    elif failure == "role":
        coordinator.data["detailed_installation"]["installation"]["role"] = "MEMBER"
    else:
        coordinator._closing = True
    assert not entity.available
    with pytest.raises(HomeAssistantError):
        await entity.async_set_value("Demo")
    client.execute.assert_not_awaited()


async def test_discovery_works_while_disabled_and_adds_new_devices_once(hass, installation):
    entry, _, coordinator, client = installation
    hass.config_entries.async_update_entry(entry, options={"management_enabled": False})
    entities = controls(hass, installation)
    assert len(entities) == 5 and not any(e.available for e in entities)
    coordinator.async_update_listeners()
    assert len(entities) == 5
    row = deepcopy(coordinator.data["detailed_installation"]["installation"]["devices"][0])
    row.update(id="second", code="07")
    coordinator.data["detailed_installation"]["installation"]["devices"].append(row)
    coordinator.async_update_listeners()
    assert len(entities) == 10
    assert len({e.unique_id for e in entities}) == 10
    client.execute.assert_not_awaited()
    coordinator.async_login.assert_not_awaited()


async def test_alias_pending_failure_does_not_restore_snapshot_as_current(hass, installation, admin):
    _, _, coordinator, client = installation
    entity = next(e for e in controls(hass, installation) if e.setting == "alias")
    entity._context = admin
    coordinator.data["detailed_installation"]["installation"]["devices"][0]["name"] = "Before"
    assert entity.native_value == "Before"
    client.execute.side_effect = HomeAssistantError("synthetic failure")
    with pytest.raises(HomeAssistantError):
        await entity.async_set_value("Demo")
    assert entity.native_value is None
    assert entity.extra_state_attributes["observation"]["state"] == "unconfirmed"


@pytest.mark.parametrize("value", ["Longer than eleven", "Café", "", "   "])
async def test_legacy_invalid_alias_cannot_break_native_state_publication(hass, installation, value):
    _, _, coordinator, _ = installation
    entity = next(e for e in controls(hass, installation) if e.setting == "alias")
    coordinator.data["detailed_installation"]["installation"]["devices"][0]["name"] = value
    assert entity.native_value is None
    assert entity.state is None


async def test_real_native_platform_service_preserves_admin_context_and_unloads(hass, installation, admin, enable_custom_integrations):
    entry, device_id, coordinator, client = installation
    hass.config.components.add("my_verisure")
    await hass.config_entries.async_forward_entry_setups(entry, ["text", "switch", "button"])
    await hass.async_block_till_done()
    text = next(state for state in hass.states.async_all("text"))
    switch = next(state for state in hass.states.async_all("switch") if state.attributes["friendly_name"].endswith("day mode"))
    assert switch.state == "unknown"
    client.execute.return_value = {"alias": "Demo"}
    await hass.services.async_call("text", "set_value", {"entity_id": text.entity_id, "value": "Demo"}, context=admin, blocking=True)
    await hass.async_block_till_done()
    assert hass.states.get(text.entity_id).state == "Demo"
    assert client.execute.await_count == 1
    child = Context(user_id=admin.user_id, parent_id=admin.id)
    with pytest.raises(HomeAssistantError):
        await hass.services.async_call("text", "set_value", {"entity_id": text.entity_id, "value": "Demo2"}, context=child, blocking=True)
    assert client.execute.await_count == 1
    hass.config_entries.async_update_entry(entry, options={"management_enabled": True, "automation_actions": ["rename_device"]})
    client.execute.return_value = {"alias": "Demo2"}
    await hass.services.async_call("text", "set_value", {"entity_id": text.entity_id, "value": "Demo2"}, context=child, blocking=True)
    await hass.async_block_till_done()
    assert hass.states.get(text.entity_id).state == "Demo2"
    assert client.execute.await_count == 2
    assert await hass.config_entries.async_unload_platforms(entry, ["text", "switch", "button"])
    await hass.async_block_till_done()
    assert hass.states.get(text.entity_id).state == "unavailable"
    assert hass.states.get(text.entity_id).attributes["restored"] is True
