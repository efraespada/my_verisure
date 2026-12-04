"""Exercise the local management catalog through HA's authenticated WebSocket.

Generated with ha-integration@aurora-smart-home v1.1.0
https://github.com/tonylofgren/aurora-smart-home
"""

from unittest.mock import AsyncMock
from copy import deepcopy
import logging

from homeassistant.auth.const import GROUP_ID_USER
from homeassistant.config_entries import ConfigEntryState
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.device_registry import DeviceEntryDisabler
from homeassistant.setup import async_setup_component
from pytest_homeassistant.common import MockConfigEntry
import pytest

from custom_components.my_verisure.coordinator import MyVerisureDataUpdateCoordinator
from custom_components.my_verisure.core.application.device_inventory import physical_inventory, physical_reference
from custom_components.my_verisure.core.const import DOMAIN
from custom_components.my_verisure.integration import async_setup
from custom_components.my_verisure.management_websocket import management_catalog


@pytest.fixture
async def catalog_entry(hass):
    entry = MockConfigEntry(domain=DOMAIN, title="Synthetic installation", state=ConfigEntryState.LOADED,
                            data={"installation_id": "test"}, options={"management_enabled": True})
    entry.add_to_hass(hass)
    coordinator = object.__new__(MyVerisureDataUpdateCoordinator)
    coordinator.hass = hass
    coordinator.config_entry = entry
    coordinator.installation_id = "test"
    coordinator.last_update_success = True
    coordinator.async_login = AsyncMock()
    coordinator.async_cleanup = AsyncMock()
    coordinator.data = {"detailed_installation": {"installation": {
        "numinst": "test", "panel": "SDVFAST", "capabilities": "PRIVATE_CAPS", "role": "OWNER",
        "services": [{"id_service": "508", "active": True, "visible": True}],
        "devices": [{"type": "MG", "id_service": "1", "id": "PRIVATE_ID", "name": "Example", "code": "06", "is_active": True}],
    }}}
    entry.runtime_data = coordinator
    record = physical_inventory(coordinator.data, "test")[0]
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=entry.entry_id,
        identifiers={(DOMAIN, physical_reference(entry.entry_id, "test", record))},
        name="Example", manufacturer="Verisure",
    )
    assert await async_setup_component(hass, "http", {})
    await async_setup(hass, {})
    yield entry, coordinator, device
    entry.runtime_data = None
    entry._async_set_state(hass, ConfigEntryState.NOT_LOADED, None)


async def request(client, **values):
    await client.send_json_auto_id({"type": "my_verisure/management/catalog", **values})
    return await client.receive_json()


async def test_catalog_lists_local_entries_without_implicit_selection(hass, hass_ws_client, catalog_entry):
    entry, coordinator, _ = catalog_entry
    client = await hass_ws_client(hass)
    response = await request(client)
    assert response["success"]
    assert response["result"] == {"entries": [{"entry_id": entry.entry_id, "title": "Synthetic installation", "ready": True,
                                               "credential_recovery": False}], "selected": None}
    coordinator.async_login.assert_not_awaited()


async def test_selected_catalog_resolves_only_scoped_ha_devices(hass, hass_ws_client, catalog_entry):
    entry, coordinator, device = catalog_entry
    client = await hass_ws_client(hass)
    response = await request(client, config_entry_id=entry.entry_id)
    assert response["success"]
    selected = response["result"]["selected"]
    assert selected["entry_id"] == entry.entry_id
    assert selected["reason"] is None
    assert selected["devices"][0]["device_id"] == device.id
    assert "rename_device" in selected["devices"][0]["actions"]
    assert all(value not in repr(response) for value in ("PRIVATE_ID", "PRIVATE_CAPS", '"code"'))
    coordinator.async_login.assert_not_awaited()


async def test_non_admin_cannot_retrieve_even_cached_inventory(hass, hass_ws_client, catalog_entry):
    entry, coordinator, _ = catalog_entry
    user = await hass.auth.async_create_user("Member", group_ids=[GROUP_ID_USER])
    assert not user.is_admin
    refresh = await hass.auth.async_create_refresh_token(user, client_id="https://example.test")
    token = hass.auth.async_create_access_token(refresh)
    client = await hass_ws_client(hass, access_token=token)
    response = await request(client, config_entry_id=entry.entry_id)
    assert response["success"] is False
    assert response["error"]["code"] == "unauthorized"
    assert "Synthetic" not in repr(response)
    coordinator.async_login.assert_not_awaited()


@pytest.mark.parametrize("values", [{"config_entry_id": ""}, {"config_entry_id": False}, {"config_entry_id": None}, {"config_entry_id": ["PRIVATE_SELECTION"]}, {"config_entry_id": "x" * 129}, {"origin": "interactive"}, {"code": "123456"}])
async def test_catalog_schema_has_no_secret_or_caller_override(hass, hass_ws_client, catalog_entry, values, caplog):
    _, coordinator, _ = catalog_entry
    client = await hass_ws_client(hass)
    response = await request(client, **values)
    assert response["success"] is False
    assert response["error"]["code"] == "invalid_format"
    assert "123456" not in repr(response)
    assert "PRIVATE_SELECTION" not in repr(response)
    # HA logs incoming WS bodies at DEBUG before dispatch, outside this adapter.
    # The catalog must neither log them itself nor cause HA to echo them as errors.
    relevant = [record.getMessage() for record in caplog.records if (
        record.levelno >= logging.WARNING or record.name.startswith("custom_components.my_verisure")
    )]
    assert all("123456" not in message and "PRIVATE_SELECTION" not in message for message in relevant)
    coordinator.async_login.assert_not_awaited()


