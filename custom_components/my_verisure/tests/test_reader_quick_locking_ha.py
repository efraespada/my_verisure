"""Exercise the native reader links and private filtered device-list route."""

# flake8: noqa: F811

import asyncio
from unittest.mock import Mock

from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr
from homeassistant.setup import async_setup_component
import pytest

from custom_components.my_verisure.core.api import management_client
from custom_components.my_verisure.core.api.management_client import ManagementClient
from custom_components.my_verisure.core.application.exceptions import MyVerisureServiceBlockedError
from custom_components.my_verisure.core.tests.unit.test_inbox_read_state_client import challenge
from custom_components.my_verisure.integration import async_setup
from custom_components.my_verisure.management_websocket import management_catalog
from custom_components.my_verisure.private_installation_entities import async_discover_private_device_links
from custom_components.my_verisure.reader_quick_locking_entities import ReaderQuickLockingButton
from .test_management_services import admin, installation  # noqa:F401

ROOT = "xSDeviceList"
UPDATE = "xSUpdMokSetting"
STATUS = "xSUpdMokSettingStatus"
REVIEW = "X-My-Verisure-Review"


def _packet(first=True, second=False):
    return {"data": {ROOT: {"res": "OK", "devices": [
        {"id": "test-reader-1", "idService": "1", "type": "VK", "code": "01", "config": {"flags": {"quickLocking": first}}},
        {"id": "test-reader-2", "idService": "1", "type": "VK", "code": "02", "config": {"flags": {"quickLocking": second}}},
    ]}}}


@pytest.fixture
async def quick_locking(hass, installation, monkeypatch):
    entry, _, coordinator, _ = installation
    stored = coordinator.data["detailed_installation"]["installation"]
    stored["panel"], stored["services"] = "SDVECUD", []
    stored["devices"].extend([
        {"type": "VK", "id": "test-reader-1", "id_service": "1", "is_active": True, "code": "01", "name": "Reader A"},
        {"type": "VK", "id": "test-reader-2", "id_service": "1", "is_active": False, "code": "02", "name": "Reader B"},
    ])
    coordinator.async_update_listeners()
    session = Mock(hash_token="session", get_current_session_data=Mock(return_value={"user": "synthetic-owner"}))
    client = ManagementClient(session)
    coordinator.composition_root.get.return_value = client
    calls = []
    control = {}

    async def execute(query, variables, headers, **options):
        calls.append(query)
        assert headers["numinst"] == "test" and headers["panel"] == "SDVECUD" and "Security" not in headers
        assert options == {"response_limit": 64 * 1024}
        if hook := control.get("hook"):
            await hook()
        if query.startswith(f"mutation {UPDATE}("):
            assert query == ("mutation xSUpdMokSetting($numinst: String!, $input: [UpdateMokSettingInput!]) "
                             "{ xSUpdMokSetting(numinst: $numinst, input: $input) { res referenceId } }")
            assert variables.keys() == {"numinst", "input"} and variables["numinst"] == "test"
            patches = variables["input"]
            assert len(patches) == 2 and {row["zoneId"] for row in patches} == {"VK01", "VK02"}
            desired = control.get("desired", False)
            assert all(row == {"zoneId": row["zoneId"], "config": {"flags": {"quickLocking": desired}}} for row in patches)
            if control.get("apply", True):
                control["packet"] = _packet(desired, desired)
            return control.get("update", {"data": {UPDATE: {"res": "WAIT", "referenceId": "synthetic-update"}}})
        if query.startswith(f"query {STATUS}("):
            assert query == ("query xSUpdMokSettingStatus($numinst: String!, $referenceId: String!, $counter: Int!) "
                             "{ xSUpdMokSettingStatus(numinst: $numinst, referenceId: $referenceId, counter: $counter) { res status } }")
            assert variables == {"numinst": "test", "referenceId": "synthetic-update", "counter": 1}
            return control.get("status", {"data": {STATUS: {"res": "OK"}}})
        assert query == ("query xSDeviceList($numinst: String!, $panel: String!, $filterByType: String) "
                         "{ xSDeviceList(numinst: $numinst, panel: $panel, filterByType: $filterByType) "
                         "{ res devices { id code type idService config { flags { quickLocking } } } } }")
        assert variables == {"numinst": "test", "panel": "SDVECUD", "filterByType": "VK"}
        return control.get("packet", _packet())

    monkeypatch.setattr(management_client, "_POLL_SECONDS", 0)
    monkeypatch.setattr(client, "_execute_query_direct", execute)
    assert await async_setup_component(hass, "http", {})
    assert await async_setup(hass, {})
    return entry, coordinator, session, stored, calls, control


