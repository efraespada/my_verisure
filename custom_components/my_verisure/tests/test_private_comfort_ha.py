"""Verify the installation control and its private Comfort transport."""

import asyncio
from unittest.mock import Mock

import pytest
from homeassistant.setup import async_setup_component

from custom_components.my_verisure.comfort_entities import ComfortButton
from custom_components.my_verisure.core.api import management_client
from custom_components.my_verisure.core.api.management_client import ManagementClient
from custom_components.my_verisure.core.application.exceptions import MyVerisureServiceBlockedError
from custom_components.my_verisure.core.tests.unit.test_inbox_read_state_client import challenge
from custom_components.my_verisure.integration import async_setup
from custom_components.my_verisure.management_websocket import management_catalog
from custom_components.my_verisure.private_installation_entities import async_discover_private_installation_link
from .test_management_services import admin, installation  # noqa:F401

ROOT = "xSComfort"
FORECAST = {"currentTemp": 6, "currentHum": 100, "forecastedDays": [{"date": "12/04", "minTemp": -2, "maxTemp": 6}]}


@pytest.fixture
async def comfort(hass, installation, monkeypatch):  # noqa:F811
    entry, _, coordinator, _ = installation
    stored = coordinator.data["detailed_installation"]["installation"]
    service = {"id_service": "68", "visible": True, "active": True}
    stored["services"].append(service)
    session = Mock(hash_token="session", get_current_session_data=Mock(return_value={"user": "synthetic-owner"}))
    client = ManagementClient(session)
    coordinator.composition_root.get.return_value = client
    calls = []
    control = {}

    async def execute(query, variables, headers, *, response_limit):
        calls.append(query)
        assert query == ("query xSComfort($numinst: String!) { xSComfort(numinst: $numinst) { res devices { alias status "
                         "{ temperature humidity } } forecast { currentHum currentTemp forecastedDays { date maxTemp minTemp } } } }")
        assert variables == {"numinst": "test"}
        assert response_limit == 256 * 1024
        assert headers["numinst"] == "test" and "Security" not in headers
        if hook := control.get("hook"):
            await hook()
        return control.get("packet", {"data": {ROOT: {"res": "OK", "devices": [], "forecast": {
            **FORECAST, "city": "Synthetic private locality",
        }}}})

    monkeypatch.setattr(management_client, "_POLL_SECONDS", 0)
    monkeypatch.setattr(client, "_execute_query_direct", execute)
    assert await async_setup_component(hass, "http", {})
    assert await async_setup(hass, {})
    return entry, coordinator, session, stored, service, calls, control


def route(entry, coordinator):
    return f"/api/my_verisure/comfort/{entry.entry_id}", {"X-My-Verisure-Scope": coordinator.comfort_scope().binding}


async def test_link_and_catalog_make_zero_provider_requests_then_read_only_display_fields(
    hass, hass_client, admin, comfort, monkeypatch, caplog,  # noqa:F811
):
    entry, coordinator, _, _, service, calls, _ = comfort
    messages = Mock()
    monkeypatch.setattr("custom_components.my_verisure.private_installation_entities.async_create", messages)
    hass.config.language = "es"
    buttons = []
    async_discover_private_installation_link(entry, buttons.extend, ComfortButton)
    [button] = buttons
    button.hass = hass
    button.async_set_context(admin)
    assert button.available and not button.extra_state_attributes
    await button.async_press()
    assert messages.call_args.kwargs["title"] == "Confort y clima de Verisure"
    assert messages.call_args.args[1].endswith("#comfort)")
    path, headers = route(entry, coordinator)
    binding = headers["X-My-Verisure-Scope"]
    catalog = management_catalog(hass, entry.entry_id)["selected"]
    assert catalog["comfort_scope"] == binding and binding not in messages.call_args.args[1]
    assert calls == []
    with caplog.at_level("DEBUG"):
        result = await (await hass_client()).post(path, headers=headers)
        body = await result.json()
    assert result.status == 200 and result.headers["Cache-Control"] == "no-store"
    assert body == {"entry_id": entry.entry_id, "scope": binding, "devices": [], "forecast": {
        "currentTemp": 6, "currentHum": 100, "days": FORECAST["forecastedDays"],
    }}
    assert "Synthetic private locality" not in repr(body) + str(catalog) + caplog.text
    assert len(calls) == 1 and not coordinator.async_login.await_count
    service["visible"] = False
    assert not button.available and management_catalog(hass, entry.entry_id)["selected"]["comfort_scope"] is None


@pytest.mark.parametrize(("kind", "status"), [("challenge", 409), ("pause", 503), ("timeout", 404), ("unknown", 404)])
async def test_private_read_stops_on_verification_provider_pause_or_unusable_data(hass_client, comfort, kind, status):
    entry, coordinator, _, _, _, calls, control = comfort
    if kind == "challenge":
        control["packet"] = challenge(ROOT)
    elif kind == "unknown":
        control["packet"] = {"data": {ROOT: {"res": "OK"}}}
    else:
        async def hook():
            if kind == "pause":
                raise MyVerisureServiceBlockedError("Synthetic private failure")
            raise TimeoutError("Synthetic private failure")
        control["hook"] = hook
    path, headers = route(entry, coordinator)
    response = await (await hass_client()).post(path, headers=headers)
    assert response.status == status and response.headers["Cache-Control"] == "no-store"
    assert len(calls) == 1 and "Synthetic private" not in await response.text()


@pytest.mark.parametrize("revoked", ["owner", "service", "provider", "ha_token"])
async def test_competing_and_revoked_reads_cannot_publish(
    hass, hass_client, hass_read_only_access_token, comfort, revoked, monkeypatch,
):
    entry, coordinator, session, stored, service, calls, control = comfort
    path, headers = route(entry, coordinator)
    http = await hass_client()
    reader = await hass_client(hass_read_only_access_token)
    assert (await reader.post(path, headers=headers)).status == 403
    assert (await http.post(path, headers={"X-My-Verisure-Scope": "f" * 64})).status == 404
    assert (await http.post(path, headers=headers, json={"requested": "other"})).status == 400
    assert calls == []
    entered, finish = asyncio.Event(), asyncio.Event()

    async def hook():
        entered.set()
        await finish.wait()
    control["hook"] = hook
    pending = asyncio.create_task(http.post(path, headers=headers))
    try:
        await asyncio.wait_for(entered.wait(), 5)
        assert (await http.post(path, headers=headers)).status == 404
        if revoked == "owner":
            stored["role"] = "MEMBER"
        elif revoked == "service":
            service["active"] = False
        elif revoked == "provider":
            coordinator.get_session_hash.return_value = session.hash_token = "new-synthetic-session"
        else:
            monkeypatch.setattr(hass.auth, "async_get_refresh_token", lambda token_id: None)
    finally:
        finish.set()
    response = await pending
    assert response.status == 404 and response.headers["Cache-Control"] == "no-store"
    assert "forecast" not in await response.text() and len(calls) == 1
