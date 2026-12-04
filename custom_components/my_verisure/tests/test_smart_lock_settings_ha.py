"""Exercise the actual HA route and scoped provider settings wire."""

# flake8: noqa: F811

import asyncio
from unittest.mock import Mock

import pytest
from homeassistant.core import Context
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr

from custom_components.my_verisure.core.api import management_client
from custom_components.my_verisure.core.application.exceptions import MyVerisureServiceBlockedError
from custom_components.my_verisure.core.const import DOMAIN
from custom_components.my_verisure.core.tests.unit.test_inbox_read_state_client import challenge
from custom_components.my_verisure.management_websocket import management_catalog
from custom_components.my_verisure.private_installation_entities import async_discover_private_device_links
from custom_components.my_verisure.smart_lock_settings_entities import SmartLockSettingsButton
from .test_smart_lock_status_ha import admin, installation, locks  # noqa:F401

_SCOPE = "X-My-Verisure-Scope"
_DEVICE = "X-My-Verisure-Device"
_SETTINGS = "xSGetSmartlockConfig"
_START = "xSGetDanalockConfig"
_POLL = "xSGetDanalockConfigStatus"
_FALLBACK = "xSGetAutolockConfig"
_SET = "xSEditSmartlockConfig"
_SET_AUTO = "xSEditSmartlockAutolock"
_ROSTER = "xSDeviceList"
_STATUS = "xSEditSmartlockAutolockStatus"
_REVIEW = "X-My-Verisure-Review"
_FEATURES = "features { holdBackLatchTime autolock { active timeout } }"
_FRESH_LOCK = {"type": "DR", "idService": "519", "id": "synthetic-private-lock", "code": "03"}