def _route(entry, coordinator):
    scope = coordinator.reader_quick_locking_scope()
    return f"/api/my_verisure/reader_quick_locking/{entry.entry_id}", {"X-My-Verisure-Scope": scope.binding}


async def test_reader_and_installation_links_share_a_private_query(hass, hass_client, admin, quick_locking, monkeypatch):
    entry, coordinator, _, _, calls, _ = quick_locking
    path, headers = _route(entry, coordinator)
    scope = coordinator.reader_quick_locking_scope()
    messages = Mock()
    monkeypatch.setattr("custom_components.my_verisure.private_installation_entities.async_create", messages)
    buttons = []
    async_discover_private_device_links(entry, buttons.extend, ReaderQuickLockingButton)
    assert len(buttons) == 3
    for button in buttons:
        button.hass = hass
        button.async_set_context(admin)
        assert button.available and not button.extra_state_attributes
        await button.async_press()
    assert all(call.args[1].endswith("#reader-quick-locking)") for call in messages.call_args_list)
    assert calls == []
    catalog = management_catalog(hass, entry.entry_id)["selected"]
    assert catalog["reader_quick_locking_scope"] == headers["X-My-Verisure-Scope"]
    assert set(catalog["reader_quick_locking_devices"]) == {item.reference for item in scope.targets}
    response = await (await hass_client()).post(path, headers=headers)
    assert response.status == 200 and response.headers["Cache-Control"] == "no-store"
    result = await response.json()
    assert result.pop("received_at") > 0
    assert result == {"entry_id": entry.entry_id, "scope": scope.binding,
                      "reading": {"state": "mixed", "readers": [
                          {"reference": target.reference, "enabled": target.code == 1} for target in scope.targets
                      ], "omitted": 0}}
    assert len(calls) == 1 and "test-reader" not in repr(result)


async def test_denied_or_foreign_requests_never_reach_the_provider(
    hass, hass_client, hass_read_only_access_token, hass_client_no_auth, admin, quick_locking,
):
    entry, coordinator, _, stored, calls, _ = quick_locking
    path, headers = _route(entry, coordinator)
    http = await hass_client()
    readonly = await hass_client(hass_read_only_access_token)
    anonymous = await hass_client_no_auth()
    assert (await readonly.post(path, headers=headers)).status == 403
    assert (await anonymous.post(path, headers=headers)).status == 401
    assert (await http.get(path, headers=headers)).status == 405
    assert (await http.post(path, headers=headers, json={"setting": False})).status == 400
    assert (await http.post(path, headers={"X-My-Verisure-Scope": "0" * 64})).status == 404
    stored["panel"] = "SDVFAST"
    assert management_catalog(hass, entry.entry_id)["selected"]["reader_quick_locking_scope"] is None
    assert (await http.post(path, headers=headers)).status == 404
    stored["panel"], stored["role"] = "SDVECUD", "ADMIN"
    assert (await http.post(path, headers=headers)).status == 404
    assert calls == []


@pytest.mark.parametrize(("problem", "status"), [("verification", 409), ("pause", 503), ("timeout", 404), ("invalid", 404)])
async def test_read_challenge_pause_or_failure_never_replays(hass_client, quick_locking, problem, status):
    entry, coordinator, _, _, calls, control = quick_locking
    path, headers = _route(entry, coordinator)
    if problem == "verification":
        control["packet"] = challenge(root=ROOT)
    elif problem == "invalid":
        control["packet"] = {"data": {ROOT: {"res": "OK", "devices": False}}}
    else:
        async def hook():
            if problem == "pause":
                raise MyVerisureServiceBlockedError("synthetic-body")
            raise TimeoutError("synthetic-body")
        control["hook"] = hook
    response = await (await hass_client()).post(path, headers=headers)
    assert response.status == status and response.headers["Cache-Control"] == "no-store"
    assert len(calls) == 1 and "synthetic-body" not in await response.text()


