"""Exercise the shared HA link, role admission and minimal real adapter query."""

# flake8: noqa: F811

import asyncio
from unittest.mock import Mock

import pytest
from homeassistant.exceptions import HomeAssistantError
from homeassistant.setup import async_setup_component

from custom_components.my_verisure.connected_camera_inventory_entities import ConnectedCameraInventoryButton
from custom_components.my_verisure.core.api import management_client
from custom_components.my_verisure.core.api.management_client import ManagementClient
from custom_components.my_verisure.core.application.exceptions import MyVerisureServiceBlockedError
from custom_components.my_verisure.core.const import DOMAIN
from custom_components.my_verisure.core.tests.unit.test_connected_camera_inventory import camera_fixture, camera_service
from custom_components.my_verisure.core.tests.unit.test_inbox_read_state_client import challenge
from custom_components.my_verisure.integration import async_setup
from custom_components.my_verisure.management_websocket import management_catalog
from custom_components.my_verisure.private_installation_entities import async_discover_private_installation_link
from .test_management_services import admin, installation  # noqa:F401


ROOT = "xSGetAllCameras"


@pytest.fixture
async def cameras(hass, installation, monkeypatch):
    entry, _, coordinator, _ = installation
    stored = coordinator.data["detailed_installation"]["installation"]
    service = {"id_service": "91", "visible": True, "active": True,
               **camera_service([{"key": "Samsung"}, {"key": "VC4 Camera"}, {"key": "Verisure Camera"}])}
    stored["services"].append(service)
    user = {"user": "synthetic-owner"}
    session = Mock(hash_token="session", get_current_session_data=Mock(return_value=user))
    client = ManagementClient(session)
    coordinator.composition_root.get.return_value = client
    calls = []
    control = {}

    async def execute(query, variables, headers):
        calls.append(query)
        assert query == ("query xSGetAllCameras($numinst: String!, $user: String!, $lang: String!, $userCameraTypes: [String]) "
                         "{ xSGetAllCameras(numinst: $numinst, user: $user, lang: $lang, userCameraTypes: $userCameraTypes) "
                         "{ res cameras { brand model alias serial config { name enabled } } "
                         "pir { type deviceId alias config { name enabled } } vc4 { type serial alias config { name enabled } } "
                         "verisure { type serial alias config { name enabled } } "
                         "arlo { catalog { brand model alias serial config { name enabled } } custom { brand model alias serial config { name enabled } } } } }")
        assert variables == {"numinst": "test", "user": "synthetic-owner", "lang": "es", "userCameraTypes": ["Samsung", "Verisure Camera"]}
        assert headers["numinst"] == "test" and "Security" not in headers
        if hook := control.get("hook"):
            await hook()
        return control.get("packet", {"data": {ROOT: camera_fixture()}})

    monkeypatch.setattr(management_client, "_POLL_SECONDS", 0)
    monkeypatch.setattr(client, "_execute_query_direct", execute)
    assert await async_setup_component(hass, "http", {})
    assert await async_setup(hass, {})
    return entry, coordinator, session, stored, service, user, calls, control


def route(entry, coordinator):
    return f"/api/my_verisure/connected_camera_inventory/{entry.entry_id}", {"X-My-Verisure-Scope": coordinator.camera_inventory_scope().binding}


@pytest.mark.parametrize("language,title", [("en", "Verisure camera inventory"), ("es", "Inventario de cámaras Verisure")])
async def test_native_link_uses_the_same_private_roster_without_requests_at_discovery(
    hass, hass_client, admin, cameras, monkeypatch, caplog, language, title,
):
    entry, coordinator, _, _, service, _, calls, _ = cameras
    messages = Mock()
    monkeypatch.setattr("custom_components.my_verisure.private_installation_entities.async_create", messages)
    hass.config.language = language
    service["visible"] = False
    buttons = []
    async_discover_private_installation_link(entry, buttons.extend, ConnectedCameraInventoryButton)
    assert not buttons and management_catalog(hass, entry.entry_id)["selected"]["camera_inventory_scope"] is None
    service["visible"] = True
    coordinator.async_update_listeners()
    [button] = buttons
    button.hass = hass
    button.async_set_context(admin)
    await button.async_press()
    path, headers = route(entry, coordinator)
    assert messages.call_args.kwargs["title"] == title and messages.call_args.args[1].endswith("#connected-camera-inventory)")
    assert headers["X-My-Verisure-Scope"] not in messages.call_args.args[1] and not calls and not button.extra_state_attributes
    with caplog.at_level("DEBUG"):
        response = await (await hass_client()).post(path, headers=headers)
        view = await response.json()
    assert response.status == 200 and response.headers["Cache-Control"] == "no-store"
    assert view["scope"] == headers["X-My-Verisure-Scope"] and view["entry_id"] == entry.entry_id
    assert view["families"][0]["cameras"][0]["alias"] == "<b>Patio</b>"
    assert "synthetic-private-" not in repr(view) + caplog.text and "synth-a" not in repr(view)
    assert "Patio" not in repr(management_catalog(hass, entry.entry_id)) + caplog.text
    assert len(calls) == 1 and not coordinator.async_login.await_count and not hass.services.has_service(DOMAIN, "read_connected_cameras")
    service["active"] = False
    assert not button.available
    with pytest.raises(HomeAssistantError):
        await button.async_press()


@pytest.mark.parametrize(("kind", "status", "count"), [
    ("challenge", 409, 1), ("blocked", 503, 1), ("timeout", 404, 1), ("malformed", 404, 1),
    ("nonstring-user", 404, 0), ("blank-user", 404, 0),
])
async def test_rejected_unverified_and_paused_reads_never_retry(hass_client, cameras, kind, status, count):
    entry, coordinator, _, _, _, user, calls, control = cameras
    if kind == "challenge":
        control["packet"] = challenge(ROOT)
    elif kind == "malformed":
        control["packet"] = {"data": {ROOT: {"res": "KO"}}}
    elif kind in ("blocked", "timeout"):
        async def hook():
            if kind == "blocked":
                raise MyVerisureServiceBlockedError("synthetic-private-failure")
            raise TimeoutError("synthetic-private-failure")
        control["hook"] = hook
    else:
        user["user"] = 1 if kind == "nonstring-user" else " "
    path, headers = route(entry, coordinator)
    response = await (await hass_client()).post(path, headers=headers)
    assert response.status == status and response.headers["Cache-Control"] == "no-store"
    assert len(calls) == count and "synthetic-private-" not in await response.text()


@pytest.mark.parametrize("revocation", ["role", "filter", "transport", "admin"])
async def test_revocation_or_concurrent_read_cannot_publish_stale_roster(
    hass_client, hass_read_only_access_token, hass_admin_user, cameras, revocation,
):
    entry, coordinator, session, stored, service, _, calls, control = cameras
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
        elif revocation == "filter":
            service.update(camera_service([{"key": "VC4 Camera"}]))
        elif revocation == "transport":
            session.hash_token = "new-session"
        else:
            hass_admin_user.is_active = False
    finally:
        finish.set()
    response = await pending
    assert response.status == 404 and "Patio" not in await response.text() and len(calls) == 1