@pytest.mark.parametrize("failure", ["missing", "foreign", "unloaded", "runtime", "closing", "wrong_entry", "wrong_installation", "missing_installation", "empty_installation", "non_string_installation"])
async def test_bad_selection_never_falls_back_to_another_installation(hass, hass_ws_client, catalog_entry, failure):
    entry, coordinator, _ = catalog_entry
    target = entry.entry_id
    if failure == "missing":
        target = "unknown"
    elif failure == "foreign":
        other = MockConfigEntry(domain="other", state=ConfigEntryState.LOADED)
        other.add_to_hass(hass)
        other.runtime_data = coordinator
        target = other.entry_id
    elif failure == "unloaded":
        entry._async_set_state(hass, ConfigEntryState.NOT_LOADED, None)
    elif failure == "runtime":
        entry.runtime_data = object()
    elif failure == "closing":
        coordinator._closing = True
    elif failure == "wrong_entry":
        coordinator.config_entry = MockConfigEntry(domain=DOMAIN)
    elif failure == "wrong_installation":
        coordinator.installation_id = "other"
    else:
        value = {"missing_installation": {}, "empty_installation": {"installation_id": ""}, "non_string_installation": {"installation_id": 1}}[failure]
        hass.config_entries.async_update_entry(entry, data=value)
    client = await hass_ws_client(hass)
    response = await request(client, config_entry_id=target)
    assert response["success"] is False
    assert "PRIVATE" not in repr(response)
    coordinator.async_login.assert_not_awaited()


@pytest.mark.parametrize("target_state", ["disabled", "removed", "foreign"])
async def test_unavailable_registry_targets_are_not_offered(hass, hass_ws_client, catalog_entry, target_state):
    entry, _, device = catalog_entry
    registry = dr.async_get(hass)
    if target_state == "disabled":
        registry.async_update_device(device.id, disabled_by=DeviceEntryDisabler.USER)
    elif target_state == "removed":
        registry.async_remove_device(device.id)
    else:
        other = MockConfigEntry(domain=DOMAIN, data={"installation_id": "other"})
        other.add_to_hass(hass)
        registry.async_update_device(device.id, add_config_entry_id=other.entry_id, remove_config_entry_id=entry.entry_id)
    client = await hass_ws_client(hass)
    response = await request(client, config_entry_id=entry.entry_id)
    assert response["success"] is True
    assert response["result"]["selected"]["devices"] == []


async def test_permission_and_freshness_changes_are_applied_on_every_request(hass, hass_ws_client, catalog_entry):
    entry, coordinator, _ = catalog_entry
    client = await hass_ws_client(hass)
    assert (await request(client, config_entry_id=entry.entry_id))["result"]["selected"]["reason"] is None
    hass.config_entries.async_update_entry(entry, options={"management_enabled": False})
    disabled = (await request(client, config_entry_id=entry.entry_id))["result"]["selected"]
    assert disabled["reason"] == "management_disabled"
    assert disabled["devices"][0]["actions"] == []
    hass.config_entries.async_update_entry(entry, options={"management_enabled": True})
    coordinator.last_update_success = False
    stale = (await request(client, config_entry_id=entry.entry_id))["result"]["selected"]
    assert stale["reason"] == "stale"
    assert stale["devices"][0]["actions"] == []
    coordinator.async_login.assert_not_awaited()


async def test_empty_catalog_and_unloaded_metadata(hass):
    assert management_catalog(hass, None) == {"entries": [], "selected": None}
    entry = MockConfigEntry(domain=DOMAIN, title="Offline")
    entry.add_to_hass(hass)
    assert management_catalog(hass, None)["entries"] == [{"entry_id": entry.entry_id, "title": "Offline", "ready": False,
                                                        "credential_recovery": False}]


async def test_two_installations_with_the_same_provider_device_stay_separate(hass, hass_ws_client, catalog_entry):
    entry, coordinator, device = catalog_entry
    other = MockConfigEntry(domain=DOMAIN, title="Other", state=ConfigEntryState.LOADED,
                            data={"installation_id": "other"}, options={"management_enabled": True})
    other.add_to_hass(hass)
    second = object.__new__(MyVerisureDataUpdateCoordinator)
    second.hass = hass
    second.config_entry = other
    second.installation_id = "other"
    second.last_update_success = True
    second.async_login = AsyncMock()
    second.async_cleanup = AsyncMock()
    second.data = deepcopy(coordinator.data)
    second.data["detailed_installation"]["installation"]["numinst"] = "other"
    second.data["detailed_installation"]["installation"]["devices"][0]["name"] = "Other device"
    other.runtime_data = second
    record = physical_inventory(second.data, "other")[0]
    second_device = dr.async_get(hass).async_get_or_create(
        config_entry_id=other.entry_id, identifiers={(DOMAIN, physical_reference(other.entry_id, "other", record))},
    )
    try:
        client = await hass_ws_client(hass)
        first_result = (await request(client, config_entry_id=entry.entry_id))["result"]
        second_result = (await request(client, config_entry_id=other.entry_id))["result"]
        assert len(first_result["entries"]) == len(second_result["entries"]) == 2
        assert first_result["selected"]["devices"][0]["device_id"] == device.id
        assert second_result["selected"]["devices"][0]["device_id"] == second_device.id
        assert first_result["selected"]["devices"][0]["reference"] != second_result["selected"]["devices"][0]["reference"]
        assert first_result["selected"]["devices"][0]["alias"] == "Example"
        assert second_result["selected"]["devices"][0]["alias"] == "Other device"
        coordinator.async_login.assert_not_awaited()
        second.async_login.assert_not_awaited()
    finally:
        other.runtime_data = None
        other._async_set_state(hass, ConfigEntryState.NOT_LOADED, None)