@pytest.mark.parametrize("loss", ["session", "reader", "administrator"])
async def test_scope_revocation_during_a_read_discards_the_response(hass, hass_client, hass_admin_user, quick_locking, loss):
    entry, coordinator, _, _, calls, control = quick_locking
    location, headers = _route(entry, coordinator)
    ready, finish = asyncio.Event(), asyncio.Event()
    http = await hass_client()

    async def hook():
        ready.set()
        await finish.wait()
    control["hook"] = hook
    pending = asyncio.create_task(http.post(location, headers=headers))
    try:
        await asyncio.wait_for(ready.wait(), timeout=5)
        assert (await http.post(location, headers=headers)).status == 404
        if loss == "session":
            coordinator.get_session_hash.return_value = "other"
        elif loss == "reader":
            registry = dr.async_get(hass)
            target = coordinator.reader_quick_locking_scope().targets[0]
            device = registry.async_get_device_by_identifier(("my_verisure", target.reference), entry.entry_id)
            registry.async_update_device(device.id, disabled_by=dr.DeviceEntryDisabler.USER)
        else:
            hass_admin_user.is_active = False
        finish.set()
        assert (await pending).status == 404
        assert len(calls) == 1
    finally:
        finish.set()
        await asyncio.gather(pending, return_exceptions=True)


async def test_native_link_uses_admin_admission(hass, admin, quick_locking):
    entry, coordinator, _, stored, _, _ = quick_locking
    button = ReaderQuickLockingButton(coordinator, entry, None)
    button.hass = hass
    with pytest.raises(HomeAssistantError):
        await button.async_press()
    button.async_set_context(admin)
    stored["role"] = "ADMIN"
    with pytest.raises(HomeAssistantError):
        await button.async_press()


async def _review(client, path, headers):
    result = await client.post(path, headers={**headers, REVIEW: "request"})
    assert result.status == 200 and result.headers["Cache-Control"] == "no-store"
    return await result.json()


async def test_whole_installation_review_submission_poll_and_independent_read(hass_client, quick_locking):
    entry, coordinator, _, _, calls, _ = quick_locking
    path, headers = _route(entry, coordinator)
    client = await hass_client()
    review = await _review(client, path, headers)
    assert review["reading"]["state"] == "mixed" and review["changed"] is None and len(review["review"]) == 32
    assert len(calls) == 1 and "test-reader" not in str(review) and "VK01" not in str(review)
    review_headers = {**headers, REVIEW: review["review"]}
    response = await client.put(path, headers=review_headers, json={"enabled": False})
    assert response.status == 200 and response.headers["Cache-Control"] == "no-store"
    answer = await response.json()
    assert answer["reading"]["state"] == "disabled" and answer["changed"] is True and answer["review"] is None
    assert [query.split("(", 1)[0].split()[-1] for query in calls] == [ROOT, ROOT, UPDATE, STATUS, ROOT]
    assert (await client.put(path, headers=review_headers, json={"enabled": False})).status == 404
    assert len(calls) == 5


@pytest.mark.parametrize("immediate", [False, True])
async def test_noop_and_immediate_acceptance_still_require_the_exact_current_roster(hass_client, quick_locking, immediate):
    entry, coordinator, _, _, calls, control = quick_locking
    path, headers = _route(entry, coordinator)
    client = await hass_client()
    if immediate:
        control["update"] = {"data": {UPDATE: {"res": "OK"}}}
        control["desired"] = True
    else:
        control["packet"] = _packet(True, True)
    review = await _review(client, path, headers)
    response = await client.put(path, headers={**headers, REVIEW: review["review"]}, json={"enabled": True})
    result = await response.json()
    assert response.status == 200 and result["changed"] is immediate and result["reading"]["state"] == "enabled"
    assert len(calls) == (4 if immediate else 2)


@pytest.mark.parametrize("different", ["state", "unmapped", "expired"])
async def test_preflight_conflict_or_expiry_stops_before_writing(hass_client, quick_locking, different, monkeypatch):
    entry, coordinator, _, _, calls, control = quick_locking
    path, headers = _route(entry, coordinator)
    client = await hass_client()
    clock = [1.0]
    monkeypatch.setattr("custom_components.my_verisure.coordinator.monotonic", lambda: clock[0])
    review = await _review(client, path, headers)
    if different == "state":
        control["packet"] = _packet(False, False)
    elif different == "unmapped":
        control["packet"] = _packet()
        control["packet"]["data"][ROOT]["devices"][0]["id"] = "foreign"
    else:
        clock[0] = 301.0
    response = await client.put(path, headers={**headers, REVIEW: review["review"]}, json={"enabled": False})
    assert response.status == 404 and len(calls) == (1 if different == "expired" else 2)
    assert all(query.startswith("query ") for query in calls)


