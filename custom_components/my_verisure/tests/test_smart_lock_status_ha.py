"""Exercise the shared private route with Home Assistant and the real wire adapter."""

# flake8: noqa: F811

import asyncio
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr
from homeassistant.setup import async_setup_component

from custom_components.my_verisure.core.api import management_client
from custom_components.my_verisure.core.api.management_client import ManagementClient
from custom_components.my_verisure.core.application.exceptions import MyVerisureServiceBlockedError
from custom_components.my_verisure.core.const import DOMAIN
from custom_components.my_verisure.core.tests.unit.test_inbox_read_state_client import challenge
from custom_components.my_verisure.integration import async_setup
from custom_components.my_verisure.management_websocket import management_catalog
from custom_components.my_verisure.smart_lock_status_entities import async_discover_smart_lock_status
from .test_management_services import admin, installation  # noqa:F401


ROOT = "xSGetLockCurrentMode"


@pytest.fixture
async def locks(hass, installation, monkeypatch):
    entry, _, coordinator, _ = installation
    stored = coordinator.data["detailed_installation"]["installation"]
    stored["services"].extend({"id_service": code, "visible": True, "active": True} for code in ("519", "52"))
    stored["devices"].append({"type": "DR", "id_service": "519", "id": "synthetic-private-lock", "code": "03",
                              "name": "<b>Entry lock</b>", "is_active": True})
    registry = dr.async_get(hass)
    coordinator.async_update_listeners()
    device = next(device for device in dr.async_entries_for_config_entry(registry, entry.entry_id) if device.model == "DR")
    session = Mock(hash_token="session", get_current_session_data=Mock(return_value={"user": "synthetic-owner"}))
    client = ManagementClient(session)
    coordinator.composition_root.get.return_value = client
    calls = []
    control = {}

    async def execute(query, variables, headers):
        calls.append(query)
        assert query == ("query xSGetLockCurrentMode($numinst: String!) { xSGetLockCurrentMode(numinst: $numinst) "
                         "{ res smartlockInfo { lockStatus deviceId statusTimestamp } } }")
        assert variables == {"numinst": "test"}
        assert headers["numinst"] == "test" and "Security" not in headers
        if hook := control.get("hook"):
            await hook()
        return control.get("packet", {"data": {ROOT: {"res": "OK", "smartlockInfo": [
            {"deviceId": "03", "lockStatus": "2", "statusTimestamp": "1796343690123"},
            {"deviceId": "04", "lockStatus": "1", "statusTimestamp": "1796343690123", "other": "synthetic-private-data"},
        ]}}})

    monkeypatch.setattr(management_client, "_POLL_SECONDS", 0)
    monkeypatch.setattr(client, "_execute_query_direct", execute)
    assert await async_setup_component(hass, "http", {})
    assert await async_setup(hass, {})
    return entry, coordinator, session, stored, registry, device, calls, control


def route(entry, coordinator):
    scope = coordinator.smart_lock_status_scope()
    return f"/api/my_verisure/smart_lock_status/{entry.entry_id}", {"X-My-Verisure-Scope": scope.binding}


