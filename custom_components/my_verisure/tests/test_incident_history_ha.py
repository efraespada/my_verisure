"""Verify the installation control and request through Home Assistant."""

# flake8: noqa: F811

import asyncio
from base64 import b64encode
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
from custom_components.my_verisure.core.application.exceptions import MyVerisureConnectionError, MyVerisureServiceBlockedError
from custom_components.my_verisure.core.application.incident_history import IncidentHistoryScope
from custom_components.my_verisure.core.application.management import ManagementContext, ManagementError
from custom_components.my_verisure.core.const import CONF_MANAGEMENT_ENABLED, DOMAIN
from custom_components.my_verisure.core.tests.image_fixtures import synthetic_jpeg_base64
from custom_components.my_verisure.core.tests.unit.test_inbox_read_state_client import challenge
from custom_components.my_verisure.core.tests.unit.test_remote_revision import INVENTED_PDF
from custom_components.my_verisure.history_management_entities import async_discover_history_reads
from custom_components.my_verisure.integration import async_setup
from custom_components.my_verisure.management_websocket import management_catalog
from .test_management_services import admin, installation  # noqa:F401

ROOT = "xSSmartNotificationsIncidenceList"
DETAIL_ROOT = "xSSmartNotificationsIncidence"
PHOTOS_ROOT = "xSSmartNotificationsThumbnail"
METADATA_ROOT = "xSSmartNotifThumbnailMetadata"
REPORT_ROOT = "xSSmartNotificationsIncidenceReport"
HEADER = "X-My-Verisure-Scope"
SELECTION_HEADER = "X-My-Verisure-Incident"
PHOTO_HEADER = "X-My-Verisure-Photo"
DETECTIONS_HEADER = "X-My-Verisure-Incident-Detections"
REPORT_HEADER = "X-My-Verisure-Incident-Report"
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

    async def execute(query, variables, headers, **options):
        calls.append(query)
        assert headers["numinst"] == "test" and "Security" not in headers
        if hook := behavior.get("hook"):
            await hook()
        if query.startswith("query mkSmartNotifThumbnailMetadata("):
            assert query == ("query mkSmartNotifThumbnailMetadata($eventId: String!) { xSSmartNotifThumbnailMetadata(eventId: $eventId) "
                             "{ res status eventId images { results { level type bbox { coordinateX coordinateY width height } } } } }")
            assert variables == {"eventId": "synthetic-provider-gallery"}
            assert options == {"response_limit": 64 * 1024}
            if hook := behavior.get("metadata_hook"):
                await hook()
            return behavior.get("metadata", {"data": {METADATA_ROOT: {
                "res": "OK", "status": "200", "eventId": "synthetic-provider-gallery",
                "images": [{"id": "test-internal-frame", "results": [{"level": "HIGH_SCORING", "type": "person",
                    "bbox": {"coordinateX": 1, "coordinateY": 1, "width": 1, "height": 1}}]}],
            }}})
        if query.startswith("query xSSmartNotificationsThumbnail("):
            assert query == "query xSSmartNotificationsThumbnail($mediaId: String!) { xSSmartNotificationsThumbnail(mediaId: $mediaId) { image type } }"
            assert variables == {"mediaId": "synthetic-provider-gallery"}
            return behavior.get("photos", {"data": {PHOTOS_ROOT: [{"image": synthetic_jpeg_base64(), "type": "jpg"}]}})
        if query.startswith("query xSSmartNotificationsIncidence("):
            assert query == (
                "query xSSmartNotificationsIncidence($numinst: String!, $incidenceNumber: Int!) { "
                "xSSmartNotificationsIncidence(numinst: $numinst, incidenceNumber: $incidenceNumber) "
                "{ template incidenceNumber incidenceDate date mediaId type zone modeDev userName userDeviceType interfaceType eventId } }"
            )
            assert variables == {"numinst": "test", "incidenceNumber": DETAIL_NUMBER}
            assert options == {"response_limit": 256 * 1024}
            return behavior.get("detail", {"data": {DETAIL_ROOT: DETAIL_ROWS}})
        if query.startswith("mutation xSSmartNotificationsIncidenceReport("):
            assert query == (
                "mutation xSSmartNotificationsIncidenceReport($numinst: String!, $incidenceNumber: Int!, $eventType: String!, "
                "$input: [SmartNotificationsIncidenceDescription!], $labelsInput: SmartNotificationsReportLabels) { "
                "xSSmartNotificationsIncidenceReport(numinst: $numinst, incidenceNumber: $incidenceNumber, "
                "eventType: $eventType, incidencesDescription: $input, labels: $labelsInput) { data } }"
            )
            assert variables == {"numinst": "test", "incidenceNumber": DETAIL_NUMBER, "eventType": "F2-Ocupacion", "input": [
                {"template": "F2-Contacts-round", "title": "Contacto con %CONTACTNAME%", "body": "Se llamó al contacto %CONTACTNUMBER%."},
                {"template": "F3-Guardian", "title": "Servicio de vigilancia", "body": "Se solicitó la intervención del servicio de vigilancia."},
            ]}
            assert options == {"response_limit": 4 * ((8 * 1024 * 1024 + 2) // 3) + 65536}
            return behavior.get("report", {"data": {REPORT_ROOT: {"data": b64encode(INVENTED_PDF).decode()}}})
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


async def select_report(client, entry, scope, behavior):
    reference = await select_incident(client, entry, scope, behavior)
    event = {"incidenceNumber": DETAIL_NUMBER, "incidenceDate": 1780000000, "date": 1780000060}
    behavior["detail"] = {"data": {DETAIL_ROOT: [
        {**event, "template": "F3-Guardian"},
        {**event, "template": "F2-Contacts-round", "contactName": "synthetic-private"},
        {**event, "template": "F2-Ocupacion"},
    ]}}
    result = await client.post(f"/api/my_verisure/incident_detail/{entry.entry_id}", headers={
        HEADER: scope, SELECTION_HEADER: reference,
    })
    assert result.status == 200
    body = await result.json()
    assert body.keys() == {"entry_id", "scope", "reference", "incidence_date", "events", "summary", "report_reference"}
    assert body["summary"] == {"stage": "responder_verification", "intrusion_confirmed": False}
    assert "synthetic-private" not in repr(body)
    report = body["report_reference"]
    assert len(report) == 32 and report != reference
    return {HEADER: scope, SELECTION_HEADER: reference, REPORT_HEADER: report}


async def test_report_only_downloads_after_an_explicit_authorized_request(
    hass, hass_client, hass_admin_user, hass_read_only_access_token, incident_fixture, caplog,
):
    entry, _, _, _, calls, behavior = incident_fixture
    scope = incident_scope(hass, entry)
    client = await hass_client()
    headers = await select_report(client, entry, scope, behavior)
    assert len(calls) == 2 and all(value.startswith("query") for value in calls)
    endpoint = f"/api/my_verisure/incident_occupancy_report/{entry.entry_id}"
    another_token = await hass.auth.async_create_refresh_token(hass_admin_user, client_id="http://fixture.local")
    another_client = await hass_client(hass.auth.async_create_access_token(another_token))
    readonly = await hass_client(hass_read_only_access_token)
    assert (await readonly.post(endpoint, headers=headers)).status == 403
    assert (await another_client.post(endpoint, headers=headers)).status == 404
    assert (await client.post(endpoint, headers={**headers, REPORT_HEADER: "0" * 32})).status == 404
    assert (await client.post(endpoint, headers={**headers, REPORT_HEADER: "bad"})).status == 400
    assert (await client.post(endpoint, headers=headers, json={"eventType": "F3-Cancelacion-Real"})).status == 400
    assert len(calls) == 2
    with caplog.at_level(logging.DEBUG):
        response = await client.post(endpoint, headers=headers)
    assert response.status == 200 and await response.read() == INVENTED_PDF
    assert response.headers["Content-Type"] == "application/pdf"
    assert response.headers["Cache-Control"] == "no-store"
    assert response.headers["Content-Disposition"] == 'attachment; filename="my-verisure-occupancy-report.pdf"'
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert len(calls) == 3 and calls[-1].startswith("mutation")
    assert "synthetic-private" not in caplog.text and headers[REPORT_HEADER] not in caplog.text


@pytest.mark.parametrize("outcome,status", [("challenge", 409), ("pause", 503), ("invalid-pdf", 404)])
async def test_report_errors_are_private_and_recovery_only_follows_another_click(hass, hass_client, incident_fixture, outcome, status):
    entry, _, _, _, calls, behavior = incident_fixture
    client = await hass_client()
    headers = await select_report(client, entry, incident_scope(hass, entry), behavior)
    endpoint = f"/api/my_verisure/incident_occupancy_report/{entry.entry_id}"
    if outcome == "challenge":
        behavior["report"] = challenge(REPORT_ROOT)
    elif outcome == "pause":
        async def pause():
            raise MyVerisureServiceBlockedError("synthetic-private")
        behavior["hook"] = pause
    else:
        behavior["report"] = {"data": {REPORT_ROOT: {"data": "https://synthetic-private.invalid/example.pdf"}}}
    failed = await client.post(endpoint, headers=headers)
    assert failed.status == status and failed.headers["Cache-Control"] == "no-store"
    assert "synthetic-private" not in await failed.text() and len(calls) == 3
    behavior.pop("report", None)
    behavior.pop("hook", None)
    recovered = await client.post(endpoint, headers=headers)
    assert recovered.status == 200 and await recovered.read() == INVENTED_PDF and len(calls) == 4


@pytest.mark.parametrize("revoke", ["expiry", "session", "grant"])
async def test_report_result_dies_with_the_lease_and_a_competing_request_cannot_enter(
    hass, hass_client, incident_fixture, revoke,
):
    entry, coordinator, session, stored, calls, behavior = incident_fixture
    client = await hass_client()
    scope = incident_scope(hass, entry)
    headers = await select_report(client, entry, scope, behavior)
    endpoint = f"/api/my_verisure/incident_occupancy_report/{entry.entry_id}"
    waiting, release = asyncio.Event(), asyncio.Event()

    async def hold():
        waiting.set()
        await release.wait()

    behavior["hook"] = hold
    request = asyncio.create_task(client.post(endpoint, headers=headers))
    try:
        await asyncio.wait_for(waiting.wait(), timeout=5)
        assert (await client.post(endpoint, headers=headers)).status == 404 and len(calls) == 3
        if revoke == "expiry":
            coordinator._incident_selections.expire(hass.loop.time() + 300)
        elif revoke == "session":
            coordinator.get_session_hash.return_value = session.hash_token = "new-session"
        else:
            stored["services"][-1]["active"] = False
    finally:
        release.set()
    rejected = await request
    assert rejected.status == 404 and INVENTED_PDF not in await rejected.read()
    assert (await client.post(endpoint, headers=headers)).status == 404 and len(calls) == 3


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
        {"date": 1780000060, "kind": "closed", "photo_reference": None},
        {"date": 1780000003, "kind": "intrusion_signal", "photo_reference": None},
    ], "summary": {"stage": "closed", "intrusion_confirmed": False}}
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


