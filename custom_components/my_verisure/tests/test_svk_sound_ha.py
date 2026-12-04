"""Exercise the shared keypad sound links and one selected provider read."""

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
from custom_components.my_verisure.core.tests.unit.test_inbox_read_state_client import challenge
from custom_components.my_verisure.integration import async_setup
from custom_components.my_verisure.management_websocket import management_catalog
from custom_components.my_verisure.svk_sound_entities import async_discover_svk_sound
from .test_management_services import admin, installation  # noqa:F401


ROOT = "xSGetSVKConfig"


@pytest.fixture
async def keypads(hass, installation, monkeypatch):
    entry, _, coordinator, _ = installation
    stored = coordinator.data["detailed_installation"]["installation"]
    for zone in ("VV01", "VV02"):
        stored["devices"].append({"type": "VV", "code": zone[2:], "id_service": "508", "is_active": True,
            "id": "synthetic-private-" + zone, "name": "<keypad " + zone + ">", "zone_id": zone,
            "serial_number": "synthetic-serial-" + zone})
    registry = dr.async_get(hass)
    coordinator.async_update_listeners()
    session = Mock(hash_token="session", get_current_session_data=Mock(return_value={"user": "synthetic-owner"}))
    client = ManagementClient(session)
    coordinator.composition_root.get.return_value = client
    calls = []
    control = {}

    async def execute(query, variables, headers):
        calls.append(variables)
        assert query == ("query xSGetSVKConfig($numinst: String!, $zoneId: String!) { xSGetSVKConfig(numinst: $numinst, "
                         "zoneId: $zoneId) { res zoneId serialNumber beepsEntryExitFeedbackDb soundsDb voiceDb } }")
        assert variables == {"numinst": "test", "zoneId": "VV02"}
        assert headers["numinst"] == "test" and "Security" not in headers
        if hook := control.get("hook"):
            await hook()
        return control.get("packet", {"data": {ROOT: {"res": "OK", "zoneId": "VV02",
            "serialNumber": "synthetic-serial-VV02", "beepsEntryExitFeedbackDb": 62, "soundsDb": 77, "voiceDb": 90,
            "location": "synthetic-private-location"}}})

    monkeypatch.setattr(management_client, "_POLL_SECONDS", 0)
    monkeypatch.setattr(client, "_execute_query_direct", execute)
    assert await async_setup_component(hass, "http", {})
    assert await async_setup(hass, {})
    return entry, coordinator, session, stored, registry, calls, control


def route(entry, coordinator):
    scope = coordinator.svk_sound_scope()
    selected = next(target for target in scope.targets if target.zone == "VV02")
    return f"/api/my_verisure/svk_sound/{entry.entry_id}", {
        "X-My-Verisure-Scope": scope.binding, "X-My-Verisure-Device": selected.reference.removeprefix("physical_"),
    }


