"""Exercise the shared Keyring entry through HA WebSocket and private REST."""

# flake8: noqa: F811
import asyncio
import json
import re
from unittest.mock import Mock

import pytest
from homeassistant.components.config import config_entries as config_entry_api
from homeassistant.core import Context
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr
from homeassistant.setup import async_setup_component

from custom_components.my_verisure.core.api import management_client
from custom_components.my_verisure.core.api.management_client import ManagementClient
from custom_components.my_verisure.core.application.exceptions import MyVerisureServiceBlockedError
from custom_components.my_verisure.core.application import protected_key_activation as activation_policy
from custom_components.my_verisure.core.application.protected_key_activation import KeyActivationVerificationRequired
from custom_components.my_verisure.core.tests.unit.test_protected_key_activation import denial, hardware_key
from custom_components.my_verisure.key_activation_config_flow import KeyActivationConfigFlow
from custom_components.my_verisure.keyring import async_discover_key_controls
from custom_components.my_verisure.management_websocket import async_setup_management_catalog, management_catalog
from .test_keyring import request
from .test_management_services import installation  # noqa:F401


@pytest.fixture
async def activation(hass, installation, enable_custom_integrations, monkeypatch):
    entry, _, coordinator, _ = installation
    stored = coordinator.data["detailed_installation"]["installation"]
    stored["panel"] = "SDVECU"
    stored["services"].append({"id_service": "40", "active": True, "visible": True})
    coordinator._async_ensure_installation_context.return_value = ("SDVECU", "permissions")
    session = Mock(hash_token="session", get_current_session_data=Mock(return_value={"user": "fixture-owner"}))
    client = ManagementClient(session)
    coordinator.composition_root.get.return_value = client
    calls = []
    row = hardware_key(user={"idUser": "invented-assignment"}, alias="Invented <key>")
    behavior = {"sms": True, "readback": True, "ack": True}
    original_rollout = activation_policy.key_activation_followup

    def rollout(context):
        if context.panel == "SDVFAST" and context.services.get("40") is not None:
            return behavior.get("rollout")
        return original_rollout(context)

    async def execute(query, variables, headers):
        root = re.match(r"(?:query|mutation) (\w+)\(", query)[1]
        calls.append(root)
        if behavior.get("blocked") == root:
            raise MyVerisureServiceBlockedError("fixture paused")
        assert headers["numinst"] == "test" and headers["panel"] == stored["panel"]
        if root == "xSKeys":
            assert ("lostKey" in query) is (stored["panel"] == "SDVECU" or behavior.get("rollout") is not None)
            data = {"keysList": [row.copy(), hardware_key(lix="inactive-slot", lixCu="inactive-cu",
                                                           serialNumber="inactive-serial", activate=False)]}
        elif root == "xSSendOtp":
            assert "Security" not in headers
            data = {"res": "OK" if behavior["ack"] else "KO"}
        elif root == "xSUpdateKeyTrackingStatus":
            if "Security" not in headers:
                challenge = denial(root)
                challenge["errors"][0]["data"]["auth-otp-hash"] = "synthetic-tracking"
                return challenge
            assert json.loads(headers["Security"])["token"] == "654321"
            assert variables["input"] == {"lix": row["lix"], "sendEmail": row["sendEmail"],
                                           "sendPush": row["sendPush"], "controlled": 0}
            data = {"res": "OK"}
        else:
            assert root == "xSUpdateKey"
            if behavior["sms"] and "Security" not in headers:
                return denial()
            if behavior["sms"]:
                assert json.loads(headers["Security"])["token"] == "012345"
            if behavior["readback"]:
                row["activate"] = variables["input"]["activate"] == 1
            data = {"res": "OK"}
        return {"data": {root: data}}

    monkeypatch.setattr(activation_policy, "key_activation_followup", rollout)
    monkeypatch.setattr(management_client, "_POLL_SECONDS", 0)
    monkeypatch.setattr(client, "_execute_query_direct", execute)
    assert await async_setup_component(hass, "config", {})
    config_entry_api.async_setup(hass)
    async_setup_management_catalog(hass)
    return entry, coordinator, row, calls, behavior


async def _select(client, entry):
    inventory = (await request(client, "read", config_entry_id=entry.entry_id))["result"]
    first, second = inventory["items"]
    assert first["can_change_activation"] and not second["can_change_activation"]
    assert not first["can_rename"] and not second["can_rename"]
    result = await request(client, "activation", config_entry_id=entry.entry_id, device_id=first["device_id"])
    assert result["success"] and result["result"]["type"] == "form"
    return first["device_id"], "/api/config/config_entries/flow/" + result["result"]["flow_id"]


