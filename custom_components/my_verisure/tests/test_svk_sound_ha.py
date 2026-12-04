"""Exercise the shared keypad sound links and one selected provider read."""

# flake8: noqa: F811

import asyncio
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr
from homeassistant.setup import async_setup_component

from custom_components.my_verisure.core.api import management_client
from custom_components.my_verisure.core.api.management_client import ManagementClient
from custom_components.my_verisure.core.application.exceptions import MyVerisureServiceBlockedError
from custom_components.my_verisure.core.tests.unit.test_inbox_read_state_client import challenge
from custom_components.my_verisure.integration import async_setup
from custom_components.my_verisure.management_websocket import management_catalog
from custom_components.my_verisure.svk_sound_entities import async_discover_svk_sound
from .test_management_services import admin, installation  # noqa:F401


ROOT = "xSGetSVKConfig"
UPDATE = "xSUpdateSVKConfig"
STATUS = "xSUpdateSVKConfigStatus"
LEVELS = {"entry_exit": 62, "general": 77, "voice": 90}
DESIRED = {**LEVELS, "voice": 75}
READBACK = {"beepsEntryExitFeedbackDb": 62, "soundsDb": 77, "voiceDb": 90}


@pytest.fixture
async def keypads(hass, installation, monkeypatch):
    entry, _, coordinator, _ = installation
    stored = coordinator.data["detailed_installation"]["installation"]
    for zone in ("VV01", "VV02"):
        stored["devices"].append({"type": "VV", "code": zone[2:], "id_service": "508", "is_active": True,
            "id": "synthetic-private-" + zone, "name": "<keypad " + zone + ">", "zone_id": zone,
            "serial_number": "synthetic-serial-" + zone})
    registry = dr.async_get(hass)
    coordinator.async_update_listeners()
    session = Mock(hash_token="session", get_current_session_data=Mock(return_value={"user": "synthetic-owner"}))
    client = ManagementClient(session)
    coordinator.composition_root.get.return_value = client
    calls = []
    control = {"values": READBACK.copy(), "status": ["WAIT", "OK"]}

    async def execute(query, variables, headers):
        root = query.split("(", 1)[0].split()[-1]
        calls.append((root, variables))
        assert headers["numinst"] == "test" and "Security" not in headers
        if hook := control.get("hook"):
            await hook()
        if override := control.get("override"):
            if (response := await override(root, variables)) is not None:
                return response
        if root == UPDATE:
            assert query == ("mutation xSUpdateSVKConfig($numinst: String!, $zoneId: String!, $input: XSUpdateSVKConfigInput!) "
                             "{ xSUpdateSVKConfig(numinst: $numinst, zoneId: $zoneId, input: $input) { res referenceId } }")
            assert variables == {"numinst": "test", "zoneId": "VV02", "input": {**READBACK, "voiceDb": 75}}
            if not control.get("ignore_update"):
                control["values"] = variables["input"]
            return {"data": {UPDATE: {"res": "OK", "referenceId": "synthetic-private-reference"}}}
        if root == STATUS:
            assert query == ("query xSUpdateSVKConfigStatus($numinst: String!, $referenceId: String!, $counter: Int!) "
                             "{ xSUpdateSVKConfigStatus(numinst: $numinst, referenceId: $referenceId, counter: $counter) { res } }")
            assert variables == {"numinst": "test", "referenceId": "synthetic-private-reference", "counter": 3 - len(control["status"])}
            return {"data": {STATUS: {"res": control["status"].pop(0)}}}
        assert query == ("query xSGetSVKConfig($numinst: String!, $zoneId: String!) { xSGetSVKConfig(numinst: $numinst, "
                         "zoneId: $zoneId) { res zoneId serialNumber beepsEntryExitFeedbackDb soundsDb voiceDb } }")
        assert variables == {"numinst": "test", "zoneId": "VV02"}
        return control.get("packet", {"data": {ROOT: {"res": "OK", "zoneId": "VV02",
            "serialNumber": "synthetic-serial-VV02", **control["values"],
            "location": "synthetic-private-location"}}})

    monkeypatch.setattr(management_client, "_POLL_SECONDS", 0)
    monkeypatch.setattr(client, "_execute_query_direct", execute)
    assert await async_setup_component(hass, "http", {})
    assert await async_setup(hass, {})
    return entry, coordinator, session, stored, registry, calls, control


