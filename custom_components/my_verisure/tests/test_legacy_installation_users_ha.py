"""Exercise the native link and authenticated HTTP account read."""

# Fixture names are intentionally shadowed by fixture parameters.
# flake8: noqa: F811

import asyncio
import logging
from unittest.mock import Mock

import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import Context
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.device_registry import DeviceEntryDisabler
from homeassistant.setup import async_setup_component

from custom_components.my_verisure.core.api import management_client
from custom_components.my_verisure.core.api.management_client import ManagementClient
from custom_components.my_verisure.core.application.management import ManagementError
from custom_components.my_verisure.core.const import DOMAIN
from custom_components.my_verisure.core.tests.unit.test_inbox_read_state_client import challenge
from custom_components.my_verisure.integration import async_setup
from custom_components.my_verisure.legacy_users_entities import async_discover_legacy_users
from custom_components.my_verisure.management_websocket import management_catalog
from .test_management_services import admin, installation  # noqa:F401

ROOT = "xSSecondUsers"
HEADER = "X-My-Verisure-Scope"


@pytest.fixture
async def legacy_fixture(hass, installation, monkeypatch):
    entry, _, coordinator, _ = installation
    stored = coordinator.data["detailed_installation"]["installation"]
    session = Mock(hash_token="session", get_current_session_data=Mock(return_value={"user": "invented-owner"}))
    client = ManagementClient(session)
    coordinator.composition_root.get.return_value = client
    calls = []
    behavior = {}

    async def execute(query, variables, headers):
        calls.append((query, variables))
        assert query == "query xSSecondUsers($numinst: String) { xSSecondUsers(numinst: $numinst) { res users { login installations { numinst } } } }"
        assert variables == {"numinst": "test"}
        assert headers["numinst"] == "test" and "Security" not in headers
        if hook := behavior.get("hook"):
            await hook()
        return behavior.get("packet", {"data": {ROOT: {"res": "OK", "users": [
            {"login": "invented-owner", "installations": [{"numinst": "test"}]},
            {"login": "invented <secondary>", "installations": [{"numinst": "test"}], "phone": "discard-this", "mail": "discard-this"},
            {"login": "invented foreign", "installations": [{"numinst": "other"}]},
            {"login": "invented unresolved", "installations": None},
        ]}}})

    monkeypatch.setattr(management_client, "_POLL_SECONDS", 0)
    monkeypatch.setattr(client, "_execute_query_direct", execute)
    assert await async_setup_component(hass, "http", {})
    assert await async_setup(hass, {})
    return entry, coordinator, client, stored, calls, behavior


def path(entry_id):
    return f"/api/my_verisure/legacy_users/{entry_id}"


@pytest.mark.parametrize("language, name", [("en", "Verisure secondary accounts"), ("es", "Cuentas secundarias de Verisure")])
async def test_exact_provider_read_from_private_catalog_and_native_installation_link(hass, hass_client, admin, legacy_fixture, language, name, monkeypatch, caplog):
    entry, coordinator, _, _, calls, _ = legacy_fixture
    state = management_catalog(hass, entry.entry_id)["selected"]
    scope = state["legacy_users_scope"]
    assert len(scope) == 64 and not calls
    hass.config.language = language
    notify = Mock()
    monkeypatch.setattr("custom_components.my_verisure.private_installation_entities.async_create", notify)
    buttons = []
    async_discover_legacy_users(entry, buttons.extend)
    [button] = buttons
    button.hass = hass
    assert button.available
    button.async_set_context(admin)
    await button.async_press()
    args, kwargs = notify.call_args
    assert f"/my-verisure?config_entry_id={entry.entry_id}#secondary-accounts" in args[1]
    assert scope not in args[1] and kwargs["title"] == name and not calls
    client = await hass_client()
    with caplog.at_level(logging.DEBUG):
        response = await client.post(path(entry.entry_id), headers={HEADER: scope})
        answer = await response.json()
    assert response.status == 200 and response.headers["Cache-Control"] == "no-store"
    assert answer == {"entry_id": entry.entry_id, "scope": scope, "users": ["invented <secondary>"], "omitted": 1}
    assert len(calls) == 1 and not coordinator.async_login.await_count
    assert "secondary>" not in repr(management_catalog(hass, entry.entry_id))
    assert "discard-this" not in repr(answer) and "invented <secondary>" not in caplog.text
    assert not hass.services.has_service(DOMAIN, "list_legacy_installation_users")


