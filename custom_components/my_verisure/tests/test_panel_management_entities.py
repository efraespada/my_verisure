"""Exercise native delay controls through the same shared HA actions as the panel.

Generated with ha-integration@aurora-smart-home v1.1.0
https://github.com/tonylofgren/aurora-smart-home
"""

# Imported shared pytest fixtures are intentionally shadowed by test arguments.
# flake8: noqa: F811

import asyncio
from unittest.mock import Mock

from homeassistant.auth.const import GROUP_ID_USER
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import Context
from homeassistant.exceptions import HomeAssistantError, Unauthorized
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.helpers.device_registry import DeviceEntryDisabler
import pytest

from custom_components.my_verisure.button import PanelDelayReadButton
from custom_components.my_verisure.core.application.management import ManagementAction as A, ManagementContext
from custom_components.my_verisure.core.const import DOMAIN
from custom_components.my_verisure.panel_management_entities import async_discover_panel_controls
from custom_components.my_verisure.select import PanelDelaySelect
from custom_components.my_verisure.tests.test_management_services import installation, admin, _panel_fixture  # noqa: F401


def controls(hass, installation):
    entry, _, _, _ = installation
    entities = []

    def add(new):
        for entity in new:
            entity.hass = hass
        entities.extend(new)

    async_discover_panel_controls(hass, entry, add, PanelDelayReadButton)
    async_discover_panel_controls(hass, entry, add, PanelDelaySelect)
    return entities


async def read(hass, installation, admin, panel="SDVFAST"):
    entry, _, coordinator, client = installation
    legacy, _ = _panel_fixture(coordinator, client, panel)
    entities = controls(hass, installation)
    button = next(e for e in entities if e.read_control)
    button._context = admin
    await button.async_press()
    return legacy, entities


async def test_discovery_uses_existing_installation_identity_without_provider_queries(hass, installation):
    entry, _, coordinator, client = installation
    _panel_fixture(coordinator, client)
    hass.config_entries.async_update_entry(entry, options={"management_enabled": False})
    entities = controls(hass, installation)
    assert len(entities) == 5 and not any(e.available for e in entities)
    assert all(e.device_info["identifiers"] == {(DOMAIN, entry.entry_id)} for e in entities)
    assert len({e.unique_id for e in entities}) == 5
    assert all(e.current_option is None for e in entities if not e.read_control)
    assert all(e.extra_state_attributes["observation"] == {} for e in entities)
    coordinator.async_update_listeners()
    assert len(entities) == 5
    client.execute.assert_not_awaited()
    coordinator.async_login.assert_not_awaited()


async def test_no_panel_entitlement_discovers_no_controls(hass, installation):
    _, _, _, client = installation
    assert controls(hass, installation) == []
    client.execute.assert_not_awaited()


async def test_read_only_entitlement_has_only_explicit_read_control(hass, installation, admin):
    _, _, coordinator, client = installation
    _panel_fixture(coordinator, client)
    coordinator.data["detailed_installation"]["installation"]["services"][-1]["id_service"] = "403"
    entities = controls(hass, installation)
    assert len(entities) == 1 and entities[0].available
    entities[0]._context = admin
    await entities[0].async_press()
    assert entities[0].extra_state_attributes["observation"]["state"] == "confirmed"
    assert len(entities) == 1


@pytest.mark.parametrize("setting,value", [("entry_time_total", "60"), ("exit_time_total", "90"), ("entry_time_partial", "30"), ("exit_time_partial", "120")])
async def test_legacy_native_edits_send_all_four_fields_and_the_confirmed_baseline(hass, installation, admin, setting, value):
    _, _, coordinator, client = installation
    legacy, entities = await read(hass, installation, admin)
    entity = next(e for e in entities if e.setting == setting)
    assert entity.current_option == str(legacy[setting]) and entity.available
    entity._context = admin
    client.execute.return_value = {**legacy, setting: int(value)}
    await entity.async_select_option(value)
    assert client.execute.await_args.args[-1] == {**legacy, setting: int(value), "expected": legacy}
    assert entity.current_option == value and entity.extra_state_attributes["unit_of_measurement"] == "s"
    assert coordinator.management_panel_settings()["resources"][0]["settings"][setting]["value"] == int(value)