async def test_context_is_bounded_to_the_private_detail_and_uses_the_same_provider_request(hass, hass_client, incident_fixture, caplog):
    entry, _, _, _, calls, behavior = incident_fixture
    scope = incident_scope(hass, entry)
    client = await hass_client()
    reference = await select_incident(client, entry, scope, behavior)
    common = {"incidenceNumber": DETAIL_NUMBER, "incidenceDate": 1780000000, "date": 1780000060}
    behavior["detail"] = {"data": {DETAIL_ROOT: [
        {**common, "template": "F1-DX", "userDeviceType": "PC", "interfaceType": "KV", "userName": "synthetic-private-person"},
        {**common, "template": "F1-Intrusion", "zone": "YR09", "modeDev": "E_retardado", "area": "synthetic-private-room"},
        {**common, "template": "F2-Contacts-round", "eventId": "22", "contactName": "synthetic-private-contact"},
        {**common, "template": "F2-Verify-2"},
        {**common, "template": "F3-Cancelacion-Real", "incomingComment": "synthetic-private-comment"},
    ]}}
    with caplog.at_level(logging.DEBUG):
        response = await client.post(f"/api/my_verisure/incident_detail/{entry.entry_id}", headers={
            HEADER: scope, SELECTION_HEADER: reference,
        })
        result = await response.json()
    assert response.status == 200 and response.headers["Cache-Control"] == "no-store"
    assert result["summary"] == {"stage": "intrusion_confirmed", "intrusion_confirmed": True}
    assert [(event["kind"], event.get("context")) for event in result["events"]] == [
        ("confirmed_intrusion", None), ("verification", {"verification_method": "landline"}),
        ("contact_round", {"contact_position": 3}),
        ("intrusion_signal", {"device_family": "photo_detector", "entry_delay": True}),
        ("disarmed", {"credential": "pin", "interface": "keypad"}),
    ]
    assert all(phrase not in repr(result) + caplog.text for phrase in ("synthetic-private", "YR09", "E_retardado"))
    assert "contact_position" not in repr(management_catalog(hass, entry.entry_id))
    assert len(calls) == 2 and all(value.startswith("query") for value in calls)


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