@pytest.fixture
def settings(locks, monkeypatch):
    entry, coordinator, session, stored, registry, device, _, _ = locks
    client = coordinator.composition_root.get.return_value
    calls = []
    control = {}

    async def execute(query, variables, headers, *, response_limit):
        assert response_limit == 65536 and headers["numinst"] == "test" and "Security" not in headers
        root = query.split("(")[0].split()[-1]
        calls.append((root, variables))
        if root == _SETTINGS:
            features = _FEATURES if "calibrationType" not in query else _FEATURES.replace("autolock", "calibrationType autolock")
            assert query == (f"query {_SETTINGS}($numinst: String!, $panel: String!, $deviceId: String, $keytype: String, "
                             f"$deviceType: String) {{ {_SETTINGS}(numinst: $numinst, panel: $panel, deviceId: $deviceId, "
                             f"keytype: $keytype, deviceType: $deviceType) {{ res zoneId {features} }} }}")
            assert variables == {"numinst": "test", "panel": headers["panel"], "deviceId": "03", "deviceType": "DR", "keytype": "0"}
        elif root == _START:
            assert query == (f"query {_START}($numinst: String!, $panel: String!, $deviceId: String!, $deviceType: String!) "
                             f"{{ {_START}(numinst: $numinst, panel: $panel, deviceId: $deviceId, deviceType: $deviceType) "
                             "{ res referenceId } }")
            assert variables == {"numinst": "test", "panel": headers["panel"], "deviceId": "03", "deviceType": "DR"}
        elif root == _POLL:
            assert query == (f"query {_POLL}($numinst: String!, $referenceId: String!, $counter: Int!) "
                             f"{{ {_POLL}(numinst: $numinst, referenceId: $referenceId, counter: $counter) "
                             f"{{ res deviceNumber {_FEATURES} }} }}")
            assert variables == {"numinst": "test", "referenceId": "synthetic-only-reference", "counter": variables["counter"]}
        elif root == _SET:
            assert query == (f"mutation {_SET}($numinst: String!, $panel: String!, $deviceId: String!, $deviceType: String!, "
                             f"$input: SmartlockConfigInput!) {{ {_SET}(numinst: $numinst, panel: $panel, deviceId: $deviceId, "
                             "deviceType: $deviceType, input: $input) { res referenceId } }")
            assert variables == {"numinst": "test", "panel": headers["panel"], "deviceId": "03", "deviceType": "DR",
                                 "input": {"holdBackLatchTime": control.get("selected_seconds", 10)}}
        elif root == _STATUS:
            assert query == (f"query {_STATUS}($numinst: String!, $referenceId: String!, $counter: Int!) "
                             f"{{ {_STATUS}(numinst: $numinst, referenceId: $referenceId, counter: $counter) {{ res }} }}")
            assert variables == {"numinst": "test", "referenceId": "synthetic-only-reference", "counter": 1}
        elif root == _ROSTER:
            assert query == ("query xSDeviceList($numinst: String!, $panel: String!) { xSDeviceList(numinst: $numinst, panel: $panel) "
                             "{ res devices { id code type idService } } }")
            assert variables == {"numinst": "test", "panel": headers["panel"]}
        elif root == _SET_AUTO:
            assert query == ("mutation xSEditSmartlockAutolock($numinst: String!, $panel: String!, $autoLockActive: Boolean, "
                             "$autoLockTimeOut: String, $holdBackLatchTime: Int, $doorStatusCalibration: Int) "
                             "{ xSEditSmartlockAutolock(numinst: $numinst, panel: $panel, autoLockActive: $autoLockActive, "
                             "autoLockTimeOut: $autoLockTimeOut, holdBackLatchTime: $holdBackLatchTime, "
                             "doorStatusCalibration: $doorStatusCalibration) { res referenceId } }")
            assert variables == {"numinst": "test", "panel": headers["panel"], "holdBackLatchTime": 5,
                                 "doorStatusCalibration": 2, **control["expected_patch"]}
        else:
            assert root == _FALLBACK and variables == {"numinst": "test"}
            assert query == f"query {_FALLBACK}($numinst: String!) {{ {_FALLBACK}(numinst: $numinst) {{ active timeout }} }}"
        if hook := control.get("hook"):
            await hook(root)
        if control.get("challenge") == root:
            return challenge(root)
        defaults = {
            _SETTINGS: {"res": "OK", "zoneId": "DR03", "features": {
                "holdBackLatchTime": control.get("current_seconds", 5), "calibrationType": control.get("calibration", 2),
                "autolock": {"active": control.get("current_active", False), "timeout": control.get("current_timeout", "1800")},
            }},
            _START: {"res": "WAIT", "referenceId": "synthetic-only-reference"},
            _POLL: {"res": "OK", "deviceNumber": 3, "features": {"holdBackLatchTime": 5,
                                                               "autolock": {"active": False, "timeout": "1800"}}},
            _FALLBACK: {"active": True, "timeout": "300"},
            _SET: {"res": "WAIT", "referenceId": "synthetic-only-reference"},
            _SET_AUTO: {"res": "WAIT", "referenceId": "synthetic-only-reference"},
            _ROSTER: {"res": "OK", "devices": [_FRESH_LOCK]},
            _STATUS: {"res": "OK"},
        }
        return {"data": {root: control.get(root, defaults[root])}}

    monkeypatch.setattr(client, "_execute_query_direct", execute)
    return entry, coordinator, session, stored, registry, device, calls, control


def route(entry, coordinator):
    scope = coordinator.smart_lock_settings_scope()
    return f"/api/my_verisure/smart_lock_settings/{entry.entry_id}", {
        _SCOPE: scope.binding, _DEVICE: scope.targets[0].reference.removeprefix("physical_"),
    }


async def review_assistant(hass_client, settings):
    entry, coordinator, _, stored, *_ = settings
    stored["panel"] = "SDVECUD"
    path, headers = route(entry, coordinator)
    client = await hass_client()
    response = await client.post(path, headers={**headers, _REVIEW: "request"})
    assert response.status == 200 and response.headers["Cache-Control"] == "no-store"
    read = await response.json()
    assert read["changed"] is None and len(read["review"]) == 32
    return client, path, {**headers, _REVIEW: read["review"]}


async def review_autolock(hass_client, settings):
    entry, coordinator, _, stored, *_ = settings
    stored["panel"] = "SDVECUD"
    path, headers = route(entry, coordinator)
    client = await hass_client()
    response = await client.post(path, headers={**headers, _REVIEW: "settings"})
    assert response.status == 200 and response.headers["Cache-Control"] == "no-store"
    result = await response.json()
    assert result["autolock_editable"] is True and len(result["review"]) == 32
    assert "calibration" not in repr(result).lower()
    return client, path, {**headers, _REVIEW: result["review"]}