async def test_device_button_and_keyring_open_one_private_confirmed_sms_change(hass, hass_ws_client, hass_client, hass_owner_user, hass_read_only_user, activation, monkeypatch):
    entry, coordinator, row, calls, _ = activation
    add = Mock()
    async_discover_key_controls(hass, entry, add)
    client = await hass_ws_client(hass)
    device_id, url = await _select(client, entry)
    await hass.async_block_till_done()
    button, = (item for item in add.call_args.args[0] if item.translation_key == "key_verisure_activation")
    button.hass = hass
    notice = Mock()
    monkeypatch.setattr("custom_components.my_verisure.keyring.async_create", notice)
    button.async_set_context(Context(user_id=hass_read_only_user.id))
    with pytest.raises(HomeAssistantError):
        await button.async_press()
    button.async_set_context(Context(user_id=hass_owner_user.id))
    await button.async_press()
    assert notice.call_args.kwargs["title"] == "Activation in Verisure"
    assert f"key_device_id={device_id}" in notice.call_args.args[1] and "Invented" not in notice.call_args.args[1]
    other = await request(client, "activation", config_entry_id=entry.entry_id, device_id=device_id)
    assert other["result"]["reason"] == "key_activation_unavailable"
    http = await hass_client()
    form = await (await http.get(url)).json()
    assert form["step_id"] == "key_activation_disable"
    assert json.loads(form["description_placeholders"]["key_alias"]) == "Invented <key>"
    assert set(field["name"] for field in form["data_schema"]) == {"key_activation_confirm"}
    assert (await http.post(url, json={"key_activation_confirm": True, "desired_active": True})).status == 400
    rejected = await (await http.post(url, json={"key_activation_confirm": False})).json()
    assert rejected["errors"] == {"key_activation_confirm": "key_activation_confirm_required"}
    assert calls == ["xSKeys", "xSKeys"]
    phone = await (await http.post(url, json={"key_activation_confirm": True})).json()
    assert phone["step_id"] == "key_activation_phone"
    assert phone["data_schema"][0]["selector"]["select"]["options"] == [{"value": "0", "label": "••••18"}]
    assert (await http.post(url, json={"otp_code": "012345"})).status == 400
    verify = await (await http.post(url, json={"phone_id": "0"})).json()
    assert verify["step_id"] == "key_activation_verify"
    assert verify["data_schema"][0]["selector"]["text"]["type"] == "password"
    wrong_code = await (await http.post(url, json={"otp_code": "bad"})).json()
    assert wrong_code["errors"] == {"otp_code": "otp_invalid"}
    result = await (await http.post(url, json={"otp_code": "012345"})).json()
    assert result["reason"] == "key_activation_disabled" and row["activate"] is False
    assert calls == ["xSKeys", "xSKeys", "xSKeys", "xSUpdateKey", "xSSendOtp", "xSKeys", "xSUpdateKey", "xSKeys"]
    assert (await http.post(url, json={"otp_code": "012345"})).status == 404
    assert not button.available and coordinator.__dict__.get("_key_activation_scope") is None
    fresh = (await request(client, "read", config_entry_id=entry.entry_id))["result"]["items"][0]
    assert fresh["active"] is False and fresh["device_id"] == device_id and button.available


@pytest.mark.parametrize("outcome", ["enabled", "unconfirmed", "sms_unconfirmed"])
async def test_activation_outcomes_are_distinct(hass, hass_ws_client, hass_client, activation, outcome):
    entry, coordinator, row, calls, behavior = activation
    row["activate"] = False
    behavior.update(sms=outcome == "sms_unconfirmed", readback=outcome == "enabled", ack=False)
    client = await hass_ws_client(hass)
    _, url = await _select(client, entry)
    http = await hass_client()
    form = await (await http.get(url)).json()
    assert form["step_id"] == "key_activation_enable"
    result = await (await http.post(url, json={"key_activation_confirm": True})).json()
    if outcome == "sms_unconfirmed":
        result = await (await http.post(url, json={"phone_id": "0"})).json()
    assert result["reason"] == "key_activation_" + outcome
    assert calls.count("xSUpdateKey") == 1 and coordinator.__dict__.get("_key_activation_scope") is None