async def test_devices_open_their_exact_private_targets_without_calling_the_provider(
    hass, hass_client, admin, keypads, monkeypatch, caplog,
):
    entry, coordinator, _, stored, registry, calls, _ = keypads
    messages = Mock()
    monkeypatch.setattr("custom_components.my_verisure.private_installation_entities.async_create", messages)
    path, headers = route(entry, coordinator)
    ref = "physical_" + headers["X-My-Verisure-Device"]
    key_device = registry.async_get_device_by_identifier(("my_verisure", ref), entry.entry_id)
    registry.async_update_device(key_device.id, disabled_by=dr.DeviceEntryDisabler.USER)
    buttons = []
    async_discover_svk_sound(SimpleNamespace(runtime_data=None), buttons.extend)
    service = next(item for item in stored["services"] if item["id_service"] == "508")
    service["active"] = False
    async_discover_svk_sound(entry, buttons.extend)
    assert not buttons
    service["active"] = True
    coordinator.async_update_listeners()
    assert len(buttons) == 2  # Installation and the other keypad.
    registry.async_update_device(key_device.id, disabled_by=None)
    hass.bus.async_fire_internal(dr.EVENT_DEVICE_REGISTRY_UPDATED, {"action": "remove", "device_id": "missing"})
    await hass.async_block_till_done()
    coordinator.async_update_listeners()
    assert len(buttons) == 3

    installation_button = next(button for button in buttons if button._reference is None)
    native = next(button for button in buttons if button.device_info["identifiers"] == key_device.identifiers)
    assert native.available and not native.extra_state_attributes
    for button in (installation_button, native):
        button.hass = hass
        button.async_set_context(admin)
        await button.async_press()
    assert messages.call_args_list[0].args[1].endswith("#svk-sound)")
    assert messages.call_args.args[1].endswith(f"#svk-sound-{headers['X-My-Verisure-Device']})")
    assert headers["X-My-Verisure-Scope"] not in messages.call_args.args[1]
    assert not calls
    catalog = management_catalog(hass, entry.entry_id)["selected"]
    assert ref in catalog["svk_sound_devices"] and len(catalog["svk_sound_devices"]) == 2
    assert "synthetic-serial-" not in repr(catalog) and "zoneId" not in repr(catalog)

    with caplog.at_level("DEBUG"):
        response = await (await hass_client()).post(path, headers=headers)
        result = await response.json()
    assert response.status == 200 and response.headers["Cache-Control"] == "no-store"
    assert result.pop("received_at") > 0
    assert result == {"entry_id": entry.entry_id, "scope": headers["X-My-Verisure-Scope"], "reference": ref,
                      "levels": {"entry_exit": 62, "general": 77, "voice": 90}}
    assert len(calls) == 1 and not coordinator.async_login.await_count
    assert "synthetic-serial-" not in caplog.text and "synthetic-private-" not in caplog.text
    stored["devices"][-1]["is_active"] = False
    assert not native.available and installation_button.available
    with pytest.raises(HomeAssistantError):
        await native.async_press()


@pytest.mark.parametrize(("kind", "status"), [("challenge", 409), ("blocked", 503), ("timeout", 404), ("wrong_zone", 404)])
async def test_sound_read_stops_on_verification_backoff_or_wrong_hardware(hass_client, keypads, kind, status):
    entry, coordinator, _, _, _, calls, control = keypads
    if kind == "challenge":
        control["packet"] = challenge(ROOT)
    elif kind == "wrong_zone":
        control["packet"] = {"data": {ROOT: {"res": "OK", "zoneId": "VV01", "voiceDb": 90}}}
    else:
        async def hook():
            if kind == "blocked":
                raise MyVerisureServiceBlockedError("synthetic-private-failure")
            raise TimeoutError("synthetic-private-failure")
        control["hook"] = hook
    path, headers = route(entry, coordinator)
    result = await (await hass_client()).post(path, headers=headers)
    assert result.status == status and result.headers["Cache-Control"] == "no-store"
    assert len(calls) == 1 and "synthetic-private-" not in await result.text()


@pytest.mark.parametrize("revocation", ["role", "roster", "registry", "transport", "admin"])
async def test_competing_or_revoked_sound_read_cannot_publish(
    hass_client, hass_read_only_access_token, hass_admin_user, keypads, revocation,
):
    entry, coordinator, session, stored, registry, calls, control = keypads
    path, headers = route(entry, coordinator)
    http = await hass_client()
    guest = await hass_client(hass_read_only_access_token)
    assert (await guest.post(path, headers=headers)).status == 403
    assert (await http.post(path, headers={**headers, "X-My-Verisure-Scope": "f" * 64})).status == 404
    assert (await http.post(path, headers={**headers, "X-My-Verisure-Device": "f" * 64})).status == 404
    assert (await http.post(path, headers={**headers, "X-My-Verisure-Device": "VV02"})).status == 400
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
        if revocation == "role":
            stored["role"] = "MEMBER"
        elif revocation == "roster":
            stored["devices"][-1]["serial_number"] = "replaced"
        elif revocation == "registry":
            ref = "physical_" + headers["X-My-Verisure-Device"]
            device = registry.async_get_device_by_identifier(("my_verisure", ref), entry.entry_id)
            registry.async_update_device(device.id, disabled_by=dr.DeviceEntryDisabler.USER)
        elif revocation == "transport":
            session.hash_token = "new-session"
        else:
            hass_admin_user.is_active = False
    finally:
        finish.set()
    result = await pending
    assert result.status == 404 and len(calls) == 1