async def select_photo(client, entry, scope, incident, behavior):
    behavior["detail"] = {"data": {DETAIL_ROOT: [
        {"incidenceNumber": DETAIL_NUMBER, "date": 1780000004, "template": "F1-Imagen-Fotodetector",
         "mediaId": "synthetic-provider-gallery"},
        {"incidenceNumber": DETAIL_NUMBER, "date": 1780000003, "template": "F3-Imagen-Informe",
         "mediaId": "synthetic-other-transport", "type": "MEDIA_PLATFORM"},
    ]}}
    answer = await client.post(f"/api/my_verisure/incident_detail/{entry.entry_id}", headers={
        HEADER: scope, SELECTION_HEADER: incident,
    })
    assert answer.status == 200 and "synthetic-provider-gallery" not in await answer.text()
    platform, still = (await answer.json())["events"]
    assert platform["photo_reference"] is None
    assert len(still["photo_reference"]) == 32
    return still["photo_reference"]


async def test_gallery_dispatches_once_only_after_reviewed_detail_with_current_browser_scope(
    hass, hass_client, hass_admin_user, incident_fixture, caplog,
):
    entry, _, _, _, calls, behavior = incident_fixture
    scope = incident_scope(hass, entry)
    http = await hass_client()
    incident = await select_incident(http, entry, scope, behavior)
    endpoint = f"/api/my_verisure/incident_images/{entry.entry_id}"
    headers = {HEADER: scope, SELECTION_HEADER: incident, PHOTO_HEADER: "0" * 32}
    assert (await http.post(endpoint, headers=headers)).status == 404
    assert len(calls) == 1
    photo = await select_photo(http, entry, scope, incident, behavior)
    another_session = await hass.auth.async_create_refresh_token(hass_admin_user, client_id="http://fixture.local")
    another_http = await hass_client(hass.auth.async_create_access_token(another_session))
    headers[PHOTO_HEADER] = photo
    assert (await another_http.post(endpoint, headers=headers)).status == 404
    assert (await http.post(endpoint, headers={**headers, HEADER: "a" * 64})).status == 404
    assert (await http.post(endpoint, headers=headers, json={"mediaId": "synthetic-provider-gallery"})).status == 400
    assert len(calls) == 2
    with caplog.at_level(logging.DEBUG):
        response = await http.post(endpoint, headers=headers)
        body = await response.json()
    assert response.status == 200 and response.headers["Cache-Control"] == "no-store"
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert body == {"entry_id": entry.entry_id, "scope": scope, "reference": incident, "photo": photo,
                    "images": [{"mime": "image/jpeg", "image": synthetic_jpeg_base64()}]}
    assert "synthetic-provider-gallery" not in caplog.text and synthetic_jpeg_base64() not in caplog.text
    assert photo not in repr(management_catalog(hass, entry.entry_id))
    newer = await select_photo(http, entry, scope, incident, behavior)
    assert newer != photo and len(calls) == 4
    assert (await http.post(endpoint, headers=headers)).status == 404
    assert len(calls) == 4