@pytest.mark.parametrize(("initial_active", "body", "patch", "changed_value", "expected"), [
    (False, {"active": True}, {"autoLockActive": True}, {"current_active": True}, {"active": True, "timeout_seconds": 1800}),
    (True, {"active": False}, {"autoLockActive": False}, {"current_active": False}, {"active": False, "timeout_seconds": 1800}),
    (False, {"timeout_seconds": 30}, {"autoLockTimeOut": "30"}, {"current_timeout": "30"}, {"active": False, "timeout_seconds": 30}),
])
async def test_autolock_write_checks_fresh_roster_and_preserves_every_other_setting(hass_client, settings, initial_active, body, patch, changed_value, expected):
    *_, calls, control = settings
    control["current_active"] = initial_active
    client, path, headers = await review_autolock(hass_client, settings)
    control["expected_patch"] = patch

    async def accept(root):
        if root == _SET_AUTO:
            control.update(changed_value)

    control["hook"] = accept
    response = await client.put(path, headers=headers, json=body)
    result = await response.json()
    assert response.status == 200 and result["changed"] is True and result["review"] is None
    assert result["settings"] == {"hold_back_latch_time": 5, "autolock": expected}
    assert [root for root, _ in calls] == [_SETTINGS, _SETTINGS, _ROSTER, _SET_AUTO, _STATUS, _SETTINGS, _ROSTER]
    assert (await client.put(path, headers=headers, json=body)).status == 404


@pytest.mark.parametrize(("failure", "status", "sent"), [
    ("same", 200, False), ("other_lock", 404, False), ("calibration_changed", 404, False),
    ("verification", 409, True), ("verification_after_acceptance", 428, True),
    ("uncertain", 412, True), ("new_lock_after_write", 412, True),
])
async def test_autolock_stops_before_conflict_and_requires_reconciliation_after_dispatch(hass_client, settings, failure, status, sent):
    *_, calls, control = settings
    client, path, headers = await review_autolock(hass_client, settings)
    control["expected_patch"] = {"autoLockActive": True}
    if failure == "other_lock":
        control[_ROSTER] = {"res": "OK", "devices": [_FRESH_LOCK, {**_FRESH_LOCK, "code": "04"}]}
    elif failure == "calibration_changed":
        control["calibration"] = 1
    elif failure == "verification":
        control["challenge"] = _SET_AUTO
    elif failure == "verification_after_acceptance":
        control["challenge"] = _STATUS

    async def accept(root):
        if root == _SET_AUTO and failure == "new_lock_after_write":
            control["current_active"] = True
            control[_ROSTER] = {"res": "OK", "devices": [_FRESH_LOCK, {**_FRESH_LOCK, "code": "04"}]}

    control["hook"] = accept
    response = await client.put(path, headers=headers, json={"active": failure != "same"})
    assert response.status == status
    assert [root for root, _ in calls].count(_SET_AUTO) == int(sent)
    assert (await client.put(path, headers=headers, json={"active": True})).status == 404


@pytest.mark.parametrize("reason", ["legacy", "two_locks", "unknown_calibration", "aggregate_only", "old_client"])
async def test_autolock_requires_one_selected_lock_with_an_authoritative_review(hass_client, settings, reason):
    entry, coordinator, _, stored, _, _, calls, control = settings
    stored["panel"] = "SDVFAST" if reason == "legacy" else "SDVECUD"
    if reason == "two_locks":
        stored["devices"].append({"type": "DR", "id_service": "519", "code": "04", "id": "another-lock", "is_active": False})
    elif reason == "unknown_calibration":
        control["calibration"] = None
    elif reason == "aggregate_only":
        control[_SETTINGS] = {"res": "OK", "zoneId": "DR03", "features": {"holdBackLatchTime": 5, "calibrationType": 2}}
    path, headers = route(entry, coordinator)
    client = await hass_client()
    preparation = "request" if reason == "old_client" else "settings"
    response = await client.post(path, headers={**headers, _REVIEW: preparation})
    result = await response.json()
    assert response.status == 200 and result.get("autolock_editable") in (None, False)
    assert bool(result["review"]) == (reason != "legacy")
    if reason == "aggregate_only":
        assert result["settings"]["autolock"] == {"active": True, "timeout_seconds": 300}
    review = result["review"] or "0" * 32
    assert (await client.put(path, headers={**headers, _REVIEW: review}, json={"active": True})).status == 404
    assert all(root not in {_ROSTER, _SET_AUTO} for root, _ in calls)


