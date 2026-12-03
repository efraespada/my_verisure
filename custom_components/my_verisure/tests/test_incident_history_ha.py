"""Verify the installation control and request through Home Assistant."""

# flake8: noqa: F811

import asyncio
import logging
from unittest.mock import Mock

import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import Context
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr
from homeassistant.setup import async_setup_component

from custom_components.my_verisure.core.api import management_client
from custom_components.my_verisure.core.api.management_client import ManagementClient
from custom_components.my_verisure.core.application.exceptions import MyVerisureServiceBlockedError
from custom_components.my_verisure.core.application.management import ManagementError
from custom_components.my_verisure.core.const import CONF_MANAGEMENT_ENABLED, DOMAIN
from custom_components.my_verisure.core.tests.unit.test_inbox_read_state_client import challenge
from custom_components.my_verisure.history_management_entities import async_discover_history_reads
from custom_components.my_verisure.integration import async_setup
from custom_components.my_verisure.management_websocket import management_catalog
from .test_management_services import admin, installation  # noqa:F401

ROOT = "xSSmartNotificationsIncidenceList"
DETAIL_ROOT = "xSSmartNotificationsIncidence"
HEADER = "X-My-Verisure-Scope"
SELECTION_HEADER = "X-My-Verisure-Incident"
GRANT = {"id_service": "520", "active": True, "visible": True}
ROW = {"incidenceNumber": "synthetic-provider-number", "date": 1790000000, "open": False, "contactPhone": "synthetic-private"}
DETAIL_NUMBER = 4172
DETAIL_ROWS = [
    {"incidenceNumber": DETAIL_NUMBER, "incidenceDate": 1780000000, "date": 1780000003,
     "template": "F1-Intrusion", "userName": "synthetic-private"},
    {"incidenceNumber": str(DETAIL_NUMBER), "incidenceDate": "1780000000", "date": 1780000060,
     "template": "F2-Close-Incident", "mediaId": "synthetic-private"},
]


@pytest.fixture
async def incident_fixture(hass, installation, monkeypatch):
    entry, _, coordinator, _ = installation
    stored = coordinator.data["detailed_installation"]["installation"]
    stored["services"].append(GRANT.copy())
    session = Mock(hash_token="session", get_current_session_data=Mock(return_value={"user": "synthetic"}))
    client = ManagementClient(session)
    coordinator.composition_root.get.return_value = client
    calls = []
    behavior = {}

    async def execute(query, variables, headers):
        calls.append(query)
        assert headers["numinst"] == "test" and "Security" not in headers
        if hook := behavior.get("hook"):
            await hook()
        if query.startswith("query xSSmartNotificationsIncidence("):
            assert query == (
                "query xSSmartNotificationsIncidence($numinst: String!, $incidenceNumber: Int!) { "
                "xSSmartNotificationsIncidence(numinst: $numinst, incidenceNumber: $incidenceNumber) "
                "{ template incidenceNumber incidenceDate date } }"
            )
            assert variables == {"numinst": "test", "incidenceNumber": DETAIL_NUMBER}
            return behavior.get("detail", {"data": {DETAIL_ROOT: DETAIL_ROWS}})
        assert query == (
            "query xSSmartNotificationsIncidenceList($numinst: String!) { "
            "xSSmartNotificationsIncidenceList(numinst: $numinst) { incidences { date incidenceNumber open } } }"
        )
        assert variables == {"numinst": "test"}
        return behavior.get("packet", {"data": {ROOT: {"incidences": [ROW]}}})

    monkeypatch.setattr(management_client, "_POLL_SECONDS", 0)
    monkeypatch.setattr(client, "_execute_query_direct", execute)
    assert await async_setup_component(hass, "http", {})
    assert await async_setup(hass, {})
    yield entry, coordinator, session, stored, calls, behavior
    if timer := coordinator.__dict__.pop("_incident_expiry_timer", None):
        timer.cancel()


def path(entry_id):
    return f"/api/my_verisure/incident_history/{entry_id}"


def incident_scope(hass, entry):
    return management_catalog(hass, entry.entry_id)["selected"]["incident_history_scope"]


@pytest.mark.parametrize("language, title", [("en", "Verisure incident history"), ("es", "Historial de incidencias de Verisure")])
async def test_native_link_uses_the_same_private_one_request_view(hass, hass_client, admin, incident_fixture, language, title, monkeypatch, caplog):
    entry, coordinator, _, _, calls, _ = incident_fixture
    scope = incident_scope(hass, entry)
    hass.config.language = language
    notify = Mock()
    monkeypatch.setattr("custom_components.my_verisure.history_management_entities.async_create", notify)
    buttons = []
    async_discover_history_reads(hass, entry, buttons.extend)
    [button] = [item for item in buttons if item.source == "incidents"]
    button.hass = hass
    button.async_set_context(admin)
    await button.async_press()
    assert f"/my-verisure?config_entry_id={entry.entry_id}#incident-history" in notify.call_args.args[1]
    assert notify.call_args.kwargs["title"] == title and not calls
    assert scope not in notify.call_args.args[1]
    assert button.available and button.extra_state_attributes == {}
    client = await hass_client()
    with caplog.at_level(logging.DEBUG):
        response = await client.post(path(entry.entry_id), headers={HEADER: scope})
        answer = await response.json()
    assert response.status == 200 and response.headers["Cache-Control"] == "no-store"
    assert answer == {"entry_id": entry.entry_id, "scope": scope, "incidents": [
        {"date": 1790000000, "open": False, "reference": None},
    ], "omitted": 0}
    assert len(calls) == 1
    coordinator.async_login.assert_not_awaited()
    assert not hass.services.has_service(DOMAIN, "list_incident_history")
    for discarded in ("synthetic-private", "synthetic-provider-number"):
        assert discarded not in caplog.text and discarded not in repr(answer)
    assert "1790000000" not in repr(management_catalog(hass, entry.entry_id))


