"""Exercise the shared native links and a real private HTTP doorbell route."""

# flake8: noqa: F811

import asyncio
from unittest.mock import Mock

import pytest
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr
from homeassistant.setup import async_setup_component

from custom_components.my_verisure.core.api import management_client
from custom_components.my_verisure.core.api.management_client import ManagementClient
from custom_components.my_verisure.core.application.exceptions import MyVerisureServiceBlockedError
from custom_components.my_verisure.core.tests.unit.test_inbox_read_state_client import challenge
from custom_components.my_verisure.doorbell_routing_entities import DoorbellRoutingButton
from custom_components.my_verisure.integration import async_setup
from custom_components.my_verisure.management_websocket import management_catalog
from custom_components.my_verisure.private_installation_entities import async_discover_private_device_links
from .test_management_services import admin, installation  # noqa:F401


ROOT = "xSGetDoorbellConfig"


@pytest.fixture
async def doorbell(hass, installation, monkeypatch):
    entry, _, coordinator, _ = installation
    stored = coordinator.data["detailed_installation"]["installation"]
    stored["devices"].extend([
        {"type": "VK", "id": "synthetic-private-reader", "id_service": "508", "is_active": True,
         "code": "19", "config": {"flags": {"doorbell_button": False}}},
        {"type": "VV", "id": "synthetic-private-keypad", "id_service": "508", "is_active": True,
         "code": "21", "zone_id": "VV21"},
    ])
    coordinator.async_update_listeners()
    session = Mock(hash_token="session", get_current_session_data=Mock(return_value={"user": "synthetic-owner"}))
    client = ManagementClient(session)
    coordinator.composition_root.get.return_value = client
    calls = []
    control = {}

    async def execute(query, variables, headers):
        calls.append(query)
        assert query == ("query xSGetDoorbellConfig($numinst: String!) { xSGetDoorbellConfig(numinst: $numinst) "
                         "{ res config { bindings { action } } } }")
        assert variables == {"numinst": "test"}
        assert headers["numinst"] == "test" and "Security" not in headers
        if hook := control.get("hook"):
            await hook()
        return control.get("packet", {"data": {ROOT: {"res": "OK", "id": "synthetic-private-reference",
            "isActive": False, "config": {"bindings": [{"action": ["VV21", "VV99"]}]}}}})

    monkeypatch.setattr(management_client, "_POLL_SECONDS", 0)
    monkeypatch.setattr(client, "_execute_query_direct", execute)
    assert await async_setup_component(hass, "http", {})
    assert await async_setup(hass, {})
    return entry, coordinator, session, stored, calls, control


def route(entry, coordinator):
    scope = coordinator.doorbell_scope()
    return f"/api/my_verisure/doorbell_routing/{entry.entry_id}", {"X-My-Verisure-Scope": scope.binding}


async def test_native_installation_and_reader_share_one_private_read(hass, hass_client, admin, doorbell, monkeypatch, caplog):
    entry, coordinator, _, stored, calls, _ = doorbell
    path, headers = route(entry, coordinator)
    scope = coordinator.doorbell_scope()
    registry = dr.async_get(hass)
    reader = registry.async_get_device_by_identifier(("my_verisure", scope.readers[0]), entry.entry_id)
    messages = Mock()
    monkeypatch.setattr("custom_components.my_verisure.private_installation_entities.async_create", messages)
    buttons = []
    async_discover_private_device_links(entry, buttons.extend, DoorbellRoutingButton)
    coordinator.async_update_listeners()
    assert len(buttons) == 2
    assert any(button.device_info.get("identifiers") == reader.identifiers for button in buttons)
    for button in buttons:
        button.hass = hass
        button.async_set_context(admin)
        assert button.available and not button.extra_state_attributes
        await button.async_press()
    assert [call.args[1] for call in messages.call_args_list] == [messages.call_args.args[1]] * 2
    assert messages.call_args.args[1].endswith("#doorbell-routing)") and calls == []
    assert management_catalog(hass, entry.entry_id)["selected"]["doorbell_scope"] == headers["X-My-Verisure-Scope"]

    with caplog.at_level("DEBUG"):
        response = await (await hass_client()).post(path, headers=headers)
        result = await response.json()
    assert response.status == 200 and response.headers["Cache-Control"] == "no-store"
    assert result.pop("received_at") > 0
    assert result == {"entry_id": entry.entry_id, "scope": scope.binding,
                      "routing": {"keypads": [scope.keypads[0].reference], "unresolved": 1}}
    assert not any(secret in repr(result) + caplog.text for secret in ("synthetic-private-reference", "VV99"))
    assert len(calls) == 1 and not coordinator.async_login.await_count
    registry.async_update_device(reader.id, disabled_by=dr.DeviceEntryDisabler.USER)
    await hass.async_block_till_done()
    assert all(not button.available for button in buttons)
    with pytest.raises(HomeAssistantError):
        await buttons[0].async_press()
    stored["devices"][-2]["config"] = None
    assert coordinator.doorbell_scope() is None


@pytest.mark.parametrize(("kind", "status"), [("verification", 409), ("blocked", 503), ("timeout", 404), ("malformed", 404)])
async def test_provider_errors_end_the_read_once(hass_client, doorbell, kind, status):
    entry, coordinator, _, _, calls, control = doorbell
    if kind == "verification":
        control["packet"] = challenge(ROOT)
    elif kind == "malformed":
        control["packet"] = {"data": {ROOT: {"res": "OK", "config": {"bindings": "bad"}}}}
    else:
        async def hook():
            if kind == "blocked":
                raise MyVerisureServiceBlockedError("synthetic-private-reason")
            raise TimeoutError("synthetic-private-reason")
        control["hook"] = hook
    path, headers = route(entry, coordinator)
    result = await (await hass_client()).post(path, headers=headers)
    assert result.status == status and result.headers["Cache-Control"] == "no-store"
    assert len(calls) == 1 and "synthetic-private-reason" not in await result.text()


@pytest.mark.parametrize("revocation", ["service", "reader", "owner", "session", "admin", "keypad"])
async def test_competing_and_stale_reads_cannot_publish(hass_client, hass_read_only_access_token, hass_admin_user, doorbell, revocation):
    entry, coordinator, session, stored, calls, control = doorbell
    path, headers = route(entry, coordinator)
    http, guest = await hass_client(), await hass_client(hass_read_only_access_token)
    assert (await guest.post(path, headers=headers)).status == 403
    assert (await http.post(path, headers={"X-My-Verisure-Scope": "f" * 64})).status == 404
    assert (await http.put(path, headers=headers)).status == 405
    assert not calls
    entered, finish = asyncio.Event(), asyncio.Event()

    async def hook():
        entered.set()
        await finish.wait()

    control["hook"] = hook
    pending = asyncio.create_task(http.post(path, headers=headers))
    try:
        await asyncio.wait_for(entered.wait(), 5)
        assert (await http.post(path, headers=headers)).status == 404
        if revocation == "service":
            stored["services"][0]["active"] = False
        elif revocation == "reader":
            stored["devices"][-2]["is_active"] = False
        elif revocation == "owner":
            stored["role"] = "MEMBER"
        elif revocation == "session":
            session.hash_token = "new-session"
        elif revocation == "admin":
            hass_admin_user.is_active = False
        else:
            stored["devices"][-1]["zone_id"] = "VV23"
    finally:
        finish.set()
    assert (await pending).status == 404 and len(calls) == 1