@pytest.mark.parametrize("immediate", [False, True])
async def test_selected_lock_write_matches_one_official_mutation_and_an_independent_read(
    hass, hass_client, settings, immediate, caplog,
):
    entry, _, _, _, _, _, calls, control = settings
    client, path, headers = await review_assistant(hass_client, settings)
    assert management_catalog(hass, entry.entry_id)["selected"]["smart_lock_assistant_edit"] is True
    assert [root for root, _ in calls] == [_SETTINGS]
    if immediate:
        control[_SET] = {"res": "OK"}

    async def accept(root):
        if root == _SET:
            control["current_seconds"] = 10
    control["hook"] = accept
    with caplog.at_level("DEBUG"):
        response = await client.put(path, headers=headers, json={"seconds": 10})
        observed = await response.json()
    assert response.status == 200 and observed["review"] is None and observed["changed"] is True
    assert observed["settings"] == {"hold_back_latch_time": 10, "autolock": {"active": False, "timeout_seconds": 1800}}
    assert (await client.put(path, headers=headers, json={"seconds": 10})).status == 404
    assert [root for root, _ in calls] == [_SETTINGS, _SETTINGS, _SET, *([] if immediate else [_STATUS]), _SETTINGS]
    assert headers[_REVIEW] not in repr(management_catalog(hass, entry.entry_id)) + caplog.text


async def test_read_only_cases_and_strict_write_shape(hass, hass_client, settings):
    entry, coordinator, _, stored, _, _, calls, control = settings
    stored["panel"] = "SDVFAST"
    client = await hass_client()
    path, headers = route(entry, coordinator)
    assert management_catalog(hass, entry.entry_id)["selected"]["smart_lock_assistant_edit"] is False
    assert (await client.post(path, headers={**headers, _REVIEW: "bad"})).status == 400
    eligible = await client.post(path, headers={**headers, _REVIEW: "request"})
    assert eligible.status == 200 and (await eligible.json())["review"] is None
    stored["panel"] = "SDVECUD"
    control["current_seconds"] = 4
    path, headers = route(entry, coordinator)
    readonly = await client.post(path, headers={**headers, _REVIEW: "request"})
    assert readonly.status == 200 and (await readonly.json())["review"] is None
    for data in ({"seconds": "5"}, {"seconds": 4}, {"seconds": True}, {"seconds": 10, "unlock": True}, {}):
        assert (await client.put(path, headers={**headers, _REVIEW: "0" * 32}, json=data)).status == 400
    assert [root for root, _ in calls] == [_START, _POLL, _SETTINGS]


@pytest.mark.parametrize(("problem", "status", "sent"), [
    ("same", 200, 0), ("conflict", 404, 0), ("initial_challenge", 409, 1), ("accepted_challenge", 428, 1),
    ("no_readback", 412, 1), ("changed_auto_lock", 412, 1), ("timeout", 412, 1), ("pause", 503, 1),
])
async def test_guarded_results_distinguish_same_conflict_and_unconfirmed_after_submission(
    hass_client, settings, problem, status, sent,
):
    *_, calls, control = settings
    client, path, headers = await review_assistant(hass_client, settings)
    seconds = 5 if problem == "same" else 10
    if problem == "conflict":
        control["current_seconds"] = 3
    elif problem == "initial_challenge":
        control["challenge"] = _SET
    elif problem == "accepted_challenge":
        control["challenge"] = _STATUS

    async def outcome(root):
        if root == _SET:
            if problem == "timeout":
                raise TimeoutError
            if problem == "pause":
                raise MyVerisureServiceBlockedError("pause")
            if problem == "changed_auto_lock":
                control[_SETTINGS] = {"res": "OK", "zoneId": "03", "features": {
                    "holdBackLatchTime": 10, "autolock": {"active": True, "timeout": "1800"},
                }}
    control["hook"] = outcome
    response = await client.put(path, headers=headers, json={"seconds": seconds})
    assert response.status == status
    if status == 200:
        assert (await response.json())["changed"] is False
    assert [root for root, _ in calls].count(_SET) == sent
    assert (await client.put(path, headers=headers, json={"seconds": seconds})).status == 404