async def test_admin_only_strict_fields_and_revoked_entry(hass, hass_client, hass_client_no_auth, hass_read_only_access_token, hass_read_only_user, admin, legacy_fixture, monkeypatch):
    entry, _, _, stored, calls, _ = legacy_fixture
    scope = management_catalog(hass, entry.entry_id)["selected"]["legacy_users_scope"]
    admin_http = await hass_client()
    readonly_http = await hass_client(hass_read_only_access_token)
    unauth_http = await hass_client_no_auth()
    invalid = ((readonly_http, path(entry.entry_id), {"headers": {HEADER: scope}}, 403),
               (unauth_http, path(entry.entry_id), {"headers": {HEADER: scope}}, 401),
               (admin_http, path(entry.entry_id), {}, 400),
               (admin_http, path(entry.entry_id), {"headers": {HEADER: "wrong"}}, 400),
               (admin_http, path(entry.entry_id), {"headers": {HEADER: scope}, "json": {"login": "raw-private"}}, 400),
               (admin_http, path(entry.entry_id) + "?login=raw-private", {"headers": {HEADER: scope}}, 400),
               (admin_http, path(entry.entry_id), {"headers": {HEADER: "a" * 64}}, 404),
               (admin_http, path("foreign"), {"headers": {HEADER: scope}}, 404))
    for http, url, values, expected in invalid:
        answer = await http.post(url, **values)
        assert answer.status == expected and "raw-private" not in await answer.text()
    buttons = []
    async_discover_legacy_users(entry, buttons.extend)
    [button] = buttons
    button.hass = hass
    notice = Mock()
    monkeypatch.setattr("custom_components.my_verisure.private_installation_entities.async_create", notice)
    for ctx in (None, Context(), Context(parent_id="child", user_id=admin.user_id), Context(user_id="absent"), Context(user_id=hass_read_only_user.id)):
        button._context = ctx
        with pytest.raises(HomeAssistantError):
            await button.async_press()
    owner = await hass.auth.async_get_user(admin.user_id)
    assert owner is not None
    owner.is_active = False
    button.async_set_context(admin)
    with pytest.raises(HomeAssistantError):
        await button.async_press()
    owner.is_active = True
    stored["role"] = "MEMBER"
    assert not button.available
    with pytest.raises(HomeAssistantError):
        await button.async_press()
    assert not calls
    notice.assert_not_called()


@pytest.mark.parametrize("revoked", ["role", "session", "permissions", "device", "entry", "admin"])
async def test_pending_delivery_is_cancelled_and_competing_read_does_not_dispatch(hass, hass_client, hass_admin_user, legacy_fixture, revoked):
    entry, coordinator, _, stored, calls, behavior = legacy_fixture
    scope = management_catalog(hass, entry.entry_id)["selected"]["legacy_users_scope"]
    entered, finish = asyncio.Event(), asyncio.Event()

    async def wait():
        entered.set()
        await finish.wait()

    behavior["hook"] = wait
    client = await hass_client()
    sending = asyncio.create_task(client.post(path(entry.entry_id), headers={HEADER: scope}))
    await entered.wait()
    try:
        assert (await client.post(path(entry.entry_id), headers={HEADER: scope})).status == 404
        if revoked == "role":
            stored["role"] = "ADMIN"
        elif revoked == "session":
            coordinator.get_session_hash.return_value = "another-session"
        elif revoked == "permissions":
            stored["capabilities"] = "new-permissions"
        elif revoked == "device":
            registry = dr.async_get(hass)
            device = registry.async_get_device(identifiers={(DOMAIN, entry.entry_id)})
            assert device is not None
            registry.async_update_device(device.id, disabled_by=DeviceEntryDisabler.USER)
        elif revoked == "entry":
            entry._async_set_state(hass, ConfigEntryState.NOT_LOADED, None)
        else:
            hass_admin_user.is_active = False
    finally:
        finish.set()
    answer = await sending
    assert answer.status == 404 and "invented" not in await answer.text()
    assert len(calls) == 1


@pytest.mark.parametrize("failure, expected", [("challenge", 409), ("malformed", 404), ("timeout", 404)])
async def test_failures_terminate_without_replay_or_sms(hass, hass_client, legacy_fixture, failure, expected):
    entry, _, _, _, calls, behavior = legacy_fixture
    scope = management_catalog(hass, entry.entry_id)["selected"]["legacy_users_scope"]
    if failure == "challenge":
        behavior["packet"] = challenge(ROOT)
    elif failure == "malformed":
        behavior["packet"] = {"data": {ROOT: {"res": "OK"}}}
    else:
        async def timeout():
            raise TimeoutError("synthetic deadline")
        behavior["hook"] = timeout
    client = await hass_client()
    answer = await client.post(path(entry.entry_id), headers={HEADER: scope})
    assert answer.status == expected and answer.headers["Cache-Control"] == "no-store"
    assert len(calls) == 1


async def test_discovery_only_admits_supported_owner_and_tracks_changes(hass, legacy_fixture):
    entry, coordinator, _, stored, calls, _ = legacy_fixture
    added = []
    async_discover_legacy_users(Mock(runtime_data=object()), added.extend)
    stored["panel"] = "SDVECU"
    async_discover_legacy_users(entry, added.extend)
    assert not added and management_catalog(hass, entry.entry_id)["selected"]["legacy_users_scope"] is None
    stored["panel"] = "SDVFSW"
    coordinator.async_update_listeners()
    coordinator.async_update_listeners()
    assert len(added) == 1 and added[0].available
    with pytest.raises(ManagementError):
        await coordinator.async_read_legacy_users(coordinator.legacy_users_scope().binding, lambda: False)
    assert not calls