@pytest.mark.parametrize("outcome,status", [("expired", 404), ("challenge", 409), ("pause", 503), ("invalid-image", 404)])
async def test_gallery_uses_one_read_and_drops_expired_or_invalid_results(hass, hass_client, incident_fixture, outcome, status):
    entry, coordinator, _, _, calls, behavior = incident_fixture
    scope = incident_scope(hass, entry)
    http = await hass_client()
    incident = await select_incident(http, entry, scope, behavior)
    photo = await select_photo(http, entry, scope, incident, behavior)
    if outcome == "expired":
        async def expire():
            coordinator._incident_selections.expire(hass.loop.time() + 300)
        behavior["hook"] = expire
    elif outcome == "pause":
        async def pause():
            raise MyVerisureServiceBlockedError("synthetic-private")
        behavior["hook"] = pause
    elif outcome == "challenge":
        behavior["photos"] = challenge(PHOTOS_ROOT)
    else:
        behavior["photos"] = {"data": {PHOTOS_ROOT: [{"image": "invalid-image"}]}}
    response = await http.post(f"/api/my_verisure/incident_images/{entry.entry_id}", headers={
        HEADER: scope, SELECTION_HEADER: incident, PHOTO_HEADER: photo,
    })
    assert response.status == status and response.headers["Cache-Control"] == "no-store"
    assert "synthetic-private" not in await response.text()
    assert len(calls) == 3


