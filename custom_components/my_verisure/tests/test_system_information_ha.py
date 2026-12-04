"""Verify native discovery and private transport with a synthetic installation."""

# flake8: noqa: F811

import asyncio
from unittest.mock import Mock

import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.exceptions import HomeAssistantError
from homeassistant.setup import async_setup_component

from custom_components.my_verisure.core.api import management_client
from custom_components.my_verisure.core.api.management_client import ManagementClient
from custom_components.my_verisure.core.application.exceptions import MyVerisureServiceBlockedError
from custom_components.my_verisure.core.const import DOMAIN
from custom_components.my_verisure.core.tests.unit.test_inbox_read_state_client import challenge
from custom_components.my_verisure.integration import async_setup
from custom_components.my_verisure.management_websocket import management_catalog
from custom_components.my_verisure.private_installation_entities import async_discover_private_installation_link
from custom_components.my_verisure.system_information_entities import SystemInformationButton
from .test_management_services import admin, installation  # noqa:F401


ROOT = "xSGetSystemInformation"


@pytest.fixture
async def information(hass, installation, monkeypatch):
    entry, _, coordinator, _ = installation
    stored = coordinator.data["detailed_installation"]["installation"]
    service = {"id_service": "94", "visible": True, "active": True}
    stored["services"].append(service)
    session = Mock(hash_token="session", get_current_session_data=Mock(return_value={"user": "synthetic-owner"}))
    client = ManagementClient(session)
    coordinator.composition_root.get.return_value = client
    calls = []
    control = {}

    async def execute(query, variables, headers):
        calls.append(query)
        assert query == ("query xSGetSystemInformation($numinst: String!) { xSGetSystemInformation(numinst: $numinst) "
                         "{ res systemInfo { panelVersion panelType installationDate } } }")
        assert variables == {"numinst": "test"}
        assert headers["numinst"] == "test" and "Security" not in headers
        if hook := control.get("hook"):
            await hook()
        return control.get("packet", {"data": {ROOT: {"res": "OK", "systemInfo": {
            "panelType": "<b>Synthetic panel</b>", "panelVersion": "1.02", "installationDate": "13/02/2025",
            "address": "synthetic-private-address", "name": "synthetic-private-name",
        }}}})

    monkeypatch.setattr(management_client, "_POLL_SECONDS", 0)
    monkeypatch.setattr(client, "_execute_query_direct", execute)
    assert await async_setup_component(hass, "http", {})
    assert await async_setup(hass, {})
    return entry, coordinator, session, stored, service, calls, control


def route(entry, coordinator):
    scope = coordinator.system_information_scope()
    return f"/api/my_verisure/system_information/{entry.entry_id}", {"X-My-Verisure-Scope": scope.binding}


async def test_link_discovered_when_entry_loads_and_opens_same_private_view(
    hass, hass_client, admin, information, monkeypatch, caplog,
):
    entry, coordinator, _, _, service, calls, _ = information
    messages = Mock()
    monkeypatch.setattr("custom_components.my_verisure.private_installation_entities.async_create", messages)
    hass.config.language = "es"
    entry._async_set_state(hass, ConfigEntryState.SETUP_IN_PROGRESS, None)
    buttons = []
    async_discover_private_installation_link(entry, buttons.extend, SystemInformationButton)
    assert buttons == []
    entry._async_set_state(hass, ConfigEntryState.LOADED, None)
    [button] = buttons
    coordinator.async_update_listeners()
    assert len(buttons) == 1
    button.hass = hass
    button.async_set_context(admin)
    assert button.available and not button.extra_state_attributes
    await button.async_press()
    assert messages.call_args.kwargs["title"] == "Información del sistema Verisure"
    assert messages.call_args.args[1].endswith("#system-information)") and calls == []

    path, headers = route(entry, coordinator)
    assert headers["X-My-Verisure-Scope"] not in messages.call_args.args[1]
    assert management_catalog(hass, entry.entry_id)["selected"]["system_information_scope"] == headers["X-My-Verisure-Scope"]
    with caplog.at_level("DEBUG"):
        response = await (await hass_client()).post(path, headers=headers)
        view = await response.json()
    assert response.status == 200 and response.headers["Cache-Control"] == "no-store"
    assert view == {"entry_id": entry.entry_id, "scope": headers["X-My-Verisure-Scope"], "information": {
        "panel_type": "<b>Synthetic panel</b>", "panel_version": "1.02", "installation_date": "13/02/2025",
    }}
    assert "synthetic-private-" not in caplog.text + repr(view) and "Synthetic panel" not in caplog.text
    assert "Synthetic panel" not in repr(management_catalog(hass, entry.entry_id))
    assert len(calls) == 1 and not coordinator.async_login.await_count and not hass.services.has_service(DOMAIN, "read_system_information")
    service["visible"] = False
    assert not button.available
    with pytest.raises(HomeAssistantError):
        await button.async_press()


@pytest.mark.parametrize(("kind", "status"), [("challenge", 409), ("blocked", 503), ("timeout", 404), ("malformed", 404)])
async def test_provider_errors_end_the_read_without_retry(hass_client, information, kind, status):
    entry, coordinator, _, _, _, calls, control = information
    if kind == "challenge":
        control["packet"] = challenge(ROOT)
    elif kind == "malformed":
        control["packet"] = {"data": {ROOT: {"res": "OK", "systemInfo": []}}}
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


@pytest.mark.parametrize("revocation", ["role", "service", "transport", "admin"])
async def test_concurrent_or_revoked_read_cannot_publish_stale_information(
    hass_client, hass_read_only_access_token, hass_admin_user, information, revocation,
):
    entry, coordinator, session, stored, service, calls, control = information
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
        elif revocation == "service":
            service["active"] = False
        elif revocation == "transport":
            session.hash_token = "new-session"
        else:
            hass_admin_user.is_active = False
    finally:
        finish.set()
    response = await pending
    assert response.status == 404 and "Synthetic panel" not in await response.text() and len(calls) == 1
