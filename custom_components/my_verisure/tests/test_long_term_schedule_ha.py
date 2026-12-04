"""Verify that HA admits and serves the isolated long-term schedule read."""

# Imported shared pytest fixtures are intentionally shadowed.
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
from custom_components.my_verisure.core.application.exceptions import MyVerisureServiceBlockedError
from custom_components.my_verisure.core.const import CONF_MANAGEMENT_ENABLED, DOMAIN
from custom_components.my_verisure.core.tests.unit.test_inbox_read_state_client import challenge
from custom_components.my_verisure.core.tests.unit.test_long_term_schedule import schedule_row
from custom_components.my_verisure.integration import async_setup
from custom_components.my_verisure.long_term_schedule_entities import LongTermScheduleButton
from custom_components.my_verisure.management_websocket import management_catalog
from custom_components.my_verisure.private_installation_entities import async_discover_private_installation_link
from .test_management_services import admin, installation  # noqa:F401


ROOT = "xSLongTermSchedule"
HEADER = "X-My-Verisure-Scope"


def path(entry_id):
    return f"/api/my_verisure/long_term_schedule/{entry_id}"


@pytest.fixture
async def long_term_fixture(hass, installation, monkeypatch):
    entry, _, coordinator, _ = installation
    stored = coordinator.data["detailed_installation"]["installation"]
    service = {"id_service": "505", "visible": True, "active": True}
    stored["services"].append(service)
    session = Mock(hash_token="session", get_current_session_data=Mock(return_value={"user": "synthetic-owner"}))
    client = ManagementClient(session)
    coordinator.composition_root.get.return_value = client
    calls = []
    behavior = {}

    async def execute(query, variables, headers):
        calls.append((query, variables))
        assert query == "query xSLongTermSchedule($numinst: String!) { xSLongTermSchedule(numinst: $numinst) { res schedule { id startDate endDate startHour endHour interior exterior } } }"
        assert variables == {"numinst": "test"}
        assert headers["numinst"] == "test" and "Security" not in headers
        if hook := behavior.get("hook"):
            await hook()
        return behavior.get("packet", {"data": {ROOT: {
            "res": "OK", "schedule": schedule_row(phones=["synthetic-excluded-phone"]),
            "plan": {"contacts": ["synthetic-excluded-contact"]},
        }}})

    monkeypatch.setattr(management_client, "_POLL_SECONDS", 0)
    monkeypatch.setattr(client, "_execute_query_direct", execute)
    assert await async_setup_component(hass, "http", {})
    assert await async_setup(hass, {})
    return entry, coordinator, session, stored, service, calls, behavior


@pytest.mark.parametrize("language,title", [("en", "Long-term connection schedule"), ("es", "Programación de larga duración")])
async def test_catalog_and_native_link_have_no_dates_and_admin_reads_one_minimized_packet(
    hass, hass_client, admin, long_term_fixture, language, title, monkeypatch, caplog,
):
    entry, coordinator, _, _, _, calls, _ = long_term_fixture
    selected = management_catalog(hass, entry.entry_id)["selected"]
    scope = selected["long_term_schedule_scope"]
    assert len(scope) == 64 and not calls and "2027-03" not in repr(selected)
    hass.config.language = language
    notices = Mock()
    monkeypatch.setattr("custom_components.my_verisure.private_installation_entities.async_create", notices)
    buttons = []
    async_discover_private_installation_link(entry, buttons.extend, LongTermScheduleButton)
    [button] = buttons
    button.hass = hass
    assert button.available
    assert not button.extra_state_attributes
    with pytest.raises(HomeAssistantError):
        await button.async_press()
    button.async_set_context(admin)
    await button.async_press()
    message = notices.call_args.args[1]
    assert f"/my-verisure?config_entry_id={entry.entry_id}#long-term-schedule" in message
    assert scope not in message and notices.call_args.kwargs["title"] == title and not calls
    client = await hass_client()
    with caplog.at_level(logging.DEBUG):
        response = await client.post(path(entry.entry_id), headers={HEADER: scope})
        answer = await response.json()
    assert response.status == 200 and response.headers["Cache-Control"] == "no-store"
    assert answer == {"entry_id": entry.entry_id, "scope": scope, "schedule": {
        "start_date": "2027-03-27", "end_date": "2027-03-31", "start_time": "01:40", "end_time": "22:15",
        "interior": "ARM_NIGHT", "exterior": "ARM_PERIMETER",
    }}
    assert len(calls) == 1 and not coordinator.async_login.await_count
    assert "2027-03" not in repr(management_catalog(hass, entry.entry_id))
    assert "2027-03" not in caplog.text and "synthetic-excluded" not in repr(answer)
    assert not hass.services.has_service(DOMAIN, "read_long_term_schedule")


