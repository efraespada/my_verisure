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
_FEATURES = "features { holdBackLatchTime autolock { active timeout } }"


@pytest.fixture
def settings(locks, monkeypatch):
    entry, coordinator, session, stored, registry, device, _, _ = locks
    client = coordinator.composition_root.get.return_value
    calls = []
    control = {}

    async def execute(query, variables, headers, *, response_limit):
        assert response_limit == 65536 and headers["numinst"] == "test" and "Security" not in headers
        root = query.split("(")[0].removeprefix("query ")
        calls.append((root, variables))
        if root == _SETTINGS:
            assert query == (f"query {_SETTINGS}($numinst: String!, $panel: String!, $deviceId: String, $keytype: String, "
                             f"$deviceType: String) {{ {_SETTINGS}(numinst: $numinst, panel: $panel, deviceId: $deviceId, "
                             f"keytype: $keytype, deviceType: $deviceType) {{ res zoneId {_FEATURES} }} }}")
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
        else:
            assert root == _FALLBACK and variables == {"numinst": "test"}
            assert query == f"query {_FALLBACK}($numinst: String!) {{ {_FALLBACK}(numinst: $numinst) {{ active timeout }} }}"
        if hook := control.get("hook"):
            await hook(root)
        if control.get("challenge") == root:
            return challenge(root)
        defaults = {
            _SETTINGS: {"res": "OK", "zoneId": "DR03", "features": {"holdBackLatchTime": 5,
                                                                   "autolock": {"active": False, "timeout": "1800"}}},
            _START: {"res": "WAIT", "referenceId": "synthetic-only-reference"},
            _POLL: {"res": "OK", "deviceNumber": 3, "features": {"holdBackLatchTime": 5,
                                                               "autolock": {"active": False, "timeout": "1800"}}},
            _FALLBACK: {"active": True, "timeout": "300"},
        }
        return {"data": {root: control.get(root, defaults[root])}}

    monkeypatch.setattr(client, "_execute_query_direct", execute)
    return entry, coordinator, session, stored, registry, device, calls, control


def route(entry, coordinator):
    scope = coordinator.smart_lock_settings_scope()
    return f"/api/my_verisure/smart_lock_settings/{entry.entry_id}", {
        _SCOPE: scope.binding, _DEVICE: scope.targets[0].reference.removeprefix("physical_"),
    }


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
