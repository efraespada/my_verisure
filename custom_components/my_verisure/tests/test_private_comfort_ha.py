"""Verify the installation control and its private Comfort transport."""

import asyncio
from unittest.mock import Mock

import pytest
from homeassistant.setup import async_setup_component

from custom_components.my_verisure.comfort_entities import ComfortButton
from custom_components.my_verisure.core.api import management_client, management_queries as q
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
        assert query == ("query xSComfort($numinst: String!) { xSComfort(numinst: $numinst) { res devices { alias zone status "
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


_ZONE = "synthetic-indoor-zone"
_BASELINE = {"temperature_min": 5, "temperature_max": 35, "humidity_min": 10, "humidity_max": 80}
_DESIRED = {**_BASELINE, "humidity_min": 20}


@pytest.fixture
def thresholds(comfort, monkeypatch):
    entry, coordinator, _, _, _, _, _ = comfort
    settings = _BASELINE.copy()
    trace = []
    behavior = {}
    client = coordinator.composition_root.get.return_value
    scope = coordinator.comfort_scope()
    target = scope.reference(_ZONE)

    async def execute(query, variables, headers, *, response_limit=None, before_send=None):
        assert headers["numinst"] == "test" and "Security" not in headers
        if hook := behavior.get("admission"):
            hook(query)
        if before_send is not None:
            before_send()
        trace.append((query, variables))
        if query == q.PRIVATE_COMFORT.document:
            assert response_limit == 256 * 1024 and variables == {"numinst": "test"}
            root = ROOT
            result = {"res": "OK", "devices": [{"zone": _ZONE, "alias": "Synthetic sensor"}]}
        elif query == q.COMFORT_THRESHOLD_TARGETS.document:
            assert before_send is not None and response_limit == 128 * 1024
            assert variables == {"numinst": "test"}
            root = ROOT
            result = {"res": "OK", "devices": behavior.get("roster", [{"zone": _ZONE}])}
        elif query == q.PRIVATE_COMFORT_THRESHOLDS.document:
            assert before_send is not None and response_limit == 64 * 1024
            assert variables == {"numinst": "test", "zone": _ZONE}
            root = "xSComfortConfig"
            if behavior.get("readback_error") == "challenge":
                return challenge(root)
            if behavior.get("readback_error") == "pause":
                raise MyVerisureServiceBlockedError("Synthetic private pause")
            if behavior.get("readback_error") == "timeout":
                raise TimeoutError("Synthetic private timeout")
            result = {"res": "OK", "config": {"zone": _ZONE,
                      "temperature": {"min": settings["temperature_min"], "max": settings["temperature_max"]},
                      "humidity": {"min": settings["humidity_min"], "max": settings["humidity_max"]}}}
        else:
            assert query == q.PRIVATE_SET_COMFORT_THRESHOLDS.document
            assert before_send is not None and response_limit == 64 * 1024
            assert variables == {"numinst": "test", "deviceConfig": {
                "zone": _ZONE, "temperature": {"min": 5, "max": 35}, "humidity": {"min": 20, "max": 80},
            }}
            root = "xSUpdateConfortDeviceConfig"
            if pause_write := behavior.get("hold_mutation"):
                await pause_write()
            failure = behavior.get("save_error")
            if failure == "challenge":
                return challenge(root)
            if failure == "pause":
                raise MyVerisureServiceBlockedError("Synthetic private pause")
            if failure == "timeout":
                raise TimeoutError("Synthetic private timeout")
            if failure != "unconfirmed":
                settings.update(_DESIRED)
            if failure in ("readback_challenge", "readback_pause"):
                behavior["readback_error"] = failure.removeprefix("readback_")
            result = {"res": "OK"}
        return {"data": {root: result}}

    monkeypatch.setattr(client, "_execute_query_direct", execute)
    return (entry, coordinator, f"/api/my_verisure/comfort_thresholds/{entry.entry_id}",
            {"X-My-Verisure-Scope": scope.binding, "X-My-Verisure-Device": target}, settings, trace, behavior)


async def review_headers(http, path, headers):
    response = await http.post(path, headers=headers)
    assert response.status == 200 and response.headers["Cache-Control"] == "no-store"
    body = await response.json()
    assert body["settings"] == _BASELINE and body["changed"] is None
    assert len(body["review"]) == 32 and body["target"] == headers["X-My-Verisure-Device"]
    assert _ZONE not in repr(body)
    return {**headers, "X-My-Verisure-Review": body["review"]}


async def test_selected_thresholds_read_review_save_and_independent_readback(hass_client, thresholds):
    entry, coordinator, path, headers, settings, trace, _ = thresholds
    http = await hass_client()
    list_path, list_headers = route(entry, coordinator)
    observation = await (await http.post(list_path, headers=list_headers)).json()
    assert observation["devices"][0]["threshold_ref"] == headers["X-My-Verisure-Device"]
    assert _ZONE not in repr(observation)
    saved_headers = await review_headers(http, path, headers)
    assert [query for query, _ in trace] == [
        q.PRIVATE_COMFORT.document, q.COMFORT_THRESHOLD_TARGETS.document, q.PRIVATE_COMFORT_THRESHOLDS.document,
    ]
    response = await http.put(path, headers=saved_headers, json=_DESIRED)
    assert response.status == 200 and response.headers["Cache-Control"] == "no-store"
    assert await response.json() == {"entry_id": entry.entry_id, "scope": headers["X-My-Verisure-Scope"],
                                     "target": headers["X-My-Verisure-Device"], "settings": _DESIRED,
                                     "review": None, "changed": True}
    assert settings == _DESIRED
    assert [query for query, _ in trace[3:]] == [
        q.COMFORT_THRESHOLD_TARGETS.document, q.PRIVATE_COMFORT_THRESHOLDS.document,
        q.PRIVATE_SET_COMFORT_THRESHOLDS.document, q.PRIVATE_COMFORT_THRESHOLDS.document,
    ]
    assert (await http.put(path, headers=saved_headers, json=_DESIRED)).status == 412 and len(trace) == 7


@pytest.mark.parametrize(("scenario", "status", "trail"), [
    ("conflict", 412, 2), ("missing_device", 404, 1),
    ("challenge", 409, 3), ("pause", 503, 3), ("timeout", 412, 3), ("unconfirmed", 412, 4),
    ("readback_challenge", 428, 4), ("readback_pause", 412, 4), ("noop", 200, 2),
])
async def test_conflicts_noops_and_provider_recovery_do_not_repeat_a_save(
    hass_client, thresholds, scenario, status, trail,
):
    _, _, path, headers, settings, trace, behavior = thresholds
    http = await hass_client()
    saved_headers = await review_headers(http, path, headers)
    if scenario == "conflict":
        settings["temperature_min"] += 1
    elif scenario == "missing_device":
        behavior["roster"] = []
    else:
        behavior["save_error"] = scenario
    values = _BASELINE if scenario == "noop" else _DESIRED
    response = await http.put(path, headers=saved_headers, json=values)
    assert response.status == status and response.headers["Cache-Control"] == "no-store"
    if scenario == "noop":
        assert (await response.json())["changed"] is False
    else:
        assert "Synthetic private" not in await response.text()
    assert len(trace) == 2 + trail
    assert [query for query, _ in trace].count(q.PRIVATE_SET_COMFORT_THRESHOLDS.document) == int(trail >= 3)


async def test_threshold_review_rejects_another_refresh_token_resource_and_invalid_input(
    hass, hass_client, hass_admin_user, hass_read_only_access_token, thresholds,
):
    _, _, path, headers, _, trace, _ = thresholds
    http = await hass_client()
    assert (await http.put(path, headers={**headers, "X-My-Verisure-Review": "0" * 32}, json=_DESIRED)).status == 412
    saved_headers = await review_headers(http, path, headers)
    refresh = await hass.auth.async_create_refresh_token(hass_admin_user, client_id="http://fixture.local")
    other = await hass_client(hass.auth.async_create_access_token(refresh))
    reader = await hass_client(hass_read_only_access_token)
    assert (await reader.post(path, headers=headers)).status == 403
    assert (await other.put(path, headers=saved_headers, json=_DESIRED)).status == 412
    other_resource = {**saved_headers, "X-My-Verisure-Device": "f" * 64}
    assert (await http.put(path, headers=other_resource, json=_DESIRED)).status == 412
    assert (await http.put(path, headers=saved_headers, json={**_DESIRED, "humidity_min": False})).status == 400
    assert len(trace) == 2
    assert (await http.put(path, headers=saved_headers, json=_DESIRED)).status == 200


async def test_timed_out_review_discards_old_authority_and_requires_an_explicit_read(hass_client, thresholds):
    _, _, path, headers, _, trace, behavior = thresholds
    http = await hass_client()
    old_review = await review_headers(http, path, headers)
    behavior["readback_error"] = "timeout"
    response = await http.post(path, headers=headers)
    assert response.status == 404 and response.headers["Cache-Control"] == "no-store"
    assert "Synthetic private timeout" not in await response.text()
    assert (await http.put(path, headers=old_review, json=_DESIRED)).status == 412 and len(trace) == 4
    behavior.clear()
    fresh_review = await review_headers(http, path, headers)
    assert fresh_review != old_review and len(trace) == 6


async def test_threshold_expiry_in_shared_queue_stops_mutation_before_dispatch(hass_client, thresholds, monkeypatch):
    _, coordinator, path, headers, settings, trace, behavior = thresholds
    http = await hass_client()
    saved_headers = await review_headers(http, path, headers)
    review = coordinator._comfort_threshold_review

    def wait_in_shared_queue(query):
        if query == q.PRIVATE_SET_COMFORT_THRESHOLDS.document:
            monkeypatch.setattr(management_client, "monotonic", lambda: review.deadline)

    behavior["admission"] = wait_in_shared_queue
    assert (await http.put(path, headers=saved_headers, json=_DESIRED)).status == 412
    assert len(trace) == 4 and settings == _BASELINE


async def test_two_confirmations_share_one_save_and_expiry_during_save_keeps_readback(
    hass_client, thresholds, monkeypatch,
):
    _, coordinator, path, headers, _, trace, behavior = thresholds
    http = await hass_client()
    saved_headers = await review_headers(http, path, headers)
    review = coordinator._comfort_threshold_review
    entered, finish = asyncio.Event(), asyncio.Event()

    async def hold_mutation():
        entered.set()
        await finish.wait()
        monkeypatch.setattr(management_client, "monotonic", lambda: review.deadline)

    behavior["hold_mutation"] = hold_mutation
    pending = asyncio.create_task(http.put(path, headers=saved_headers, json=_DESIRED))
    try:
        await asyncio.wait_for(entered.wait(), 5)
        assert (await http.put(path, headers=saved_headers, json=_DESIRED)).status == 404
        assert (await http.post(path, headers=headers)).status == 404
    finally:
        finish.set()
    response = await pending
    assert response.status == 200 and (await response.json())["settings"] == _DESIRED
    sent = [query for query, _ in trace]
    assert sent.count(q.PRIVATE_SET_COMFORT_THRESHOLDS.document) == 1
    assert sent[-1] == q.PRIVATE_COMFORT_THRESHOLDS.document