async def test_review_is_private_to_the_browser_and_requires_a_complete_report(
    hass, hass_client, hass_admin_user, hass_read_only_access_token, quick_locking,
):
    entry, coordinator, _, _, calls, control = quick_locking
    path, headers = _route(entry, coordinator)
    client = await hass_client()
    assert (await client.post(path, headers={**headers, REVIEW: "foreign"})).status == 400
    control["packet"] = _packet(first=None)
    assert (await _review(client, path, headers))["review"] is None
    control.pop("packet")
    review = await _review(client, path, headers)
    signed = {**headers, REVIEW: review["review"]}
    token = await hass.auth.async_create_refresh_token(hass_admin_user, client_id="http://fixture.local")
    other = await hass_client(hass.auth.async_create_access_token(token))
    readonly = await hass_client(hass_read_only_access_token)
    assert (await other.put(path, headers=signed, json={"enabled": False})).status == 404
    assert (await readonly.put(path, headers=signed, json={"enabled": False})).status == 403
    assert (await client.put(path, headers={**headers, REVIEW: "0" * 32}, json={"enabled": False})).status == 404
    assert (await client.put(path, headers=headers, json={"enabled": False})).status == 400
    for body in ({"enabled": 1}, {"enabled": False, "zoneId": "VK01"}, {"wrong": False}):
        assert (await client.put(path, headers=signed, json=body)).status == 400
    assert len(calls) == 2
    assert (await client.put(path, headers=signed, json={"enabled": False})).status == 200


@pytest.mark.parametrize("outcome,status,count", [
    ("challenge", 409, 3), ("status_challenge", 428, 4), ("unconfirmed", 412, 5), ("status_error", 412, 4),
    ("status_pause", 503, 4),
])
async def test_change_never_replays_challenges_or_an_unconfirmed_mutation(hass_client, quick_locking, outcome, status, count):
    entry, coordinator, _, _, calls, control = quick_locking
    path, headers = _route(entry, coordinator)
    client = await hass_client()
    review = await _review(client, path, headers)
    control["apply"] = False
    if outcome == "challenge":
        control["update"] = challenge(root=UPDATE)
    elif outcome == "status_challenge":
        control["status"] = challenge(root=STATUS)
    elif outcome == "status_error":
        control["status"] = {"data": {STATUS: {"res": "ERROR"}}}
    elif outcome == "status_pause":
        async def hold_status():
            if calls[-1].startswith(f"query {STATUS}("):
                raise MyVerisureServiceBlockedError("synthetic-pause")
        control["hook"] = hold_status
    signed = {**headers, REVIEW: review["review"]}
    failed = await client.put(path, headers=signed, json={"enabled": False})
    assert failed.status == status and failed.headers["Cache-Control"] == "no-store"
    assert (await client.put(path, headers=signed, json={"enabled": False})).status == 404
    assert len(calls) == count and sum(query.startswith("mutation ") for query in calls) == 1
    assert (await _review(client, path, headers))["reading"]["state"] == "mixed"


async def test_competing_change_and_revoked_owner_cannot_publish_or_repeat_a_write(hass_client, quick_locking):
    entry, coordinator, _, stored, calls, control = quick_locking
    path, headers = _route(entry, coordinator)
    client = await hass_client()
    review = await _review(client, path, headers)
    signed = {**headers, REVIEW: review["review"]}
    ready, finish = asyncio.Event(), asyncio.Event()

    async def hold_mutation():
        if calls[-1].startswith("mutation "):
            ready.set()
            await finish.wait()

    control["hook"] = hold_mutation
    pending = asyncio.create_task(client.put(path, headers=signed, json={"enabled": False}))
    try:
        await asyncio.wait_for(ready.wait(), timeout=5)
        assert (await client.put(path, headers=signed, json={"enabled": False})).status == 404
        stored["role"] = "MEMBER"
    finally:
        finish.set()
    result = await pending
    assert result.status == 412 and len(calls) == 3
    assert "disabled" not in await result.text()
