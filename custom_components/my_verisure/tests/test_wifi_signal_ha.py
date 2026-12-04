"""Verify the installation Wi-Fi diagnostic and unchanged alarm polling."""

# flake8: noqa: F811

import asyncio
from dataclasses import replace
import time
from unittest.mock import Mock

import pytest
from homeassistant.core import Context
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr
from homeassistant.setup import async_setup_component

from custom_components.my_verisure.core.api import management_client
from custom_components.my_verisure.core.api.management_client import ManagementClient
from custom_components.my_verisure.core.application.coordinator_snapshot import persistable_snapshot
from custom_components.my_verisure.core.application.exceptions import MyVerisureServiceBlockedError
from custom_components.my_verisure.core.application.models.alarm import ArmResult
from custom_components.my_verisure.core.const import CONF_MANAGEMENT_ENABLED, DOMAIN
from custom_components.my_verisure.core.tests.unit.test_inbox_read_state_client import challenge
from custom_components.my_verisure.integration import async_setup
from custom_components.my_verisure.management_websocket import management_catalog
from custom_components.my_verisure.private_installation_entities import async_discover_private_installation_link
from custom_components.my_verisure.wifi_signal_entities import WifiSignalButton
from .test_panel_power_ha import admin, installation, power  # noqa:F401

SCOPE = "X-My-Verisure-Scope"
GRANT = {"id_service": "509", "active": True, "visible": True}
REFERENCE = "synthetic-only-reference"


@pytest.fixture
async def wifi_fixture(hass, monkeypatch, power):
    entry, coordinator, session, _, _, alarm_calls, raw_status = power
    snapshot = coordinator.data["detailed_installation"]["installation"]
    snapshot["services"].append(GRANT.copy())
    provider = ManagementClient(session)
    calls = []
    behavior = {"votes": []}

    async def execute(query, variables, headers, *, response_limit):
        assert headers["numinst"] == "test" and "Security" not in headers
        assert response_limit == 65536
        is_start = query.startswith("mutation ")
        prefix = "xSWifiFastStrength" if headers["panel"] in ("SDVFAST", "SDVFSW") else "xSWifiCuStrength"
        root = prefix if is_start else prefix + "Status"
        calls.append((root, variables))
        if hook := behavior.get("hook"):
            await hook(is_start)
        if issue := behavior.get("exception"):
            raise issue
        if is_start:
            assert query == f"mutation {root}($numinst: String!) {{ {root}(numinst: $numinst) {{ res referenceId }} }}"
            assert variables == {"numinst": "test"}
            if "start_packet" in behavior:
                return behavior["start_packet"]
            return {"data": {root: {"res": "WAIT", "referenceId": REFERENCE}}}
        fields = "res status connectedToRouter" if prefix == "xSWifiFastStrength" else "res status"
        assert query == (
            f"query {root}($numinst: String!, $referenceId: String!, $counter: Int!) "
            f"{{ {root}(numinst: $numinst, referenceId: $referenceId, counter: $counter) {{ {fields} }} }}"
        )
        assert variables == {"numinst": "test", "referenceId": REFERENCE, "counter": variables["counter"]}
        if "status_packet" in behavior:
            return behavior["status_packet"]
        row = behavior["votes"].pop(0) if behavior["votes"] else {"res": "OK", "status": "3", "connectedToRouter": True}
        return {"data": {root: row}}

    coordinator.composition_root.get.return_value = provider
    monkeypatch.setattr(provider, "_execute_query_direct", execute)
    monkeypatch.setattr(management_client, "_POLL_SECONDS", 0)
    assert await async_setup_component(hass, "http", {})
    assert await async_setup(hass, {})
    return entry, coordinator, session, snapshot, alarm_calls, raw_status, calls, behavior


def path(entry):
    return f"/api/my_verisure/wifi_signal/{entry.entry_id}"


def scope_for(hass, entry):
    return management_catalog(hass, entry.entry_id)["selected"]["wifi_signal_scope"]


async def admit_connected(hass, fixture, panel="SDVFAST"):
    entry, coordinator, _, _, _, raw_status, _, _ = fixture
    coordinator.data["detailed_installation"]["installation"]["panel"] = panel
    raw_status["wifi"] = True
    await coordinator._async_refresh_alarm_only()
    scope = scope_for(hass, entry)
    assert isinstance(scope, str) and len(scope) == 64
    return {SCOPE: scope}