@pytest.mark.parametrize("setting", ["entry_time", "exit_time"])
async def test_partition_discovery_and_edits_keep_target_identity_and_unrelated_observations(hass, installation, admin, setting):
    _, _, coordinator, client = installation
    _, entities = await read(hass, installation, admin, "SDVECU")
    assert len(entities) == 5
    entity = next(e for e in entities if e.setting == setting)
    assert entity.translation_placeholders == {"partition": "Synthetic partition", "mode": "Synthetic mode"}
    assert len({e.unique_id for e in entities}) == 5
    other = coordinator.management_panel_settings()["resources"][1]
    entity._context = admin
    client.execute.return_value = {"partition_id": "P1", "mode_id": "M1", "entry_time": 90 if setting == "entry_time" else 30, "exit_time": 90 if setting == "exit_time" else 60}
    await entity.async_select_option("90")
    assert client.execute.await_args.args[-1] == {"partition_id": "P1", "mode_id": "M1", setting: 90, "expected": {"entry_time": 30, "exit_time": 60}}
    assert entity.current_option == "90"
    assert coordinator.management_panel_settings()["resources"][1] == other


@pytest.mark.parametrize("failure", ["disabled", "registry", "removed", "stale", "role", "closing", "unloaded", "runtime", "installation", "session", "expiry", "busy", "ranges", "unknown", "capability"])
async def test_revoked_or_uncertain_native_times_are_unavailable(hass, installation, admin, failure):
    entry, _, coordinator, client = installation
    _, entities = await read(hass, installation, admin)
    entity = next(e for e in entities if e.setting == "entry_time_total")
    entity._context = admin
    device = dr.async_get(hass).async_get_device_by_identifier((DOMAIN, entry.entry_id), entry.entry_id)
    if failure == "disabled":
        hass.config_entries.async_update_entry(entry, options={"management_enabled": False})
    elif failure == "registry":
        dr.async_get(hass).async_update_device(device.id, disabled_by=DeviceEntryDisabler.USER)
    elif failure == "removed":
        dr.async_get(hass).async_remove_device(device.id)
    elif failure == "stale":
        coordinator.last_update_success = False
    elif failure == "role":
        coordinator.data["detailed_installation"]["installation"]["role"] = "MEMBER"
    elif failure == "closing":
        coordinator._closing = True
    elif failure == "unloaded":
        entry._async_set_state(hass, ConfigEntryState.NOT_LOADED, None)
    elif failure == "runtime":
        entry.runtime_data = None
    elif failure == "installation":
        hass.config_entries.async_update_entry(entry, data={"installation_id": "other"})
    elif failure == "session":
        coordinator.get_session_hash.return_value = "other"
    elif failure == "expiry":
        coordinator._panel_settings_results._state.expire(now=hass.loop.time() + 301)
    elif failure == "busy":
        entity._busy = True
    elif failure == "capability":
        coordinator.data["detailed_installation"]["installation"]["capabilities"] = None
    elif failure == "unknown":
        runtime = coordinator._panel_settings_results
        token = runtime.begin(ManagementContext("test", "SDVFAST", "permissions", {"511": {}}), A.GET_ENTRY_EXIT_DELAYS, {})
        runtime.confirm(token, {"entry_time_total": None, "exit_time_total": 60, "entry_time_partial": 45, "exit_time_partial": 90, "write_options": None})
    else:
        coordinator.data["detailed_installation"]["installation"]["services"][-1]["generic_config"] = {"attributes": [{"key": "entry", "value": "45"}]}
    assert not entity.available
    with pytest.raises(HomeAssistantError):
        await entity.async_select_option("60")
    assert client.execute.await_count == 1


@pytest.mark.parametrize("option", [True, None, 60, "030", "9999", "PRIVATE"])
async def test_invalid_options_are_rejected_without_provider_access(hass, installation, admin, option):
    _, _, _, client = installation
    _, entities = await read(hass, installation, admin)
    entity = next(e for e in entities if e.setting == "entry_time_total")
    entity._context = admin
    with pytest.raises(HomeAssistantError):
        await entity.async_select_option(option)
    assert client.execute.await_count == 1


async def test_native_select_keeps_automation_opt_in_and_admin_requirements(hass, installation, admin):
    _, _, _, client = installation
    _, entities = await read(hass, installation, admin)
    entity = next(e for e in entities if e.setting == "entry_time_total")
    entity._context = Context()
    with pytest.raises(HomeAssistantError):
        await entity.async_select_option("60")
    member = await hass.auth.async_create_user("Member", group_ids=[GROUP_ID_USER])
    entity._context = Context(user_id=member.id)
    with pytest.raises(Unauthorized):
        await entity.async_select_option("60")
    assert client.execute.await_count == 1