async def test_token_expires_and_cannot_be_submitted_from_another_browser(
    hass, hass_client, hass_admin_user, settings, monkeypatch,
):
    *_, calls, _ = settings
    client, path, headers = await review_assistant(hass_client, settings)
    token = await hass.auth.async_create_refresh_token(hass_admin_user, client_id="http://fixture.local")
    other = await hass_client(hass.auth.async_create_access_token(token))
    assert (await other.put(path, headers=headers, json={"seconds": 10})).status == 404
    coordinator = settings[1]
    monkeypatch.setattr("custom_components.my_verisure.coordinator.monotonic", lambda: coordinator._smart_lock_settings_review.deadline)
    assert (await client.put(path, headers=headers, json={"seconds": 10})).status == 404
    assert [root for root, _ in calls] == [_SETTINGS]


async def test_competing_save_and_expiry_during_preflight_cannot_submit(hass_client, settings, monkeypatch):
    _, coordinator, _, _, _, _, calls, control = settings
    client, path, headers = await review_assistant(hass_client, settings)
    deadline = coordinator._smart_lock_settings_review.deadline
    now = deadline - 1
    monkeypatch.setattr("custom_components.my_verisure.coordinator.monotonic", lambda: now)
    entered, finish = asyncio.Event(), asyncio.Event()

    async def preflight(root):
        assert root == _SETTINGS
        entered.set()
        await finish.wait()
    control["hook"] = preflight
    pending = asyncio.create_task(client.put(path, headers=headers, json={"seconds": 10}))
    try:
        await asyncio.wait_for(entered.wait(), 5)
        assert (await client.put(path, headers=headers, json={"seconds": 10})).status == 404
        now = deadline
    finally:
        finish.set()
    assert (await pending).status == 404
    assert [root for root, _ in calls] == [_SETTINGS, _SETTINGS]


@pytest.mark.parametrize(("panel", "expected"), [("SDVECUD", [_SETTINGS]), ("SDVFAST", [_START, _POLL, _POLL])])
async def test_exact_queries_and_native_links(hass, hass_client, admin, settings, panel, expected, monkeypatch, caplog):
    entry, coordinator, _, stored, _, device, calls, control = settings
    stored["panel"] = panel
    stored["services"] = [row for row in stored["services"] if row["id_service"] != "52"]
    notify = Mock()
    monkeypatch.setattr("custom_components.my_verisure.private_installation_entities.async_create", notify)
    buttons = []
    async_discover_private_device_links(entry, buttons.extend, SmartLockSettingsButton)
    assert len(buttons) == 2 and buttons[1].device_info["identifiers"] == device.identifiers
    path, headers = route(entry, coordinator)
    for button in buttons:
        button.hass = hass
        button.async_set_context(admin)
        assert button.available and not button.extra_state_attributes
        await button.async_press()
    assert notify.call_args_list[0].args[1].endswith("#smart-lock-settings)")
    assert notify.call_args_list[1].args[1].endswith(f"#smart-lock-settings-{headers[_DEVICE]})")
    assert not calls and not hass.services.has_service(DOMAIN, "smart_lock_settings")
    if panel == "SDVFAST":
        async def hook(root):
            if root == _POLL:
                result = {"res": "WAIT"} if calls[-1][1]["counter"] == 1 else {
                    "res": "OK", "deviceNumber": 3, "features": {
                        "holdBackLatchTime": 5, "autolock": {"active": False, "timeout": "1800"},
                    },
                }
                control[_POLL] = result
        control["hook"] = hook
    http = await hass_client()
    response = await http.post(path, headers=headers)
    result = await response.json()
    assert response.status == 200 and response.headers["Cache-Control"] == "no-store"
    assert result == {"entry_id": entry.entry_id, "scope": headers[_SCOPE], "reference": "physical_" + headers[_DEVICE],
                      "settings": {"hold_back_latch_time": 5, "autolock": {"active": False, "timeout_seconds": 1800}},
                      "received_at": result["received_at"]}
    assert [root for root, _ in calls] == expected
    catalog = repr(management_catalog(hass, entry.entry_id))
    for private in ("autolock", "synthetic-only-reference", "hold_back_latch_time"):
        assert private not in catalog + caplog.text
    stored["role"] = "MEMBER"
    assert not any(button.available for button in buttons)
    with pytest.raises(HomeAssistantError):
        await buttons[1].async_press()


