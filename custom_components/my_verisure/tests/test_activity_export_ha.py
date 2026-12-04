"""Verify the actual private HTTP attachment and one bounded Verisure read."""

# flake8: noqa: F811

import asyncio
from unittest.mock import Mock

from homeassistant.setup import async_setup_component
import pytest

from custom_components.my_verisure.core.api.management_client import ManagementClient
from custom_components.my_verisure.core.application.exceptions import MyVerisureServiceBlockedError
from custom_components.my_verisure.core.application.management import ManagementAction
from custom_components.my_verisure.core.tests.unit.test_inbox_read_state_client import challenge
from custom_components.my_verisure.integration import async_setup
from custom_components.my_verisure.management_websocket import management_catalog
from .test_management_services import _call, admin, installation  # noqa:F401


ROOT = "xSActV2"
RECEIPT = "X-My-Verisure-Activity-Receipt"
INSTANCE = "X-My-Verisure-Activity-Instance"
SCOPE = "X-My-Verisure-Scope"


@pytest.fixture
async def export_session(hass, installation, monkeypatch):
    entry, _, coordinator, _ = installation
    stored = coordinator.data["detailed_installation"]["installation"]
    service = {"id_service": "506", "visible": True, "active": True}
    stored["services"].append(service)
    session = Mock(hash_token="session", get_current_session_data=Mock(return_value={"user": "synthetic-owner"}))
    client = ManagementClient(session)
    coordinator.composition_root.get.return_value = client
    calls = []
    control = {}

    async def execute(query, variables, headers, **options):
        assert headers["numinst"] == "test" and headers["panel"] == "SDVFAST"
        assert "Security" not in headers
        if not options:
            calls.append("activity")
            return {"data": {ROOT: {"res": "OK", "reg": [{"idSignal": "123", "alias": "synthetic list"}]}}}
        assert query == ("query xSActV2($numinst: String!, $panel: String, $offset: Int!, $numRows: Int!, $timeFilter: TimeFilter!, "
                         "$singleActivityFilter: [Int], $dateFrom: Datetime, $dateTo: Datetime) { xSActV2(numinst: $numinst, "
                         "input: {panel: $panel, offset: $offset, numRows: $numRows, timeFilter: $timeFilter, "
                         "singleActivityFilter: $singleActivityFilter, dateFrom: $dateFrom, dateTo: $dateTo}) "
                         "{ res reg { time alias device myVerisureUser source } } }")
        assert variables == {"numinst": "test", "panel": "SDVFAST", "offset": 0, "numRows": 300,
                             "timeFilter": "BETWEENTIMESTAMPS", "singleActivityFilter": [25, 26],
                             "dateFrom": "2028-02-29 00:00:00", "dateTo": "2028-03-01 23:59:00"}
        assert options == {"response_limit": 1024 * 1024}
        calls.append("export")
        if hook := control.get("hook"):
            await hook()
        return control.get("packet", {"data": {ROOT: {"res": "OK", "reg": [{
            "time": "2028-02-29 12:00:00", "alias": " =test", "device": "Synthetic contact",
            "myVerisureUser": "Synthetic export-only user", "source": "Synthetic source", "idSignal": "omitted",
        }]}}})

    monkeypatch.setattr(client, "_execute_query_direct", execute)
    monkeypatch.setattr("custom_components.my_verisure.core.api.management_client._POLL_SECONDS", 0)
    assert await async_setup_component(hass, "http", {})
    assert await async_setup(hass, {})
    return entry, coordinator, session, stored, service, calls, control


async def _read_activity(hass, admin, export_session):
    entry, *_ = export_session
    await _call(hass, ManagementAction.LIST_ACTIVITY, {
        "config_entry_id": entry.entry_id, "signal_types": [26, 25],
        "date_from": "2028-02-29", "date_to": "2028-03-01",
    }, admin, response=True)
    selected = management_catalog(hass, entry.entry_id)["selected"]
    history = selected["history"]
    return f"/api/my_verisure/activity_export/{entry.entry_id}", {
        SCOPE: selected["activity_export_scope"], INSTANCE: history["instance_id"],
        RECEIPT: str(history["sources"]["activity"]["receipt"]),
    }


