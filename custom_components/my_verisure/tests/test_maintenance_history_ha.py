"""Exercise private completed visits through the native link and HA HTTP."""

# flake8: noqa: F811

import asyncio
from unittest.mock import Mock

import pytest
from homeassistant.setup import async_setup_component

from custom_components.my_verisure.core.api import management_client
from custom_components.my_verisure.core.api.management_client import ManagementClient
from custom_components.my_verisure.core.application.exceptions import MyVerisureServiceBlockedError
from custom_components.my_verisure.core.tests.unit.test_inbox_read_state_client import challenge
from custom_components.my_verisure.integration import async_setup
from custom_components.my_verisure.maintenance_history_entities import MaintenanceHistoryButton
from custom_components.my_verisure.management_websocket import management_catalog
from custom_components.my_verisure.private_installation_entities import async_discover_private_installation_link
from .test_management_services import admin, installation  # noqa:F401


ROOT = "xSGetMaintenanceHistory"


@pytest.fixture
async def history(hass, installation, monkeypatch):
    entry, _, coordinator, _ = installation
    stored = coordinator.data["detailed_installation"]["installation"]
    service = {"id_service": "95", "visible": True, "active": True}
    stored["services"].append(service)
    session = Mock(hash_token="session", get_current_session_data=Mock(return_value={"user": "synthetic-owner"}))
    client = ManagementClient(session)
    coordinator.composition_root.get.return_value = client
    calls = []
    control = {}

    async def execute(query, variables, headers, *, response_limit):
        calls.append(query)
        assert query == ("query xSGetMaintenanceHistory($numinst: String!) { xSGetMaintenanceHistory(numinst: $numinst) "
                         "{ res maintenances { maintenanceIndex date description technician } } }")
        assert variables == {"numinst": "test"}
        assert response_limit == 512 * 1024
        assert headers["numinst"] == "test" and "Security" not in headers
        if hook := control.get("hook"):
            await hook()
        return control.get("packet", {"data": {ROOT: {"res": "OK", "maintenances": [{
            "maintenanceIndex": 1, "date": "02/12/2026", "description": "<b>Synthetic private work</b>",
            "technician": "Synthetic private technician", "address": "Synthetic hidden address",
        }, None]}}})

    monkeypatch.setattr(management_client, "_POLL_SECONDS", 0)
    monkeypatch.setattr(client, "_execute_query_direct", execute)
    assert await async_setup_component(hass, "http", {})
    assert await async_setup(hass, {})
    return entry, coordinator, session, stored, service, calls, control


def route(entry, coordinator):
    return f"/api/my_verisure/maintenance_history/{entry.entry_id}", {
        "X-My-Verisure-Scope": coordinator.maintenance_history_scope().binding,
    }


async def test_native_link_uses_no_provider_request_and_one_private_read_returns_details(
    hass, hass_client, admin, history, monkeypatch, caplog,
):
    entry, coordinator, _, _, service, calls, _ = history
    messages = Mock()
    monkeypatch.setattr("custom_components.my_verisure.private_installation_entities.async_create", messages)
    hass.config.language = "es"
    buttons = []
    async_discover_private_installation_link(entry, buttons.extend, MaintenanceHistoryButton)
    [button] = buttons
    button.hass = hass
    button.async_set_context(admin)
    assert button.available and not button.extra_state_attributes
    await button.async_press()
    assert messages.call_args.kwargs["title"] == "Historial de mantenimiento de Verisure"
    assert messages.call_args.args[1].endswith("#maintenance-history)") and calls == []

    path, headers = route(entry, coordinator)
    scope = headers["X-My-Verisure-Scope"]
    assert scope not in messages.call_args.args[1]
    catalog = management_catalog(hass, entry.entry_id)["selected"]
    assert catalog["maintenance_history_scope"] == scope
    with caplog.at_level("DEBUG"):
        response = await (await hass_client()).post(path, headers=headers)
        view = await response.json()
    assert response.status == 200 and response.headers["Cache-Control"] == "no-store"
    assert view == {"entry_id": entry.entry_id, "scope": scope, "visits": [{
        "number": 1, "date": "02/12/2026", "description": "<b>Synthetic private work</b>",
        "technician": "Synthetic private technician",
    }], "omitted": 1}
    assert "Synthetic hidden address" not in repr(view)
    assert "Synthetic private" not in caplog.text + repr(catalog)
    assert len(calls) == 1 and not coordinator.async_login.await_count
    service["visible"] = False
    assert not button.available and management_catalog(hass, entry.entry_id)["selected"]["maintenance_history_scope"] is None


@pytest.mark.parametrize(("kind", "status"), [("challenge", 409), ("pause", 503), ("timeout", 404), ("unknown", 404)])
async def test_read_ends_without_retry_on_provider_error(hass_client, history, kind, status):
    entry, coordinator, _, _, _, calls, control = history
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


@pytest.mark.parametrize("revocation", ["role", "service", "provider", "ha_token"])
async def test_competing_and_revoked_reads_cannot_publish(
    hass, hass_client, hass_read_only_access_token, history, revocation, monkeypatch,
):
    entry, coordinator, session, stored, service, calls, control = history
    path, headers = route(entry, coordinator)
    http = await hass_client()
    reader = await hass_client(hass_read_only_access_token)
    assert (await reader.post(path, headers=headers)).status == 403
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
        elif revocation == "service":
            service["active"] = False
        elif revocation == "provider":
            session.hash_token = "new-session"
        else:
            monkeypatch.setattr(hass.auth, "async_get_refresh_token", lambda token_id: None)
    finally:
        finish.set()
    response = await pending
    assert response.status == 404 and "Synthetic private" not in await response.text() and len(calls) == 1