@pytest.mark.parametrize("panel, language, title, root", [
    ("SDVFAST", "es", "Señal Wi-Fi del panel Verisure", "xSWifiFastStrength"),
    ("SDVECUD", "en", "Verisure panel Wi-Fi signal", "xSWifiCuStrength"),
])
async def test_exact_fresh_diagnostic_from_the_installation_button(
    hass, hass_client, admin, wifi_fixture, panel, language, title, root, monkeypatch, caplog,
):
    entry, coordinator, _, _, alarm_calls, _, calls, behavior = wifi_fixture
    buttons = []
    async_discover_private_installation_link(entry, buttons.extend, WifiSignalButton)
    assert not calls and not buttons and not scope_for(hass, entry)
    current = await admit_connected(hass, wifi_fixture, panel)
    button, = buttons
    button.hass = hass
    hass.config.language = language
    notify = Mock()
    monkeypatch.setattr("custom_components.my_verisure.private_installation_entities.async_create", notify)
    button.async_set_context(admin)
    await button.async_press()
    assert button.available and not button.extra_state_attributes
    assert not calls and len(alarm_calls) == 1
    assert not hass.services.has_service(DOMAIN, "wifi_signal")
    assert f"/my-verisure?config_entry_id={entry.entry_id}#wifi-signal" in notify.call_args.args[1]
    assert notify.call_args.kwargs["title"] == title
    before = time.time()
    behavior["votes"] = [{"res": "WAIT"}, {"res": "OK", "status": "4", "connectedToRouter": True}]
    http = await hass_client()
    response = await http.post(path(entry), headers=current)
    assert response.status == 200 and response.headers["Cache-Control"] == "no-store"
    result = await response.json()
    assert result == {"entry_id": entry.entry_id, "scope": current[SCOPE],
                      "reading": {"state": "measured", "level": 4}, "received_at": result["received_at"]}
    assert before <= result["received_at"] <= time.time()
    assert calls == [(root, {"numinst": "test"}),
                     (root + "Status", {"numinst": "test", "referenceId": REFERENCE, "counter": 1}),
                     (root + "Status", {"numinst": "test", "referenceId": REFERENCE, "counter": 2})]
    assert len(alarm_calls) == 1
    catalog = repr(management_catalog(hass, entry.entry_id))
    for private in (REFERENCE, "connectedToRouter", str(result["received_at"])):
        assert private not in catalog and private not in caplog.text
    assert "panel_wifi" not in repr(coordinator.data["alarm_status"])
    assert "panel_wifi" not in repr(persistable_snapshot(coordinator.data))


@pytest.mark.parametrize("permission", ["owner", "device", "refresh", "account", "entry", "network", "stale", "service"])
async def test_measurement_requires_current_grant_connected_receipt_and_exact_entry(
    hass, hass_client, admin, wifi_fixture, permission,
):
    entry, coordinator, session, _, _, raw, calls, _ = wifi_fixture
    current = await admit_connected(hass, wifi_fixture)
    http = await hass_client()
    url = path(entry)
    if permission == "owner":
        coordinator.data["detailed_installation"]["installation"]["role"] = "MEMBER"
    elif permission == "device":
        registry = dr.async_get(hass)
        device = registry.async_get_device(identifiers={(DOMAIN, entry.entry_id)})
        assert device is not None
        registry.async_update_device(device.id, disabled_by=dr.DeviceEntryDisabler.USER)
    elif permission == "refresh":
        raw["wifi"] = False
        await coordinator._async_refresh_alarm_only()
    elif permission == "account":
        session.hash_token = coordinator.get_session_hash.return_value = "rotated-session"
    elif permission == "entry":
        url = url.replace(entry.entry_id, "other")
    elif permission == "network":
        coordinator._wifi_form_revision = coordinator.wifi_form_generation() + 1
    elif permission == "stale":
        receipt = coordinator.data["panel_wifi_receipt"]
        coordinator.data["panel_wifi_receipt"] = replace(receipt, observed_at=time.time() - 661)
    else:
        coordinator.data["detailed_installation"]["installation"]["services"][-1]["active"] = False
    response = await http.post(url, headers=current)
    assert response.status == 404 and response.headers["Cache-Control"] == "no-store" and not calls
    button = WifiSignalButton(coordinator, entry)
    button.hass = hass
    button.async_set_context(admin)
    if permission == "entry":
        assert button.available
    else:
        assert not button.available
        with pytest.raises(HomeAssistantError):
            await button.async_press()


