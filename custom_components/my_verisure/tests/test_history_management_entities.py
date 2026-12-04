"""Private history native reads preserve identity, authority and HA privacy.

Generated with ha-integration@aurora-smart-home v1.1.0
https://github.com/tonylofgren/aurora-smart-home
"""

# Imported shared pytest fixtures are intentionally shadowed by test arguments.
# flake8: noqa: F811

import asyncio
from copy import deepcopy
import logging
from unittest.mock import AsyncMock, Mock

import pytest
from homeassistant.auth.const import GROUP_ID_USER
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import Context
from homeassistant.exceptions import HomeAssistantError, Unauthorized
from homeassistant.helpers import device_registry as dr, entity_registry as er, area_registry as ar
from homeassistant.helpers.device_registry import DeviceEntryDisabler
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
from pytest_homeassistant.common import MockConfigEntry

from custom_components.my_verisure.history_management_entities import async_discover_history_reads
from custom_components.my_verisure.coordinator import MyVerisureDataUpdateCoordinator
from custom_components.my_verisure.device import async_setup_device
from custom_components.my_verisure.core.application.key_rename import KeyRenameVerificationRequired
from custom_components.my_verisure.core.application.private_history import InboxPage, inbox_page
from custom_components.my_verisure.core.const import DOMAIN
from custom_components.my_verisure.tests.test_management_services import installation, admin  # noqa: F401
from custom_components.my_verisure.tests.test_history_observations import grant, page


def controls(hass, installation):
    entry, _, _, _ = installation
    entities = []

    def add(new):
        for entity in new: entity.hass = hass
        entities.extend(new)

    async_discover_history_reads(hass, entry, add)
    return entities


async def test_cached_discovery_and_each_source_share_the_existing_installation(hass, installation, admin):
    entry, _, coordinator, client = installation
    entities = controls(hass, installation)
    assert entities == []
    grant(coordinator)
    coordinator.async_update_listeners(); coordinator.async_update_listeners()
    assert {e.source for e in entities} == {"activity", "activity_review", "inbox_ALARM", "inbox_EVENT", "counts", "inbox_review"}
    assert all(e.device_info["identifiers"] == {(DOMAIN, entry.entry_id)} for e in entities)
    client.execute.assert_not_awaited(); coordinator.async_login.assert_not_awaited()
    for entity in entities:
        assert entity.available
        if entity.source in {"inbox_review", "activity_review"}:
            continue
        entity._context = admin
        if entity.source == "activity": client.execute.return_value = page(limit=30)
        elif entity.source == "counts": client.execute.return_value = {"categories": [], "reported_unread": 0}
        else:
            category = entity.source.split("_")[1]
            client.execute.return_value = inbox_page({"category": category, "pages": 1, "notifications": [{"body": "PRIVATE body"}]}, InboxPage.parse({"category": category}), "test")
        await entity.async_press()
        assert "PRIVATE" not in repr(entity.extra_state_attributes)
    counter = next(e for e in entities if e.source == "counts")
    assert counter.extra_state_attributes["reported_unread"] == 0
    assert client.execute.await_count == 4


async def test_activity_link_opens_the_same_private_timeline_without_reading(hass, installation, admin, monkeypatch):
    entry, _, coordinator, client = installation
    stored = coordinator.data["detailed_installation"]["installation"]
    stored["services"].append({"id_service": "506", "active": True, "visible": True})
    entities = controls(hass, installation)
    assert {row.source for row in entities} == {"activity", "activity_review"}
    link = next(row for row in entities if row.source == "activity_review")
    notices = Mock()
    monkeypatch.setattr("custom_components.my_verisure.history_management_entities.async_create", notices)

    link.async_set_context(Context())
    with pytest.raises(HomeAssistantError):
        await link.async_press()
    notices.assert_not_called()

    hass.config.language = "es"
    link.async_set_context(admin)
    assert link.available and link.extra_state_attributes == {}
    await link.async_press()
    assert notices.call_args.args[1] == f"[Abrir la actividad privada](/my-verisure?config_entry_id={entry.entry_id}#inbox-history)"
    assert notices.call_args.kwargs["title"] == "Actividad de Verisure"

    stored["services"][-1]["visible"] = False
    assert not link.available
    with pytest.raises(HomeAssistantError):
        await link.async_press()
    assert notices.call_count == 1
    client.execute.assert_not_awaited()
    coordinator.async_login.assert_not_awaited()


@pytest.mark.parametrize("failure", ["disabled", "registry", "removed", "stale", "role", "permission", "closing", "runtime", "installation", "busy"])
async def test_native_read_denies_current_unavailable_authority(hass, installation, admin, failure):
    entry, _, coordinator, client = installation; grant(coordinator)
    entity = controls(hass, installation)[0]; entity._context = admin
    device = dr.async_get(hass).async_get_device_by_identifier((DOMAIN, entry.entry_id), entry.entry_id)
    if failure == "disabled": hass.config_entries.async_update_entry(entry, options={"management_enabled": False})
    elif failure == "registry": dr.async_get(hass).async_update_device(device.id, disabled_by=DeviceEntryDisabler.USER)
    elif failure == "removed": dr.async_get(hass).async_remove_device(device.id)
    elif failure == "stale": coordinator.last_update_success = False
    elif failure == "role": coordinator.data["detailed_installation"]["installation"]["role"] = "MEMBER"
    elif failure == "permission": coordinator.data["detailed_installation"]["installation"]["services"] = []
    elif failure == "closing": coordinator._closing = True
    elif failure == "runtime": entry.runtime_data = None
    elif failure == "installation": hass.config_entries.async_update_entry(entry, data={"installation_id": "other"})
    else: entity._busy = True
    assert not entity.available
    with pytest.raises(HomeAssistantError): await entity.async_press()
    client.execute.assert_not_awaited()