async def test_gallery_detections_require_two_positive_grants_and_the_exact_browser_selection(
    hass, hass_client, hass_admin_user, incident_fixture,
):
    entry, _, _, stored, calls, behavior = incident_fixture
    scope = incident_scope(hass, entry)
    http = await hass_client()
    incident = await select_incident(http, entry, scope, behavior)
    photo = await select_photo(http, entry, scope, incident, behavior)
    endpoint = f"/api/my_verisure/incident_images/{entry.entry_id}"
    headers = {HEADER: scope, SELECTION_HEADER: incident, PHOTO_HEADER: photo, DETECTIONS_HEADER: "include"}
    assert management_catalog(hass, entry.entry_id)["selected"]["incident_photo_detections"] is False
    assert (await http.post(endpoint, headers=headers)).status == 404
    assert (await http.post(endpoint, headers={**headers, DETECTIONS_HEADER: "unexpected"})).status == 400
    stored["services"].append({"id_service": "529", "active": True, "visible": True})
    assert management_catalog(hass, entry.entry_id)["selected"]["incident_photo_detections"] is True
    another_session = await hass.auth.async_create_refresh_token(hass_admin_user, client_id="http://fixture.local")
    other_http = await hass_client(hass.auth.async_create_access_token(another_session))
    assert (await other_http.post(endpoint, headers=headers)).status == 404 and len(calls) == 2
    plain = await http.post(endpoint, headers={HEADER: scope, SELECTION_HEADER: incident, PHOTO_HEADER: photo})
    assert plain.status == 200 and "detections" not in await plain.json() and len(calls) == 3
    response = await http.post(endpoint, headers=headers)
    assert response.status == 200 and response.headers["Cache-Control"] == "no-store"
    result = await response.json()
    assert result["detections"] == {"state": "reported", "frames": [[
        {"kind": "person", "left": 25, "top": 25, "width": 50, "height": 50},
    ]]}
    assert len(result["images"]) == 1 and len(calls) == 5
    assert "synthetic-provider-gallery" not in repr(result) and "test-internal-frame" not in repr(result)


@pytest.mark.parametrize(("problem", "expected"), [
    ("wrong_event", "unavailable"), ("bad_payload", "unavailable"), ("challenge", "verification"),
    ("paused", "paused"), ("connection", "unavailable"), ("empty", "empty"), ("grant_lost", None), ("photos_failed", None),
])
async def test_metadata_failure_and_revocation_preserve_only_authorized_results(
    hass, hass_client, incident_fixture, problem, expected,
):
    entry, _, _, stored, calls, behavior = incident_fixture
    grant = {"id_service": "529", "active": True, "visible": True}
    stored["services"].append(grant)
    scope = incident_scope(hass, entry)
    http = await hass_client()
    incident = await select_incident(http, entry, scope, behavior)
    photo = await select_photo(http, entry, scope, incident, behavior)
    if problem == "photos_failed":
        behavior["photos"] = {"data": {PHOTOS_ROOT: [{"image": "invalid"}]}}
    elif problem == "empty":
        behavior["photos"] = {"data": {PHOTOS_ROOT: []}}
    elif problem == "wrong_event":
        behavior["metadata"] = {"data": {METADATA_ROOT: {"res": "OK", "eventId": "wrong", "images": []}}}
    elif problem == "bad_payload":
        behavior["metadata"] = {"data": {METADATA_ROOT: []}}
    elif problem == "challenge":
        behavior["metadata"] = challenge(METADATA_ROOT)
    else:
        async def hook():
            if problem == "paused":
                raise MyVerisureServiceBlockedError("synthetic-body")
            if problem == "connection":
                raise MyVerisureConnectionError("synthetic-body")
            grant["active"] = False
        behavior["metadata_hook"] = hook
    headers = {HEADER: scope, SELECTION_HEADER: incident, PHOTO_HEADER: photo, DETECTIONS_HEADER: "include"}
    response = await http.post(f"/api/my_verisure/incident_images/{entry.entry_id}", headers=headers)
    assert len(calls) == (3 if problem in {"empty", "photos_failed"} else 4)
    if expected is None:
        assert response.status == 404
        assert "images" not in await response.text()
    else:
        assert response.status == 200
        body = await response.json()
        assert bool(body["images"]) is (problem != "empty")
        assert body["detections"] == {"state": expected, "frames": []}


async def test_adapter_checks_image_metadata_authority_before_using_the_transport():
    context = ManagementContext("fixture", "SDVFAST", "permissions", {"520": {}})
    scope = IncidentHistoryScope.open(context, "session")
    guard = Mock()
    client = ManagementClient(Mock())
    with pytest.raises(ManagementError):
        await client.incident_images(context, scope, "synthetic-media", guard, include_detections=True)
    guard.assert_not_called()
