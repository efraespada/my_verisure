"""Verify the current Home Assistant actor, native links and exact provider request."""

# flake8: noqa: F811

import asyncio
from unittest.mock import Mock

import pytest
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr
from homeassistant.setup import async_setup_component

from custom_components.my_verisure.core.api.management_client import ManagementClient
from custom_components.my_verisure.core.application.exceptions import MyVerisureServiceBlockedError
from custom_components.my_verisure.core.const import DOMAIN
from custom_components.my_verisure.core.tests.unit.test_inbox_read_state_client import challenge
from custom_components.my_verisure.integration import async_setup
from custom_components.my_verisure.management_websocket import management_catalog
from custom_components.my_verisure.private_installation_entities import async_discover_private_device_links
from custom_components.my_verisure.sensor_suspensions_entities import SensorSuspensionsButton
from .test_management_services import admin, installation  # noqa:F401

_ROOT = "xSGetDeviceScheduler"
_SCOPE = "X-My-Verisure-Scope"
_DEVICE = "X-My-Verisure-Device"


@pytest.fixture
async def suspensions(hass, installation, monkeypatch):
    entry, device_id, coordinator, _ = installation
    stored = coordinator.data["detailed_installation"]["installation"]
    stored["services"].append({"id_service": "98", "visible": True, "active": True})
    session = Mock(hash_token="session", get_current_session_data=Mock(return_value={"user": "synthetic-owner"}))
    client = ManagementClient(session)
    coordinator.composition_root.get.return_value = client
    calls = []
    control = {}

    async def execute(query, variables, headers, *, response_limit):
        assert query == ("query DeviceScheduler($numinst: String!, $panel: String!, $device: String!) "
                         "{ xSGetDeviceScheduler(numinst: $numinst, panel: $panel, device: $device) "
                         "{ res schList { device startDate startHour } active } }")
        assert variables == {"numinst": "test", "panel": headers["panel"], "device": variables["device"]}
        assert response_limit == 65536 and headers["numinst"] == "test" and "Security" not in headers
        calls.append(variables["device"])
        if hook := control.get("hook"):
            await hook()
        return control.get("packet", {"data": {_ROOT: {"res": "OK", "active": False, "schList": [
            {"device": "MG06", "startDate": "2026-12-10", "startHour": "08:40", "idSch": "synthetic-only"},
        ]}}})

    monkeypatch.setattr(client, "_execute_query_direct", execute)
    monkeypatch.setattr("custom_components.my_verisure.core.api.management_client._POLL_SECONDS", 0)
    assert await async_setup_component(hass, "http", {})
    assert await async_setup(hass, {})
    return entry, coordinator, device_id, stored, session, calls, control


def route(entry, coordinator, targeted=False):
    scope = coordinator.sensor_suspensions_scope()
    headers = {_SCOPE: scope.binding}
    if targeted:
        headers[_DEVICE] = scope.targets[0].reference.removeprefix("physical_")
    return f"/api/my_verisure/sensor_suspensions/{entry.entry_id}", headers