async def test_discovery_tracks_positive_service_505_without_defaulting_missing_entitlement(long_term_fixture):
    entry, coordinator, _, _, service, calls, _ = long_term_fixture
    buttons = []
    service["visible"] = False
    async_discover_private_installation_link(entry, buttons.extend, LongTermScheduleButton)
    assert not buttons
    service["visible"] = True
    coordinator.async_update_listeners()
    coordinator.async_update_listeners()
    assert len(buttons) == 1 and buttons[0].available
    service["active"] = False
    assert not buttons[0].available and not calls


async def test_unauthorized_requests_cannot_read_or_reuse_an_old_scope(
    hass_client, hass_client_no_auth, hass_read_only_access_token, long_term_fixture,
):
    entry, coordinator, _, _, _, calls, _ = long_term_fixture
    scope = coordinator.long_term_schedule_scope().binding
    regular = await hass_client(hass_read_only_access_token)
    unauthorized = await hass_client_no_auth()
    owner = await hass_client()
    requests = [
        (regular, path(entry.entry_id), {"headers": {HEADER: scope}}, 403),
        (unauthorized, path(entry.entry_id), {"headers": {HEADER: scope}}, 401),
        (owner, path(entry.entry_id), {"headers": {HEADER: "f" * 64}}, 404),
        (owner, path(entry.entry_id), {"headers": {HEADER: scope}, "json": {"private": "do-not-echo"}}, 400),
        (owner, path("foreign-entry"), {"headers": {HEADER: scope}}, 404),
    ]
    for http, route, kwargs, expected in requests:
        response = await http.post(route, **kwargs)
        assert response.status == expected and "do-not-echo" not in await response.text()
    assert not calls


@pytest.mark.parametrize("failure,status", [("empty", 200), ("verification", 409), ("blocked", 503), ("timeout", 404), ("malformed", 404)])
async def test_private_statuses_use_one_provider_request_without_replay(hass_client, long_term_fixture, failure, status):
    entry, coordinator, _, _, _, calls, behavior = long_term_fixture
    scope = coordinator.long_term_schedule_scope().binding
    if failure == "verification":
        behavior["packet"] = challenge(ROOT)
    elif failure in ("blocked", "timeout"):
        async def fail():
            if failure == "blocked":
                raise MyVerisureServiceBlockedError("synthetic-provider-only")
            raise TimeoutError("synthetic-provider-only")
        behavior["hook"] = fail
    else:
        value = {"res": "OK", "schedule": None} if failure == "empty" else {"res": "OK", "schedule": {"id": None}}
        behavior["packet"] = {"data": {ROOT: value}}
    client = await hass_client()
    response = await client.post(path(entry.entry_id), headers={HEADER: scope})
    assert response.status == status and response.headers["Cache-Control"] == "no-store" and len(calls) == 1
    if failure == "empty":
        assert await response.json() == {"entry_id": entry.entry_id, "scope": scope, "schedule": None}
    else:
        assert "synthetic-provider-only" not in await response.text()


@pytest.mark.parametrize("revoked", ["owner", "service", "session", "transport", "disabled", "device", "entry", "admin"])
async def test_scope_revocation_during_an_inflight_read_discards_the_result(
    hass, hass_client, hass_admin_user, long_term_fixture, revoked,
):
    entry, coordinator, session, stored, service, calls, behavior = long_term_fixture
    scope = coordinator.long_term_schedule_scope().binding
    entered, finish = asyncio.Event(), asyncio.Event()

    async def pause():
        entered.set()
        await finish.wait()
    behavior["hook"] = pause
    client = await hass_client()
    sending = asyncio.create_task(client.post(path(entry.entry_id), headers={HEADER: scope}))
    try:
        await asyncio.wait_for(entered.wait(), 5)
        assert (await client.post(path(entry.entry_id), headers={HEADER: scope})).status == 404
        if revoked == "owner":
            stored["role"] = "MEMBER"
        elif revoked == "service":
            service["active"] = False
        elif revoked == "session":
            coordinator.get_session_hash.return_value = "other-session"
        elif revoked == "transport":
            session.hash_token = "another-session"
        elif revoked == "disabled":
            hass.config_entries.async_update_entry(entry, options={CONF_MANAGEMENT_ENABLED: False})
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
    response = await sending
    assert response.status == 404 and "2027-03" not in await response.text() and len(calls) == 1