def route(entry, coordinator):
    scope = coordinator.svk_sound_scope()
    selected = next(target for target in scope.targets if target.zone == "VV02")
    return f"/api/my_verisure/svk_sound/{entry.entry_id}", {
        "X-My-Verisure-Scope": scope.binding, "X-My-Verisure-Device": selected.reference.removeprefix("physical_"),
    }


async def test_devices_open_their_exact_private_targets_without_calling_the_provider(
    hass, hass_client, admin, keypads, monkeypatch, caplog,
):
    entry, coordinator, _, stored, registry, calls, _ = keypads
    messages = Mock()
    monkeypatch.setattr("custom_components.my_verisure.private_installation_entities.async_create", messages)
    path, headers = route(entry, coordinator)
    ref = "physical_" + headers["X-My-Verisure-Device"]
    key_device = registry.async_get_device_by_identifier(("my_verisure", ref), entry.entry_id)
    registry.async_update_device(key_device.id, disabled_by=dr.DeviceEntryDisabler.USER)
    buttons = []
    async_discover_svk_sound(SimpleNamespace(runtime_data=None), buttons.extend)
    service = next(item for item in stored["services"] if item["id_service"] == "508")
    service["active"] = False
    async_discover_svk_sound(entry, buttons.extend)
    assert not buttons
    service["active"] = True
    coordinator.async_update_listeners()
    assert len(buttons) == 2  # Installation and the other keypad.
    registry.async_update_device(key_device.id, disabled_by=None)
    unrelated = registry.async_get_or_create(config_entry_id=entry.entry_id, identifiers={("my_verisure", "synthetic-unrelated")})
    registry.async_remove_device(unrelated.id)
    await hass.async_block_till_done()
    coordinator.async_update_listeners()
    assert len(buttons) == 3

    installation_button = next(button for button in buttons if button._reference is None)
    native = next(button for button in buttons if button.device_info["identifiers"] == key_device.identifiers)
    assert native.available and not native.extra_state_attributes
    for button in (installation_button, native):
        button.hass = hass
        button.async_set_context(admin)
        await button.async_press()
    assert messages.call_args_list[0].args[1].endswith("#svk-sound)")
    assert messages.call_args.args[1].endswith(f"#svk-sound-{headers['X-My-Verisure-Device']})")
    assert headers["X-My-Verisure-Scope"] not in messages.call_args.args[1]
    assert not calls
    catalog = management_catalog(hass, entry.entry_id)["selected"]
    assert ref in catalog["svk_sound_devices"] and len(catalog["svk_sound_devices"]) == 2
    assert "synthetic-serial-" not in repr(catalog) and "zoneId" not in repr(catalog)

    with caplog.at_level("DEBUG"):
        response = await (await hass_client()).post(path, headers=headers)
        result = await response.json()
    assert response.status == 200 and response.headers["Cache-Control"] == "no-store"
    assert result.pop("received_at") > 0
    assert len(result.pop("review")) == 32 and result.pop("changed") is None
    assert result == {"entry_id": entry.entry_id, "scope": headers["X-My-Verisure-Scope"], "reference": ref,
                      "levels": {"entry_exit": 62, "general": 77, "voice": 90}}
    assert len(calls) == 1 and not coordinator.async_login.await_count
    assert "synthetic-serial-" not in caplog.text and "synthetic-private-" not in caplog.text
    stored["devices"][-1]["is_active"] = False
    assert not native.available and installation_button.available
    with pytest.raises(HomeAssistantError):
        await native.async_press()


@pytest.mark.parametrize(("kind", "status"), [("challenge", 409), ("blocked", 503), ("timeout", 404), ("wrong_zone", 404)])
async def test_sound_read_stops_on_verification_backoff_or_wrong_hardware(hass_client, keypads, kind, status):
    entry, coordinator, _, _, _, calls, control = keypads
    if kind == "challenge":
        control["packet"] = challenge(ROOT)
    elif kind == "wrong_zone":
        control["packet"] = {"data": {ROOT: {"res": "OK", "zoneId": "VV01", "voiceDb": 90}}}
    else:
        async def hook():
            if kind == "blocked":
                raise MyVerisureServiceBlockedError("synthetic-private-failure")
            raise TimeoutError("synthetic-private-failure")
        control["hook"] = hook
    path, headers = route(entry, coordinator)
    result = await (await hass_client()).post(path, headers=headers)
    assert result.status == status and result.headers["Cache-Control"] == "no-store"
    assert len(calls) == 1 and "synthetic-private-" not in await result.text()