async def test_native_links_open_the_same_reads_and_keep_verisure_inactive_detector(
    hass, hass_client, admin, suspensions, monkeypatch, caplog,
):
    entry, coordinator, device_id, stored, _, calls, _ = suspensions
    notify = Mock()
    monkeypatch.setattr("custom_components.my_verisure.private_installation_entities.async_create", notify)
    registry = dr.async_get(hass)
    device = registry.async_get(device_id)
    registry.async_update_device(device_id, disabled_by=dr.DeviceEntryDisabler.USER)
    buttons = []
    async_discover_private_device_links(entry, buttons.extend, SensorSuspensionsButton, installation_without_devices=True)
    assert len(buttons) == 1
    registry.async_update_device(device_id, disabled_by=None)
    await hass.async_block_till_done()
    stored["devices"][0]["is_active"] = False
    assert len(buttons) == 2 and buttons[1].device_info["identifiers"] == device.identifiers
    device_path, device_headers = route(entry, coordinator, True)
    for button in buttons:
        button.hass = hass
        button.async_set_context(admin)
        assert button.available and not button.extra_state_attributes
        await button.async_press()
    assert notify.call_args_list[0].args[1].endswith("#sensor-suspensions)")
    assert notify.call_args_list[1].args[1].endswith(f"#sensor-suspensions-{device_headers[_DEVICE]})")
    assert not calls and not hass.services.has_service(DOMAIN, "sensor_suspensions")

    http = await hass_client()
    path, headers = route(entry, coordinator)
    aggregate = await http.post(path, headers=headers)
    targeted = await http.post(device_path, headers=device_headers)
    assert calls == ["ALL", "MG06"]
    reference = "physical_" + device_headers[_DEVICE]
    for response, target, state in ((aggregate, None, None), (targeted, reference, "suspended")):
        assert response.status == 200 and response.headers["Cache-Control"] == "no-store"
        result = await response.json()
        assert result["reference"] == target
        assert result["reading"] == {"state": state, "omitted": 0, "schedules": [
            {"reference": reference, "date": "2026-12-10", "time": "08:40"},
        ]}
        assert "synthetic-only" not in repr(result)
    catalog = repr(management_catalog(hass, entry.entry_id))
    assert all(value not in catalog + caplog.text for value in ("2026-12-10", "08:40", "synthetic-only"))
    stored["services"][-1]["active"] = False
    assert not any(button.available for button in buttons)
    with pytest.raises(HomeAssistantError):
        await buttons[0].async_press()


@pytest.mark.parametrize(("reason", "code"), [
    ("other", 404), ("timeout", 404), ("challenge", 409), ("blocked", 503), ("omitted_list", 404),
])
async def test_exact_errors_fail_without_replaying_provider_read(suspensions, hass_client, reason, code):
    entry, coordinator, _, _, _, calls, control = suspensions
    if reason == "other":
        control["packet"] = {"data": {_ROOT: {"res": "OK", "active": False, "schList": [{"device": "MG16"}]}}}
    elif reason == "omitted_list":
        control["packet"] = {"data": {_ROOT: {"res": "OK", "active": True}}}
    elif reason == "challenge":
        control["packet"] = challenge(_ROOT)
    else:
        async def hook():
            if reason == "blocked":
                raise MyVerisureServiceBlockedError("synthetic")
            raise TimeoutError("synthetic")
        control["hook"] = hook
    path, headers = route(entry, coordinator, True)
    response = await (await hass_client()).post(path, headers=headers)
    assert response.status == code and response.headers["Cache-Control"] == "no-store"
    assert calls == ["MG06"] and "synthetic" not in await response.text()


@pytest.mark.parametrize("revoked", ["owner", "device", "session", "actor"])
async def test_concurrent_or_revoked_read_cannot_publish(suspensions, hass, hass_client, hass_read_only_access_token,
                                                         hass_admin_user, revoked):
    entry, coordinator, device_id, stored, session, calls, control = suspensions
    http = await hass_client()
    limited = await hass_client(hass_read_only_access_token)
    path, headers = route(entry, coordinator, True)
    assert (await limited.post(path, headers=headers)).status == 403
    assert (await http.post(path, headers={**headers, _DEVICE: "invalid"})).status == 400
    assert (await http.post(path, headers={**headers, _DEVICE: "0" * 64})).status == 404
    assert not calls
    start, finish = asyncio.Event(), asyncio.Event()

    async def hook():
        start.set()
        await finish.wait()
    control["hook"] = hook
    work = asyncio.create_task(http.post(path, headers=headers))
    try:
        await asyncio.wait_for(start.wait(), 5)
        assert (await http.post(path, headers=headers)).status == 404
        if revoked == "owner":
            stored["role"] = "MEMBER"
        elif revoked == "device":
            dr.async_get(hass).async_update_device(device_id, disabled_by=dr.DeviceEntryDisabler.USER)
        elif revoked == "session":
            session.hash_token = "new-session"
        else:
            hass_admin_user.is_active = False
    finally:
        finish.set()
    response = await work
    assert response.status == 404 and calls == ["MG06"]