async def test_http_and_native_check_current_actor_and_refuse_arbitrary_targets(
    hass, hass_client, hass_read_only_access_token, hass_client_no_auth, admin, wifi_fixture,
):
    entry, coordinator, _, _, _, _, calls, _ = wifi_fixture
    current = await admit_connected(hass, wifi_fixture)
    http = await hass_client()
    read_only = await hass_client(hass_read_only_access_token)
    no_auth = await hass_client_no_auth()
    assert (await read_only.post(path(entry), headers=current)).status == 403
    assert (await no_auth.post(path(entry), headers=current)).status == 401
    assert (await http.get(path(entry), headers=current)).status == 405
    assert (await http.post(path(entry), headers={SCOPE: "0" * 64})).status == 404
    assert (await http.post(path(entry) + "?numinst=other", headers=current)).status == 400
    assert (await http.post(path(entry), headers=current, json={"numinst": "other"})).status == 400
    button = WifiSignalButton(coordinator, entry)
    button.hass = hass
    button.async_set_context(Context(user_id=admin.user_id, parent_id="automated"))
    with pytest.raises(HomeAssistantError):
        await button.async_press()
    assert not calls
    hass.config_entries.async_update_entry(entry, options={CONF_MANAGEMENT_ENABLED: False})
    assert (await http.post(path(entry), headers=current)).status == 404 and not calls


@pytest.mark.parametrize("outcome, status, packets", [
    ("initial_challenge", 409, 1), ("poll_challenge", 428, 2), ("poll_device_proof", 428, 2),
    ("timeout", 404, 1), ("pause", 503, 1), ("no_reference", 404, 1), ("exhausted", 404, 13),
])
async def test_denials_and_pacing_do_not_repeat_the_diagnostic_start(hass, hass_client, wifi_fixture, outcome, status, packets):
    entry, _, _, _, _, _, calls, behavior = wifi_fixture
    current = await admit_connected(hass, wifi_fixture)
    if outcome == "initial_challenge":
        behavior["start_packet"] = challenge("xSWifiFastStrength")
    elif outcome == "poll_challenge":
        behavior["status_packet"] = challenge("xSWifiFastStrengthStatus")
    elif outcome == "poll_device_proof":
        behavior["status_packet"] = challenge("xSWifiFastStrengthStatus", auth_type="OTP-DEVICE")
    elif outcome == "timeout":
        behavior["exception"] = TimeoutError("synthetic private timeout")
    elif outcome == "pause":
        behavior["exception"] = MyVerisureServiceBlockedError("paused")
    elif outcome == "no_reference":
        behavior["start_packet"] = {"data": {"xSWifiFastStrength": {"res": "OK"}}}
    else:
        behavior["votes"] = [{"res": "WAIT"}] * 12
    http = await hass_client()
    response = await http.post(path(entry), headers=current)
    assert response.status == status and response.headers["Cache-Control"] == "no-store"
    assert len(calls) == packets and sum(root == "xSWifiFastStrength" for root, _ in calls) == 1
    assert "synthetic private timeout" not in await response.text()


@pytest.mark.parametrize("revoked", ["owner", "actor", "network"])
async def test_late_revocation_or_concurrency_discards_the_signal(hass, hass_client, hass_admin_user, wifi_fixture, revoked):
    entry, coordinator, _, _, _, _, calls, behavior = wifi_fixture
    current = await admit_connected(hass, wifi_fixture)
    http = await hass_client()
    waiting, release = asyncio.Event(), asyncio.Event()

    async def hold(is_start):
        if not is_start:
            waiting.set()
            await release.wait()

    behavior["hook"] = hold
    pending = asyncio.create_task(http.post(path(entry), headers=current))
    try:
        await asyncio.wait_for(waiting.wait(), timeout=5)
        assert (await http.post(path(entry), headers=current)).status == 404
        if revoked == "owner":
            coordinator.data["detailed_installation"]["installation"]["role"] = "MEMBER"
        elif revoked == "actor":
            hass_admin_user.is_active = False
        else:
            coordinator._wifi_form_revision = coordinator.wifi_form_generation() + 1
    finally:
        release.set()
    response = await pending
    assert response.status == 404 and response.headers["Cache-Control"] == "no-store"
    assert "measured" not in await response.text() and len(calls) == 2


async def test_unrelated_local_alarm_result_does_not_refresh_connection_receipt(hass, wifi_fixture):
    entry, coordinator, _, _, alarm_calls, _, calls, _ = wifi_fixture
    current = await admit_connected(hass, wifi_fixture)
    receipt = coordinator.data["panel_wifi_receipt"]
    await coordinator._async_apply_command_state(ArmResult(True, "synthetic", confirmed_state="D"))
    assert coordinator.data["panel_wifi_receipt"] is receipt
    assert scope_for(hass, entry) == current[SCOPE] and len(alarm_calls) == 1 and not calls