async def test_device_and_installation_links_share_the_single_private_read(
    hass, hass_client, admin, locks, monkeypatch, caplog,
):
    entry, coordinator, _, stored, registry, device, calls, _ = locks
    messages = Mock()
    monkeypatch.setattr("custom_components.my_verisure.private_installation_entities.async_create", messages)
    registry.async_update_device(device.id, disabled_by=dr.DeviceEntryDisabler.USER)
    added = []
    async_discover_smart_lock_status(SimpleNamespace(runtime_data=None), added.extend)
    async_discover_smart_lock_status(entry, added.extend)
    assert added == [] and management_catalog(hass, entry.entry_id)["selected"]["smart_lock_status_scope"] is None
    registry.async_update_device(device.id, disabled_by=None)
    await hass.async_block_till_done()
    installation_button, lock_button = added
    coordinator.async_update_listeners()
    hass.bus.async_fire_internal(dr.EVENT_DEVICE_REGISTRY_UPDATED, {"action": "remove", "device_id": "missing"})
    await hass.async_block_till_done()
    assert lock_button.device_info["identifiers"] == device.identifiers
    for button in added:
        button.hass = hass
        button.async_set_context(admin)
        assert button.available and not button.extra_state_attributes
        await button.async_press()
    assert len(added) == 2 and not calls
    assert messages.call_args_list[0] == messages.call_args_list[1]
    assert messages.call_args.args[1].endswith("#smart-lock-status)")
    path, headers = route(entry, coordinator)
    assert headers["X-My-Verisure-Scope"] not in messages.call_args.args[1]
    with caplog.at_level("DEBUG"):
        response = await (await hass_client()).post(path, headers=headers)
        view = await response.json()
    assert response.status == 200 and response.headers["Cache-Control"] == "no-store"
    assert view == {"entry_id": entry.entry_id, "scope": headers["X-My-Verisure-Scope"], "locks": [
        {"alias": "<b>Entry lock</b>", "state": "locked", "reported_at": "2026-12-04T00:21:30.123+00:00"},
    ]}
    assert "synthetic-private-" not in caplog.text + repr(view) and "Entry lock" not in caplog.text
    assert len(calls) == 1 and not coordinator.async_login.await_count and not hass.services.has_service(DOMAIN, "read_smart_locks")
    stored["devices"][1]["is_active"] = False
    assert not lock_button.available and not installation_button.available
    with pytest.raises(HomeAssistantError):
        await lock_button.async_press()


@pytest.mark.parametrize(("kind", "status"), [("challenge", 409), ("blocked", 503), ("timeout", 404), ("malformed", 404)])
async def test_private_status_errors_stop_without_retry(hass_client, locks, kind, status):
    entry, coordinator, _, _, _, _, calls, control = locks
    if kind == "challenge":
        control["packet"] = challenge(ROOT)
    elif kind == "malformed":
        control["packet"] = {"data": {ROOT: {"res": "OK", "smartlockInfo": {}}}}
    else:
        async def hook():
            if kind == "blocked":
                raise MyVerisureServiceBlockedError("synthetic-private-failure")
            raise TimeoutError("synthetic-private-failure")
        control["hook"] = hook
    path, headers = route(entry, coordinator)
    response = await (await hass_client()).post(path, headers=headers)
    assert response.status == status and response.headers["Cache-Control"] == "no-store"
    assert len(calls) == 1 and "synthetic-private-" not in await response.text()


@pytest.mark.parametrize("revocation", ["role", "roster", "registry", "transport", "admin"])
async def test_changed_authority_or_concurrent_read_cannot_publish_lock_state(
    hass_client, hass_read_only_access_token, hass_admin_user, locks, revocation,
):
    entry, coordinator, session, stored, registry, device, calls, control = locks
    path, headers = route(entry, coordinator)
    http = await hass_client()
    non_admin = await hass_client(hass_read_only_access_token)
    assert (await non_admin.post(path, headers=headers)).status == 403
    assert (await http.post(path, headers={"X-My-Verisure-Scope": "f" * 64})).status == 404
    entered, finish = asyncio.Event(), asyncio.Event()

    async def hook():
        entered.set()
        await finish.wait()
    control["hook"] = hook
    pending = asyncio.create_task(http.post(path, headers=headers))
    try:
        await asyncio.wait_for(entered.wait(), 5)
        assert (await http.post(path, headers=headers)).status == 404
        if revocation == "role":
            stored["role"] = "MEMBER"
        elif revocation == "roster":
            stored["devices"][1]["code"] = "04"
        elif revocation == "registry":
            registry.async_update_device(device.id, disabled_by=dr.DeviceEntryDisabler.USER)
        elif revocation == "transport":
            session.hash_token = "new-session"
        else:
            hass_admin_user.is_active = False
    finally:
        finish.set()
    response = await pending
    assert response.status == 404 and "Entry lock" not in await response.text() and len(calls) == 1