@pytest.mark.parametrize("revocation", ["role", "roster", "registry", "transport", "admin"])
async def test_competing_or_revoked_sound_read_cannot_publish(
    hass_client, hass_read_only_access_token, hass_admin_user, keypads, revocation,
):
    entry, coordinator, session, stored, registry, calls, control = keypads
    path, headers = route(entry, coordinator)
    http = await hass_client()
    guest = await hass_client(hass_read_only_access_token)
    assert (await guest.post(path, headers=headers)).status == 403
    assert (await http.post(path, headers={**headers, "X-My-Verisure-Scope": "f" * 64})).status == 404
    assert (await http.post(path, headers={**headers, "X-My-Verisure-Device": "f" * 64})).status == 404
    assert (await http.post(path, headers={**headers, "X-My-Verisure-Device": "VV02"})).status == 400
    assert not calls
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
        elif revocation == "roster":
            stored["devices"][-1]["serial_number"] = "replaced"
        elif revocation == "registry":
            ref = "physical_" + headers["X-My-Verisure-Device"]
            device = registry.async_get_device_by_identifier(("my_verisure", ref), entry.entry_id)
            registry.async_update_device(device.id, disabled_by=dr.DeviceEntryDisabler.USER)
        elif revocation == "transport":
            session.hash_token = "new-session"
        else:
            hass_admin_user.is_active = False
    finally:
        finish.set()
    result = await pending
    assert result.status == 404 and len(calls) == 1


async def reviewed(http, path, headers):
    response = await http.post(path, headers=headers)
    assert response.status == 200
    return {**headers, "X-My-Verisure-Review": (await response.json())["review"]}


async def test_sound_edit_targets_one_keypad_and_requires_status_and_full_readback(hass_client, keypads, caplog):
    entry, coordinator, _, _, _, calls, _ = keypads
    path, headers = route(entry, coordinator)
    http = await hass_client()
    review = await reviewed(http, path, headers)
    with caplog.at_level("DEBUG"):
        result = await http.put(path, headers=review, json=DESIRED)
        assert result.status == 200 and result.headers["Cache-Control"] == "no-store"
        body = await result.json()
    assert body["levels"] == DESIRED and body["changed"] is True and body["review"] != review["X-My-Verisure-Review"]
    assert [root for root, _ in calls] == [ROOT, ROOT, UPDATE, STATUS, STATUS, ROOT]
    assert "synthetic-private-reference" not in repr(body) + caplog.text and "synthetic-serial" not in repr(body)
    assert (await http.put(path, headers=review, json=DESIRED)).status == 404 and len(calls) == 6