async def test_exact_csv_download_uses_reviewed_settings_but_no_additional_page_read(
    hass, hass_client, admin, export_session, caplog,
):
    entry, coordinator, _, _, _, calls, _ = export_session
    hass.config.language = "es"
    path, headers = await _read_activity(hass, admin, export_session)
    assert calls == ["activity"]
    logins = coordinator.async_login.await_count
    with caplog.at_level("DEBUG"):
        response = await (await hass_client()).post(path, headers=headers)
        content = await response.read()
    assert response.status == 200 and response.headers["Content-Type"] == "text/csv; charset=utf-8"
    assert response.headers["Content-Disposition"] == 'attachment; filename="my-verisure-activity.csv"'
    assert response.headers["Cache-Control"] == "no-store" and response.headers["X-Content-Type-Options"] == "nosniff"
    assert content.decode("utf-8-sig") == ('"Fecha";"Alias";"Dispositivo";"Usuario";"Origen"\r\n'
        '"2028-02-29 12:00:00";"\' =test";"Synthetic contact";"Synthetic export-only user";"Synthetic source"\r\n')
    assert calls == ["activity", "export"] and coordinator.async_login.await_count == logins
    assert "Synthetic export-only user" not in caplog.text + repr(management_catalog(hass, entry.entry_id))


async def test_expired_superseded_or_forged_receipt_cannot_read_the_provider(
    hass, hass_client, hass_read_only_access_token, admin, export_session,
):
    _, coordinator, _, _, _, calls, _ = export_session
    path, headers = await _read_activity(hass, admin, export_session)
    http = await hass_client()
    reader = await hass_client(hass_read_only_access_token)
    assert (await reader.post(path, headers=headers)).status == 403
    assert (await http.post(path, headers={**headers, RECEIPT: "0"})).status == 400
    assert (await http.post(path, headers={**headers, RECEIPT: str(2**53)})).status == 400
    assert (await http.post(path, headers={**headers, INSTANCE: "b" * 32})).status == 404
    assert (await http.post(path, headers={**headers, SCOPE: "c" * 64})).status == 404
    assert (await http.post(path, headers=headers, json={"numRows": 300})).status == 400
    _, fresh = await _read_activity(hass, admin, export_session)
    assert (await http.post(path, headers=headers)).status == 404
    coordinator._history_results()._state.expire(now=hass.loop.time() + 300)
    assert (await http.post(path, headers=fresh)).status == 404
    assert calls == ["activity", "activity"]


@pytest.mark.parametrize(("problem", "status"), [("challenge", 409), ("pause", 503), ("timeout", 404), ("invalid", 404)])
async def test_download_stops_on_provider_failure_with_no_retry(hass, hass_client, admin, export_session, problem, status):
    *_, calls, control = export_session
    path, headers = await _read_activity(hass, admin, export_session)
    if problem == "challenge":
        control["packet"] = challenge(root=ROOT)
    elif problem == "invalid":
        control["packet"] = {"data": {ROOT: {"res": "OK", "reg": [None]}}}
    else:
        async def hook():
            if problem == "pause":
                raise MyVerisureServiceBlockedError("Synthetic")
            raise TimeoutError
        control["hook"] = hook
    response = await (await hass_client()).post(path, headers=headers)
    assert response.status == status and response.headers["Cache-Control"] == "no-store"
    assert calls == ["activity", "export"]


@pytest.mark.parametrize("revoked", ["owner", "provider", "ha_token"])
async def test_competing_and_revoked_download_cannot_publish(
    hass, hass_client, admin, export_session, revoked, monkeypatch,
):
    _, _, session, stored, _, calls, control = export_session
    path, headers = await _read_activity(hass, admin, export_session)
    http = await hass_client()
    started, release = asyncio.Event(), asyncio.Event()

    async def hook():
        started.set()
        await release.wait()
    control["hook"] = hook
    pending = asyncio.create_task(http.post(path, headers=headers))
    try:
        await asyncio.wait_for(started.wait(), 5)
        assert (await http.post(path, headers=headers)).status == 404
        if revoked == "owner":
            stored["role"] = "MEMBER"
        elif revoked == "provider":
            session.hash_token = "another-session"
        else:
            monkeypatch.setattr(hass.auth, "async_get_refresh_token", lambda token_id: None)
    finally:
        release.set()
    response = await pending
    assert response.status == 404 and "Synthetic export-only user" not in await response.text()
    assert calls == ["activity", "export"]