async def test_duplicate_native_reads_fail_and_pending_selects_never_show_desired_values(hass, installation, admin):
    _, _, coordinator, client = installation
    _, entities = await read(hass, installation, admin)
    button = next(e for e in entities if e.read_control)
    entered, release = asyncio.Event(), asyncio.Event()
    response = client.execute.return_value

    async def execute(*args):
        entered.set()
        await release.wait()
        return response

    client.execute.side_effect = execute
    task = asyncio.create_task(button.async_press())
    try:
        await asyncio.wait_for(entered.wait(), 5)
        assert not button.available
        assert all(e.current_option is None and not e.available for e in entities if not e.read_control)
        with pytest.raises(HomeAssistantError):
            await button.async_press()
        release.set()
        await task
        assert all(e.available for e in entities)
    finally:
        release.set()
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)
    assert coordinator.management_panel_settings()["read"]["state"] == "confirmed"


async def test_boundary_expiry_during_select_preparation_fails_without_writing(hass, installation, admin):
    _, _, _, client = installation
    _, entities = await read(hass, installation, admin)
    entity = next(e for e in entities if e.setting == "entry_time_total")
    baseline = entity._baseline()
    entity._baseline = Mock(side_effect=[baseline, None])
    with pytest.raises(HomeAssistantError, match="again"):
        await entity.async_select_option("60")
    assert client.execute.await_count == 1


async def test_real_native_select_dispatch_identity_customization_and_unload(hass, installation, admin, enable_custom_integrations):
    entry, _, coordinator, client = installation
    legacy, _ = _panel_fixture(coordinator, client)
    hass.config.components.add(DOMAIN)
    await hass.config_entries.async_forward_entry_setups(entry, ["select", "button"])
    await hass.async_block_till_done()
    assert len(hass.states.async_all("select")) == 4
    assert all(s.state == "unavailable" for s in hass.states.async_all("select"))
    button = next(s for s in hass.states.async_all("button") if s.attributes["friendly_name"].endswith("panel times"))
    await hass.services.async_call("button", "press", {"entity_id": button.entity_id}, context=admin, blocking=True)
    await hass.async_block_till_done()
    select = next(s for s in hass.states.async_all("select") if s.attributes["friendly_name"].endswith("Total entry delay"))
    assert select.state == "30" and "60" in select.attributes["options"]
    registry = er.async_get(hass)
    original = registry.async_get(select.entity_id)
    registry.async_update_entity(select.entity_id, name="Local time control")
    client.execute.return_value = {**legacy, "entry_time_total": 60}
    await hass.services.async_call("select", "select_option", {"entity_id": select.entity_id, "option": "60"}, context=admin, blocking=True)
    await hass.async_block_till_done()
    assert hass.states.get(select.entity_id).state == "60"
    assert registry.async_get(select.entity_id).unique_id == original.unique_id
    assert hass.states.get(select.entity_id).attributes["friendly_name"].endswith("Local time control")
    assert client.execute.await_count == 2
    assert await hass.config_entries.async_unload_platforms(entry, ["select", "button"])
    await hass.async_block_till_done()
    assert hass.states.get(select.entity_id).state == "unavailable"


async def test_real_partition_names_follow_resource_labels_without_changing_user_names(hass, installation, admin, enable_custom_integrations):
    entry, _, coordinator, client = installation
    _, response = _panel_fixture(coordinator, client, "SDVECU")
    hass.config.components.add(DOMAIN)
    await hass.config_entries.async_forward_entry_setups(entry, ["select", "button"])
    await hass.async_block_till_done()
    assert hass.states.async_all("select") == []
    button = next(s for s in hass.states.async_all("button") if s.attributes["friendly_name"].endswith("panel times"))
    await hass.services.async_call("button", "press", {"entity_id": button.entity_id}, context=admin, blocking=True)
    await hass.async_block_till_done()
    states = hass.states.async_all("select")
    assert len(states) == 4
    selected = next(s for s in states if "Synthetic mode entry" in s.attributes["friendly_name"])
    custom = next(s for s in states if "Synthetic mode exit" in s.attributes["friendly_name"])
    registry = er.async_get(hass)
    identity = registry.async_get(selected.entity_id).unique_id
    registry.async_update_entity(custom.entity_id, name="Local partition time")
    response["partitions"][0]["name"] = "Updated partition"
    response["partitions"][0]["modes"][0]["label"] = "Updated mode"
    client.execute.return_value = response
    await hass.services.async_call("button", "press", {"entity_id": button.entity_id}, context=admin, blocking=True)
    await hass.async_block_till_done()
    assert "Updated partition · Updated mode entry" in hass.states.get(selected.entity_id).attributes["friendly_name"]
    assert registry.async_get(selected.entity_id).unique_id == identity
    assert hass.states.get(custom.entity_id).attributes["friendly_name"].endswith("Local partition time")
    assert await hass.config_entries.async_unload_platforms(entry, ["select", "button"])