@pytest.mark.parametrize(("kind", "status", "sequence"), [
    ("no-op", 200, [ROOT]), ("race", 404, [ROOT]), ("serial", 404, [ROOT]), ("expired", 404, []),
    ("challenge", 409, [ROOT, UPDATE]), ("poll_challenge", 428, [ROOT, UPDATE, STATUS]),
    ("readback_challenge", 428, [ROOT, UPDATE, STATUS, STATUS, ROOT]),
    ("blocked", 503, [ROOT, UPDATE]), ("timeout", 412, [ROOT, UPDATE]),
    ("status_error", 412, [ROOT, UPDATE, STATUS]), ("mismatch", 412, [ROOT, UPDATE, STATUS, STATUS, ROOT]),
    ("status_revocation", 412, [ROOT, UPDATE, STATUS]), ("readback_serial", 412, [ROOT, UPDATE, STATUS, STATUS, ROOT]),
    ("immediate", 200, [ROOT, UPDATE, ROOT]), ("expiry_during", 412, [ROOT, UPDATE]),
    ("incomplete", 200, []),
])
async def test_sound_edit_never_replays_and_reports_provider_phase(hass_client, keypads, monkeypatch, kind, status, sequence):
    entry, coordinator, _, stored, _, calls, control = keypads
    if kind == "readback_serial":
        stored["devices"][-1].pop("serial_number")
    path, headers = route(entry, coordinator)
    http = await hass_client()
    if kind == "incomplete":
        control["values"]["voiceDb"] = None
        response = await http.post(path, headers=headers)
        assert response.status == status and (await response.json())["review"] is None
        return
    review = await reviewed(http, path, headers)
    calls.clear()
    if kind == "expired":
        monkeypatch.setattr("custom_components.my_verisure.coordinator.monotonic", lambda: float("inf"))
    if kind == "race":
        control["values"]["soundsDb"] = 70
    if kind == "mismatch":
        control["ignore_update"] = True

    async def override(root, variables):
        if (kind, root) in (("challenge", UPDATE), ("poll_challenge", STATUS)) or (
            kind == "readback_challenge" and root == ROOT and len(calls) == 5
        ):
            return challenge(root)
        if kind == "serial" and root == ROOT:
            return {"data": {ROOT: {"res": "OK", "zoneId": "VV02", "serialNumber": "replaced", **READBACK}}}
        if kind == "blocked" and root == UPDATE:
            raise MyVerisureServiceBlockedError("synthetic-private-failure")
        if kind == "timeout" and root == UPDATE:
            raise TimeoutError("synthetic-private-failure")
        if kind == "status_error" and root == STATUS:
            return {"data": {STATUS: {"res": "ERROR"}}}
        if kind == "status_revocation" and root == STATUS:
            stored["role"] = "MEMBER"
        if kind == "readback_serial" and root == ROOT and len(calls) == 5:
            return {"data": {ROOT: {"res": "OK", "zoneId": "VV02", "serialNumber": "replaced", **control["values"]}}}
        if kind == "immediate" and root == UPDATE:
            control["values"] = variables["input"]
            return {"data": {UPDATE: {"res": "OK"}}}
        if kind == "expiry_during" and root == UPDATE:
            monkeypatch.setattr("custom_components.my_verisure.coordinator.monotonic", lambda: float("inf"))
        return None

    control["override"] = override
    result = await http.put(path, headers=review, json=LEVELS if kind == "no-op" else DESIRED)
    assert result.status == status and result.headers["Cache-Control"] == "no-store"
    if status == 200:
        assert (await result.json())["changed"] == (kind != "no-op")
    assert [root for root, _ in calls] == sequence
    assert (await http.put(path, headers=review, json=DESIRED)).status == 404
    assert len(calls) == len(sequence)


async def test_invalid_or_competing_changes_leave_no_additional_provider_effects(hass_client, hass_read_only_access_token, keypads):
    entry, coordinator, _, _, _, calls, control = keypads
    path, headers = route(entry, coordinator)
    http, guest = await hass_client(), await hass_client(hass_read_only_access_token)
    review = await reviewed(http, path, headers)
    assert (await guest.put(path, headers=review, json=DESIRED)).status == 403
    assert (await http.put(path, headers=headers, json=DESIRED)).status == 400
    assert (await http.put(path, headers=review, json={**DESIRED, "voice": 70})).status == 400
    [other] = [target.reference for target in coordinator.svk_sound_scope().targets if target.zone != "VV02"]
    assert (await http.put(path, headers={**review, "X-My-Verisure-Device": other[9:]}, json=DESIRED)).status == 404
    invalid_json = ['{"voice":90,"voice":75}', '[62,77,75]', '"' + 'x' * 513 + '"']
    for body in invalid_json:
        result = await http.put(path, headers={**review, "Content-Type": "application/json"}, data=body)
        assert result.status == 400 and result.headers["Cache-Control"] == "no-store"
    assert len(calls) == 1

    entered, finish = asyncio.Event(), asyncio.Event()

    async def hook():
        entered.set()
        await finish.wait()

    control["hook"] = hook
    pending = asyncio.create_task(http.put(path, headers=review, json=DESIRED))
    try:
        await asyncio.wait_for(entered.wait(), 5)
        assert (await http.put(path, headers=review, json=DESIRED)).status == 404
    finally:
        finish.set()
    assert (await pending).status == 200
    assert [root for root, _ in calls].count(UPDATE) == 1