@pytest.mark.parametrize("outcome", ["enabled", "sms_declined", "rollout_revoked", "replaced"])
async def test_legacy_activation_followup_uses_its_own_form_and_keeps_partial_outcomes(
    hass, hass_ws_client, hass_client, activation, outcome,
):
    entry, coordinator, row, calls, behavior = activation
    coordinator.data["detailed_installation"]["installation"]["panel"] = "SDVFAST"
    coordinator._async_ensure_installation_context.return_value = ("SDVFAST", "permissions")
    row.update(activate=False, user=None)
    client, http = await hass_ws_client(hass), await hass_client()
    before = (await request(client, "read", config_entry_id=entry.entry_id))["result"]["items"][0]
    assert not before["can_change_activation"]
    behavior["rollout"] = True
    item = (await request(client, "read", config_entry_id=entry.entry_id))["result"]["items"][0]
    assert item["can_change_activation"] and not item["can_assign"] and item["device_id"] == before["device_id"]
    private_actions = management_catalog(hass, entry.entry_id)["selected"]["private_actions"]
    assert "key_activation" in private_actions and "key_assignment" not in private_actions
    response = await request(client, "activation", config_entry_id=entry.entry_id, device_id=item["device_id"])
    url = "/api/config/config_entries/flow/" + response["result"]["flow_id"]
    started = await (await http.get(url)).json()
    assert started["step_id"] == "key_activation_enable"
    form = await (await http.post(url, json={"key_activation_confirm": True})).json()
    assert form["step_id"] == "key_activation_phone"
    form = await (await http.post(url, json={"phone_id": "0"})).json()
    assert form["step_id"] == "key_activation_verify"
    form = await (await http.post(url, json={"otp_code": "012345"})).json()
    assert form["step_id"] == "key_activation_tracking_phone"
    assert form["data_schema"][0]["name"] == "phone_id"
    assert (await http.post(url, json={"otp_code": "012345"})).status == 400
    assert row["activate"] is True
    if outcome == "rollout_revoked":
        behavior["rollout"] = None
    behavior["ack"] = outcome != "sms_declined"
    form = await (await http.post(url, json={"phone_id": "0"})).json()
    if outcome in ("enabled", "replaced"):
        assert form["step_id"] == "key_activation_tracking_verify"
        assert form["data_schema"][0]["selector"]["text"]["type"] == "password"
        if outcome == "replaced":
            row["serialNumber"] = "replacement-key"
        form = await (await http.post(url, json={"otp_code": "654321"})).json()
    assert form["reason"] == ("key_activation_enabled" if outcome == "enabled" else "key_activation_tracking_unconfirmed")
    assert calls.count("xSUpdateKey") == 2
    assert calls.count("xSSendOtp") == (1 if outcome == "rollout_revoked" else 2)
    assert calls.count("xSUpdateKeyTrackingStatus") == (2 if outcome == "enabled" else 1)
    assert coordinator.__dict__.get("_key_activation_scope") is None


@pytest.mark.parametrize("loss", ["session", "removed", "grant", "dismiss"])
async def test_activation_review_releases_on_target_or_scope_loss(hass, hass_ws_client, hass_client, activation, loss):
    entry, coordinator, _, calls, _ = activation
    client = await hass_ws_client(hass)
    device_id, url = await _select(client, entry)
    http = await hass_client()
    if loss == "session":
        coordinator.get_session_hash.return_value = "another-session"
    elif loss == "removed":
        dr.async_get(hass).async_remove_device(device_id)
    elif loss == "grant":
        coordinator.data["detailed_installation"]["installation"]["services"] = []
    else:
        assert (await http.delete(url)).status == 200
    reply = await http.post(url, json={"key_activation_confirm": True})
    assert reply.status == 404 if loss == "dismiss" else (await reply.json())["reason"] == "key_activation_expired"
    assert calls == ["xSKeys", "xSKeys"] and coordinator.__dict__.get("_key_activation_scope") is None


async def test_activation_websocket_requires_eligible_current_admin_context(hass, hass_ws_client, hass_read_only_access_token, activation):
    entry, _, _, calls, _ = activation
    client = await hass_ws_client(hass)
    viewer = await hass_ws_client(hass, access_token=hass_read_only_access_token)
    inventory = (await request(client, "read", config_entry_id=entry.entry_id))["result"]["items"]
    refused = await request(viewer, "activation", config_entry_id=entry.entry_id, device_id=inventory[0]["device_id"])
    assert refused["error"]["code"] == "unauthorized"
    for device_id in (inventory[1]["device_id"], "f" * 32, {}):
        refused = await request(client, "activation", config_entry_id=entry.entry_id, device_id=device_id)
        assert refused["error"]["code"] == "keyring_unavailable"
    assert calls == ["xSKeys"]


