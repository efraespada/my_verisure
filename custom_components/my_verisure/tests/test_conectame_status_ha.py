"""Exercise the shared installation link and authenticated Conéctame read."""

# flake8: noqa: F811

import asyncio
from unittest.mock import Mock

import pytest
from homeassistant.exceptions import HomeAssistantError
from homeassistant.setup import async_setup_component

from custom_components.my_verisure.conectame_status_entities import ConectameStatusButton
from custom_components.my_verisure.core.api import management_client
from custom_components.my_verisure.core.api.management_client import ManagementClient
from custom_components.my_verisure.core.application.exceptions import MyVerisureServiceBlockedError
from custom_components.my_verisure.core.const import DOMAIN
from custom_components.my_verisure.core.tests.unit.test_inbox_read_state_client import challenge
from custom_components.my_verisure.integration import async_setup
from custom_components.my_verisure.management_websocket import management_catalog
from custom_components.my_verisure.private_installation_entities import async_discover_private_installation_link
from .test_management_services import admin, installation  # noqa:F401


ROOT = "xSGetUnprotectedHomeConf"


@pytest.fixture
async def status_read(hass, installation, monkeypatch):
    entry, _, coordinator, _ = installation
    stored = coordinator.data["detailed_installation"]["installation"]
    service = {"id_service": "82", "visible": True, "active": True}
    stored["services"].append(service)
    session = Mock(hash_token="session", get_current_session_data=Mock(return_value={"user": "synthetic-owner"}))
    client = ManagementClient(session)
    coordinator.composition_root.get.return_value = client
    calls = []
    control = {}

    async def execute(query, variables, headers):
        calls.append(query)
        assert query == "query xSGetUnprotectedHomeConf($numinst: String!) { xSGetUnprotectedHomeConf(numinst: $numinst) { status } }"
        assert variables == {"numinst": "test"}
        assert headers["numinst"] == "test" and "Security" not in headers
        if hook := control.get("hook"):
            await hook()
        return control.get("packet", {"data": {ROOT: {"status": "PENDING", "deviceStatus": "ENABLED",
            "devices": [{"uuid": "synthetic-private-device"}], "geofencing": {"address": "synthetic-private-address"},
        }}})

    monkeypatch.setattr(management_client, "_POLL_SECONDS", 0)
    monkeypatch.setattr(client, "_execute_query_direct", execute)
    assert await async_setup_component(hass, "http", {})
    assert await async_setup(hass, {})
    return entry, coordinator, session, stored, service, calls, control


def route(entry, coordinator):
    return f"/api/my_verisure/conectame_status/{entry.entry_id}", {
        "X-My-Verisure-Scope": coordinator.conectame_status_scope().binding,
    }


async def test_device_link_and_panel_open_the_same_explicit_private_read(
    hass, hass_client, admin, status_read, monkeypatch, caplog,
):
    entry, coordinator, _, _, service, calls, _ = status_read
    messages = Mock()
    monkeypatch.setattr("custom_components.my_verisure.private_installation_entities.async_create", messages)
    hass.config.language = "es"
    buttons = []
    async_discover_private_installation_link(entry, buttons.extend, ConectameStatusButton)
    [button] = buttons
    button.hass = hass
    button.async_set_context(admin)
    await button.async_press()
    assert button.available and not button.extra_state_attributes
    assert messages.call_args.kwargs["title"] == "Estado del servicio Conéctame"
    assert messages.call_args.args[1].endswith("#conectame-status)") and calls == []

    path, headers = route(entry, coordinator)
    scope = headers["X-My-Verisure-Scope"]
    assert scope not in messages.call_args.args[1]
    assert management_catalog(hass, entry.entry_id)["selected"]["conectame_status_scope"] == scope
    with caplog.at_level("DEBUG"):
        response = await (await hass_client()).post(path, headers=headers)
        result = await response.json()
    assert response.status == 200 and response.headers["Cache-Control"] == "no-store"
    assert result.pop("received_at") > 0
    assert result == {"entry_id": entry.entry_id, "scope": scope, "status": "pending"}
    assert "synthetic-private-" not in caplog.text + repr(result)
    assert not hass.services.has_service(DOMAIN, "read_conectame_status")
    assert len(calls) == 1 and not coordinator.async_login.await_count

    service["visible"] = False
    assert not button.available
    with pytest.raises(HomeAssistantError):
        await button.async_press()


@pytest.mark.parametrize(("kind", "status"), [("challenge", 409), ("blocked", 503), ("timeout", 404), ("malformed", 404)])
async def test_provider_errors_do_not_start_sms_or_retry(hass_client, status_read, kind, status):
    entry, coordinator, _, _, _, calls, control = status_read
    if kind == "challenge":
        control["packet"] = challenge(ROOT)
    elif kind == "malformed":
        control["packet"] = {"data": {ROOT: []}}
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
async def test_concurrent_reads_and_revocation_cannot_publish_the_status(
    hass_client, hass_read_only_access_token, hass_admin_user, status_read, revocation,
):
    entry, coordinator, session, stored, service, calls, control = status_read
    path, headers = route(entry, coordinator)
    http = await hass_client()
    non_admin = await hass_client(hass_read_only_access_token)
    assert (await non_admin.post(path, headers=headers)).status == 403
    assert (await http.post(path, headers={"X-My-Verisure-Scope": "f" * 64})).status == 404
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
        elif revocation == "service":
            service["active"] = False
        elif revocation == "transport":
            session.hash_token = "new-session"
        else:
            hass_admin_user.is_active = False
    finally:
        finish.set()
    response = await pending
    assert response.status == 404 and "pending" not in await response.text() and len(calls) == 1