async def test_discovery_and_requests_require_positive_current_authority(
    hass, hass_client, hass_read_only_access_token, hass_read_only_user, admin, incident_fixture,
):
    entry, coordinator, _, stored, calls, _ = incident_fixture
    grant = stored["services"][-1]
    grant["visible"] = False
    entry._async_set_state(hass, ConfigEntryState.SETUP_IN_PROGRESS, None)
    buttons = []
    async_discover_history_reads(hass, entry, buttons.extend)
    assert all(button.source != "incidents" for button in buttons)
    grant["visible"] = True
    entry._async_set_state(hass, ConfigEntryState.LOADED, None)
    coordinator.async_update_listeners()
    [button] = [item for item in buttons if item.source == "incidents"]
    button.hass = hass
    http = await hass_client()
    readonly = await hass_client(hass_read_only_access_token)
    scope = incident_scope(hass, entry)
    endpoint = path(entry.entry_id)
    assert (await readonly.post(endpoint, headers={HEADER: scope})).status == 403
    assert (await http.post(endpoint, headers={HEADER: "0" * 64})).status == 404
    assert (await http.post(endpoint, headers={HEADER: scope}, json={"numinst": "other"})).status == 400
    for context in (Context(), Context(user_id=admin.user_id, parent_id="fixture"), Context(user_id=hass_read_only_user.id)):
        button.async_set_context(context)
        with pytest.raises(HomeAssistantError):
            await button.async_press()
    with pytest.raises(ManagementError):
        await coordinator.async_read_incident_history(scope, "synthetic", lambda: False)
    grant["active"] = False
    assert incident_scope(hass, entry) is None and not button.available
    assert (await http.post(endpoint, headers={HEADER: scope})).status == 404
    assert not calls


@pytest.mark.parametrize("revoked", ["owner", "session", "service", "device", "management", "admin"])
async def test_competing_read_and_revoked_pending_response_are_rejected(hass, hass_client, hass_admin_user, incident_fixture, revoked):
    entry, coordinator, _, stored, calls, behavior = incident_fixture
    scope = incident_scope(hass, entry)
    pending = asyncio.Event()
    release = asyncio.Event()

    async def hold():
        pending.set()
        await release.wait()

    behavior["hook"] = hold
    client = await hass_client()
    request = asyncio.create_task(client.post(path(entry.entry_id), headers={HEADER: scope}))
    try:
        await asyncio.wait_for(pending.wait(), timeout=5)
        assert (await client.post(path(entry.entry_id), headers={HEADER: scope})).status == 404
        if revoked == "owner":
            stored["role"] = "MEMBER"
        elif revoked == "session":
            coordinator.get_session_hash.return_value = "different"
        elif revoked == "service":
            stored["services"][-1]["visible"] = False
        elif revoked == "device":
            registry = dr.async_get(hass)
            device = registry.async_get_device(identifiers={(DOMAIN, entry.entry_id)})
            assert device is not None
            registry.async_update_device(device.id, disabled_by=dr.DeviceEntryDisabler.USER)
        elif revoked == "management":
            hass.config_entries.async_update_entry(entry, options={CONF_MANAGEMENT_ENABLED: False})
        else:
            hass_admin_user.is_active = False
    finally:
        release.set()
    answer = await request
    assert answer.status == 404 and "1790000000" not in await answer.text()
    assert len(calls) == 1


@pytest.mark.parametrize("outcome, status", [("challenge", 409), ("pause", 503), ("timeout", 404), ("invalid", 404)])
async def test_provider_failures_are_generic_and_never_request_sms_or_replay(hass, hass_client, incident_fixture, outcome, status):
    entry, _, _, _, calls, behavior = incident_fixture
    if outcome == "challenge":
        behavior["packet"] = challenge(ROOT)
    elif outcome == "invalid":
        behavior["packet"] = {"data": {ROOT: {"incidences": None}}}
    else:
        async def fail():
            error = TimeoutError if outcome == "timeout" else MyVerisureServiceBlockedError
            raise error("synthetic-private")
        behavior["hook"] = fail
    client = await hass_client()
    answer = await client.post(path(entry.entry_id), headers={HEADER: incident_scope(hass, entry)})
    assert answer.status == status and answer.headers["Cache-Control"] == "no-store"
    assert "synthetic-private" not in await answer.text()
    assert len(calls) == 1