@pytest.mark.parametrize("second_lock", ["none", "ineligible", "unregistered", "omitted_identity"])
async def test_aggregate_fallback_admits_only_one_unambiguous_lock(hass_client, settings, second_lock):
    entry, coordinator, _, stored, _, _, calls, control = settings
    stored["panel"] = "SDVECUD"
    control[_SETTINGS] = {"res": "OK", "zoneId": "03", "features": {"holdBackLatchTime": 0}}
    if second_lock != "none":
        stored["devices"].append({"type": "DR", "id_service": "519",
                                  "id": None if second_lock == "omitted_identity" else "additional", "code": "04",
                                  "is_active": second_lock != "ineligible"})
    path, headers = route(entry, coordinator)
    response = await (await hass_client()).post(path, headers=headers)
    assert response.status == 200
    result = (await response.json())["settings"]
    fallback = second_lock == "none"
    assert result["autolock"] == {"active": True if fallback else None, "timeout_seconds": 300 if fallback else None}
    assert [root for root, _ in calls] == ([_SETTINGS, _FALLBACK] if fallback else [_SETTINGS])


@pytest.mark.parametrize(("reason", "expected"), [
    ("mismatch", 404), ("timeout", 404), ("challenge", 409), ("blocked", 503), ("missing_reference", 404),
])
async def test_invalid_or_interrupted_provider_read_has_no_retry(hass_client, settings, reason, expected):
    entry, coordinator, _, stored, _, _, calls, control = settings
    if reason == "missing_reference":
        stored["panel"] = "SDVFAST"
        control[_START] = {"res": "WAIT"}
    else:
        stored["panel"] = "SDVECUD"
    if reason == "mismatch":
        control[_SETTINGS] = {"res": "OK", "zoneId": "DR103"}
    elif reason == "challenge":
        control["challenge"] = _SETTINGS
    elif reason in ("timeout", "blocked"):
        async def hook(root):
            if reason == "blocked":
                raise MyVerisureServiceBlockedError("synthetic")
            raise TimeoutError("synthetic")
        control["hook"] = hook
    path, headers = route(entry, coordinator)
    response = await (await hass_client()).post(path, headers=headers)
    assert response.status == expected and response.headers["Cache-Control"] == "no-store" and len(calls) == 1


@pytest.mark.parametrize("revoked", ["owner", "device", "session", "actor", "cancel", "exhausted"])
async def test_legacy_poll_stops_on_revocation_or_bounded_wait(
    hass, hass_client, hass_read_only_access_token, hass_admin_user, admin, settings, revoked, monkeypatch,
):
    entry, coordinator, session, stored, registry, device, calls, control = settings
    stored["panel"] = "SDVFAST"
    control[_POLL] = {"res": "WAIT"}
    monkeypatch.setattr(management_client, "_MAX_POLLS", 2)
    path, headers = route(entry, coordinator)
    http = await hass_client()
    readonly = await hass_client(hass_read_only_access_token)
    assert (await readonly.post(path, headers=headers)).status == 403
    assert (await http.post(path, headers={_SCOPE: headers[_SCOPE]})).status == 400
    assert (await http.post(path, headers={**headers, _DEVICE: "f" * 64})).status == 404
    assert not calls
    if revoked == "exhausted":
        assert (await http.post(path, headers=headers)).status == 404
        assert [root for root, _ in calls] == [_START, _POLL, _POLL]
        return
    start, finish = asyncio.Event(), asyncio.Event()

    async def hook(root):
        assert root == _START
        start.set()
        await finish.wait()
    control["hook"] = hook
    work = asyncio.create_task(http.post(path, headers=headers))
    try:
        await asyncio.wait_for(start.wait(), 5)
        assert (await http.post(path, headers=headers)).status == 404
        if revoked == "owner":
            stored["role"] = "MEMBER"
        elif revoked == "device":
            registry.async_update_device(device.id, disabled_by=dr.DeviceEntryDisabler.USER)
        elif revoked == "session":
            session.hash_token = "new-session"
        elif revoked == "actor":
            hass_admin_user.is_active = False
        else:
            for task in tuple(coordinator._operation_tasks):
                task.cancel()
    finally:
        finish.set()
    if revoked == "cancel":
        work.cancel()
        with pytest.raises(asyncio.CancelledError):
            await work
    else:
        assert (await work).status == 404
    assert [root for root, _ in calls] == [_START]
    button = SmartLockSettingsButton(coordinator, entry, None)
    button.hass = hass
    button.async_set_context(Context(user_id=admin.user_id, parent_id="automated"))
    with pytest.raises(HomeAssistantError):
        await button.async_press()