async def test_native_admin_automation_intervention_and_concurrent_read(hass, installation, admin):
    _, _, coordinator, client = installation; grant(coordinator)
    entity = controls(hass, installation)[0]
    user = await hass.auth.async_create_user("Synthetic reader", group_ids=[GROUP_ID_USER])
    entity._context = Context(user_id=user.id)
    with pytest.raises(Unauthorized): await entity.async_press()
    client.execute.assert_not_awaited()
    entity._context = Context()
    client.execute.return_value = page(limit=30)
    await entity.async_press()
    client.execute.side_effect = KeyRenameVerificationRequired(None)
    with pytest.raises(HomeAssistantError, match="verification"): await entity.async_press()
    entered, release = asyncio.Event(), asyncio.Event()

    async def execute(*args):
        entered.set(); await release.wait(); return page(limit=30)

    client.execute.side_effect = execute; entity._context = admin
    task = asyncio.create_task(entity.async_press())
    try:
        await asyncio.wait_for(entered.wait(), 5)
        assert not entity.available
        with pytest.raises(HomeAssistantError): await entity.async_press()
        release.set(); await task
    finally:
        release.set(); task.cancel(); await asyncio.gather(task, return_exceptions=True)


async def test_real_native_registry_dispatch_keeps_private_bodies_out_of_states(hass, installation, admin, enable_custom_integrations):
    entry, _, coordinator, client = installation; grant(coordinator)
    registry = dr.async_get(hass)
    device = registry.async_get_device_by_identifier((DOMAIN, entry.entry_id), entry.entry_id)
    area = ar.async_get(hass).async_create("Synthetic area")
    registry.async_update_device(device.id, name_by_user="Local installation", area_id=area.id)
    hass.config.components.add(DOMAIN)
    await hass.config_entries.async_forward_entry_setups(entry, ["button"])
    await hass.async_block_till_done()
    client.execute.assert_not_awaited()
    entities = er.async_get(hass)
    button = next(row for row in er.async_entries_for_config_entry(entities, entry.entry_id) if row.unique_id.endswith("_history_read_activity"))
    identity = button.unique_id
    entities.async_update_entity(button.entity_id, name="Local activity read")
    client.execute.return_value = page(limit=30)
    events = []
    unsubscribe = hass.bus.async_listen("call_service", lambda event: events.append(event))
    try:
        await hass.services.async_call("button", "press", {"entity_id": button.entity_id}, context=admin, blocking=True)
        await hass.async_block_till_done()
    finally:
        unsubscribe()
    assert entities.async_get(button.entity_id).unique_id == identity
    assert hass.states.get(button.entity_id).attributes["friendly_name"].endswith("Local activity read")
    assert registry.async_get(device.id).area_id == area.id and registry.async_get(device.id).name_by_user == "Local installation"
    assert "PRIVATE synthetic title" not in repr([state.attributes for state in hass.states.async_all()])
    assert all("PRIVATE" not in repr(event.data) for event in events)
    assert all(event.context.user_id == admin.user_id for event in events)
    assert client.execute.await_count == 1
    assert await hass.config_entries.async_unload_platforms(entry, ["button"])


async def test_two_entries_keep_native_targets_receipts_and_private_content_separate(hass, installation, admin):
    original_entry, _, original, original_client = installation; grant(original)
    first = controls(hass, installation)[0]; first._context = admin
    original_client.execute.return_value = page(limit=30)
    await first.async_press()
    before = deepcopy(original.management_history())
    entry = MockConfigEntry(domain=DOMAIN, state=ConfigEntryState.LOADED, data={"installation_id": "second"}, options={"management_enabled": True})
    entry.add_to_hass(hass)
    coordinator = object.__new__(MyVerisureDataUpdateCoordinator)
    DataUpdateCoordinator.__init__(coordinator, hass, logging.getLogger(__name__), name="history second", config_entry=entry)
    coordinator.config_entry, coordinator.installation_id = entry, "second"
    coordinator.data = deepcopy(original.data)
    coordinator.data["detailed_installation"]["installation"]["numinst"] = "second"
    coordinator.async_login = AsyncMock(return_value=True); coordinator.get_session_hash = Mock(return_value="second-session")
    coordinator._async_ensure_installation_context = AsyncMock(return_value=("SDVFAST", "permissions"))
    coordinator.async_cleanup = AsyncMock(); coordinator.composition_root = Mock()
    client = Mock(execute=AsyncMock(return_value={"categories": [{"category": "EVENT", "unread": 1}], "reported_unread": 1}))
    coordinator.composition_root.get.return_value = client; entry.runtime_data = coordinator
    await async_setup_device(hass, entry)
    second = next(entity for entity in controls(hass, (entry, None, coordinator, client)) if entity.source == "counts")
    second._context = admin
    try:
        await second.async_press()
        assert second.extra_state_attributes["reported_unread"] == 1
        assert original.management_history() == before
        assert "PRIVATE synthetic title" not in repr(coordinator.management_history())
        assert original.management_history()["instance_id"] != coordinator.management_history()["instance_id"]
        assert first.device_info["identifiers"] == {(DOMAIN, original_entry.entry_id)}
        assert second.device_info["identifiers"] == {(DOMAIN, entry.entry_id)}
        assert client.execute.await_args.args[1].installation_id == "second"
        assert client.execute.await_count == original_client.execute.await_count == 1
    finally:
        coordinator._private_history_results.close()
        await coordinator.async_shutdown()