async def select_incident(client, entry, scope, behavior):
    behavior["packet"] = {"data": {ROOT: {"incidences": [
        {"incidenceNumber": DETAIL_NUMBER, "date": 1780000000, "open": True},
    ]}}}
    result = await client.post(path(entry.entry_id), headers={HEADER: scope})
    assert result.status == 200
    [row] = (await result.json())["incidents"]
    reference = row["reference"]
    assert len(reference) == 32 and str(DETAIL_NUMBER) != reference
    return reference


async def test_selected_detail_is_one_private_read_in_the_same_browser_session(
    hass, hass_client, hass_admin_user, admin, incident_fixture, caplog,
):
    entry, _, _, _, calls, behavior = incident_fixture
    scope = incident_scope(hass, entry)
    http = await hass_client()
    reference = await select_incident(http, entry, scope, behavior)
    endpoint = f"/api/my_verisure/incident_detail/{entry.entry_id}"
    headers = {HEADER: scope, SELECTION_HEADER: reference}
    admin_user = await hass.auth.async_get_user(admin.user_id)
    assert admin_user is not None
    for user in [hass_admin_user, admin_user]:
        another_session = await hass.auth.async_create_refresh_token(user, client_id="http://fixture.local")
        another_http = await hass_client(hass.auth.async_create_access_token(another_session))
        assert (await another_http.post(endpoint, headers=headers)).status == 404
    assert (await http.post(endpoint, headers={HEADER: scope})).status == 400
    assert (await http.post(endpoint + "?incidenceNumber=4172", headers=headers)).status == 400
    assert (await http.post(endpoint, headers={**headers, SELECTION_HEADER: "0" * 32})).status == 404
    assert len(calls) == 1
    with caplog.at_level(logging.DEBUG):
        response = await http.post(endpoint, headers=headers)
        result = await response.json()
    assert response.status == 200 and response.headers["Cache-Control"] == "no-store"
    assert result == {"entry_id": entry.entry_id, "scope": scope, "reference": reference, "incidence_date": 1780000000, "events": [
        {"date": 1780000060, "kind": "closed"}, {"date": 1780000003, "kind": "intrusion_signal"},
    ]}
    assert "synthetic-private" not in repr(result) and "synthetic-private" not in caplog.text
    assert reference not in repr(management_catalog(hass, entry.entry_id))
    assert len(calls) == 2


@pytest.mark.parametrize("invalidate", ["new_roster", "expiry", "provider_session", "service"])
async def test_obsolete_selection_stops_before_provider_dispatch(hass, hass_client, incident_fixture, invalidate):
    entry, coordinator, _, stored, calls, behavior = incident_fixture
    scope = incident_scope(hass, entry)
    http = await hass_client()
    reference = await select_incident(http, entry, scope, behavior)
    if invalidate == "new_roster":
        assert reference != await select_incident(http, entry, scope, behavior)
    elif invalidate == "expiry":
        coordinator._incident_selections.expire(hass.loop.time() + 300)
    elif invalidate == "provider_session":
        coordinator.get_session_hash.return_value = "new-provider-session"
    else:
        stored["services"][-1]["active"] = False
        assert incident_scope(hass, entry) is None
        stored["services"][-1]["active"] = True
        assert incident_scope(hass, entry) == scope
    before = len(calls)
    response = await http.post(f"/api/my_verisure/incident_detail/{entry.entry_id}", headers={
        HEADER: scope, SELECTION_HEADER: reference,
    })
    assert response.status == 404 and len(calls) == before


@pytest.mark.parametrize("outcome,status", [("expired", 404), ("challenge", 409), ("pause", 503), ("wrong-incident", 404)])
async def test_pending_detail_rechecks_expiry_and_never_replays_errors(hass, hass_client, incident_fixture, outcome, status):
    entry, coordinator, _, _, calls, behavior = incident_fixture
    scope = incident_scope(hass, entry)
    http = await hass_client()
    reference = await select_incident(http, entry, scope, behavior)
    if outcome == "expired":
        async def expire():
            coordinator._incident_selections.expire(hass.loop.time() + 300)
        behavior["hook"] = expire
    elif outcome == "pause":
        async def pause():
            raise MyVerisureServiceBlockedError("synthetic-private")
        behavior["hook"] = pause
    elif outcome == "challenge":
        behavior["detail"] = challenge(DETAIL_ROOT)
    else:
        behavior["detail"] = {"data": {DETAIL_ROOT: [{"incidenceNumber": 599, "date": 1780000000}]}}
    answer = await http.post(f"/api/my_verisure/incident_detail/{entry.entry_id}", headers={HEADER: scope, SELECTION_HEADER: reference})
    assert answer.status == status and answer.headers["Cache-Control"] == "no-store"
    assert "1780000000" not in await answer.text()
    assert len(calls) == 2