async def test_disabled_native_child_is_not_given_an_activation_control(hass, hass_ws_client, activation):
    entry, _, _, calls, _ = activation
    client = await hass_ws_client(hass)
    first = (await request(client, "read", config_entry_id=entry.entry_id))["result"]["items"][0]
    dr.async_get(hass).async_update_child_device(first["device_id"], disabled_by=dr.DeviceEntryDisabler.USER)
    add = Mock()
    async_discover_key_controls(hass, entry, add)
    assignment_only, = add.call_args.args[0]
    assert assignment_only.translation_key == "key_verisure_assignment" and assignment_only._device_id != first["device_id"]
    assert calls == ["xSKeys"]


async def test_missing_review_and_defensive_step_checks_have_no_wire_effect(hass, activation):
    _, coordinator, _, calls, _ = activation
    flow = KeyActivationConfigFlow(coordinator, "f" * 32, Mock(), Mock(side_effect=lambda **result: result), Mock())
    assert (await flow.start())["reason"] == "key_activation_unavailable"
    assert (await flow.step("key_activation_phone", {"phone_id": "0"}))["reason"] == "key_activation_expired"
    assert not calls


@pytest.mark.parametrize("phase", ["review", "write"])
async def test_provider_pause_closes_the_review_without_repeating_packets(hass, hass_ws_client, hass_client, activation, phase):
    entry, _, _, calls, behavior = activation
    client = await hass_ws_client(hass)
    if phase == "review":
        inventory = (await request(client, "read", config_entry_id=entry.entry_id))["result"]["items"]
        behavior["blocked"] = "xSKeys"
        result = (await request(client, "activation", config_entry_id=entry.entry_id, device_id=inventory[0]["device_id"]))["result"]
        assert calls == ["xSKeys", "xSKeys"]
    else:
        _, url = await _select(client, entry)
        behavior["blocked"] = "xSUpdateKey"
        http = await hass_client()
        result = await (await http.post(url, json={"key_activation_confirm": True})).json()
        assert calls.count("xSUpdateKey") == 1
    assert result["reason"] == "key_activation_paused"


async def test_concurrent_confirmation_cannot_dispatch_again(hass, hass_ws_client, activation, monkeypatch):
    entry, coordinator, _, calls, behavior = activation
    behavior["sms"] = False
    client = await hass_ws_client(hass)
    _, url = await _select(client, entry)
    flow_id = url.rsplit("/", 1)[-1]
    flow = hass.config_entries.flow
    assert (await flow.async_configure(flow_id))["step_id"] == "key_activation_disable"
    entered, finish = asyncio.Event(), asyncio.Event()
    original = coordinator.async_key_activation_step

    async def stalled(*args):
        entered.set()
        await finish.wait()
        return await original(*args)

    monkeypatch.setattr(coordinator, "async_key_activation_step", stalled)
    first = asyncio.create_task(flow.async_configure(flow_id, {"key_activation_confirm": True}))
    try:
        await asyncio.wait_for(entered.wait(), 1)
        repeated = await flow.async_configure(flow_id, {"key_activation_confirm": True})
        assert repeated["errors"] == {"base": "key_activation_busy"}
    finally:
        finish.set()
        result = await first
    assert result["reason"] == "key_activation_disabled" and calls.count("xSUpdateKey") == 1


@pytest.mark.parametrize("failure", ["dismiss_during_challenge", "no_acknowledgement"])
async def test_late_challenge_or_absent_ack_cannot_open_a_password_field(hass, hass_ws_client, activation, failure, monkeypatch):
    entry, coordinator, _, _, _ = activation
    client = await hass_ws_client(hass)
    _, url = await _select(client, entry)
    flow_id = url.rsplit("/", 1)[-1]
    owner = hass.config_entries.flow._progress[flow_id]._key_activation_flow
    original = coordinator.async_key_activation_step

    async def change(*args):
        if args[1] == "send":
            return None
        try:
            return await original(*args)
        except KeyActivationVerificationRequired as required:
            if failure == "dismiss_during_challenge":
                owner.close()
            raise required

    monkeypatch.setattr(coordinator, "async_key_activation_step", change)
    result = await hass.config_entries.flow.async_configure(flow_id, {"key_activation_confirm": True})
    if failure == "no_acknowledgement":
        assert result["step_id"] == "key_activation_phone"
        result = await hass.config_entries.flow.async_configure(flow_id, {"phone_id": "0"})
    assert result["reason"] == ("key_activation_expired" if failure == "dismiss_during_challenge" else "key_activation_sms_unconfirmed")
    assert owner._proof is None
