"""Exercise the shared tracking form through HA device registry, WebSocket and REST."""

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
from custom_components.my_verisure.core.application import key_tracking as key_tracking_policy
from custom_components.my_verisure.core.application.exceptions import MyVerisureServiceBlockedError
from custom_components.my_verisure.core.application.key_tracking import KeyTrackingVerificationRequired
from custom_components.my_verisure.core.tests.unit.test_protected_key_activation import denial, hardware_key
from custom_components.my_verisure.key_tracking_config_flow import KeyTrackingConfigFlow
from custom_components.my_verisure.keyring import async_discover_key_controls
from custom_components.my_verisure.management_websocket import async_setup_management_catalog, management_catalog
from .test_keyring import request
from .test_management_services import installation  # noqa:F401


@pytest.fixture
async def tracking(hass, installation, enable_custom_integrations, monkeypatch):
    entry, _, coordinator, _ = installation
    stored = coordinator.data["detailed_installation"]["installation"]
    stored["panel"] = "SDVECU"
    stored["services"].append({"id_service": "40", "active": True, "visible": True})
    coordinator._async_ensure_installation_context.return_value = ("SDVECU", "permissions")
    client = ManagementClient(Mock(hash_token="session", get_current_session_data=Mock(return_value={"user": "fixture-owner"})))
    coordinator.composition_root.get.return_value = client
    row = hardware_key(activate=True, controlled=True, user={"idUser": "fixture-holder"}, alias="Invented <key>")
    calls = []
    behavior = {"rollout": None, "primary_sms": False, "followup_sms": False, "ack": True, "readback": True}
    original_rollout = key_tracking_policy.key_tracking_followup

    def rollout(context):
        if context.panel == "SDVFAST" and context.services.get("40") is not None:
            return behavior["rollout"]
        return original_rollout(context)

    def use_legacy(resolution):
        stored["panel"] = "SDVFAST"
        coordinator._async_ensure_installation_context.return_value = ("SDVFAST", "permissions")
        behavior["rollout"] = resolution

    async def execute(query, variables, headers):
        root = re.match(r"(?:query|mutation) (\w+)\(", query)[1]
        security = json.loads(headers["Security"]) if "Security" in headers else None
        calls.append((root, variables, security))
        assert headers["numinst"] == "test" and headers["panel"] == stored["panel"]
        if behavior.get("blocked") == root:
            raise MyVerisureServiceBlockedError("fixture paused")
        if root == "xSKeys":
            value = {"keysList": [row.copy(), hardware_key(lix="hidden-slot", lixCu="hidden-cu", serialNumber="hidden-serial", lostKey=True)]}
        elif root == "xSSendOtp":
            assert security is None
            value = {"res": "OK" if behavior["ack"] else "KO"}
        else:
            assert root in ("xSUpdateKey", "xSUpdateKeyTrackingStatus")
            phase = "primary" if root == "xSUpdateKey" else "followup"
            if behavior[phase + "_sms"] and security is None:
                challenge = denial(root)
                challenge["errors"][0]["data"]["auth-otp-hash"] = f"fixture-{phase}"
                return challenge
            if behavior[phase + "_sms"]:
                assert security["otpHash"] == f"fixture-{phase}"
            patch = variables["input"]
            if phase == "primary":
                assert patch["activate"] == 0 and patch["oldUserId"] == patch["newUserId"] == "fixture-holder"
            if behavior["readback"] and (phase == "followup" or behavior["rollout"] is not True):
                if patch["controlled"]:
                    row["controlled"] = patch["controlled"] == 1
                row.update(sendEmail=patch["sendEmail"], sendPush=patch["sendPush"])
            value = {"res": "OK"}
        return {"data": {root: value}}

    monkeypatch.setattr(key_tracking_policy, "key_tracking_followup", rollout)
    monkeypatch.setattr(management_client, "_POLL_SECONDS", 0)
    monkeypatch.setattr(client, "_execute_query_direct", execute)
    assert await async_setup_component(hass, "config", {})
    config_entry_api.async_setup(hass)
    async_setup_management_catalog(hass)
    return entry, coordinator, row, calls, behavior, use_legacy


async def inventory(client, entry):
    result = (await request(client, "read", config_entry_id=entry.entry_id))["result"]
    first, other = result["items"]
    assert not other["can_change_tracking"]
    return first, other


async def open_tracking(client, entry, device_id):
    return await request(client, "tracking", config_entry_id=entry.entry_id, device_id=device_id)


async def review(client, http, entry, device_id):
    reply = (await open_tracking(client, entry, device_id))["result"]
    assert reply["type"] == "form"
    url = "/api/config/config_entries/flow/" + reply["flow_id"]
    form = await (await http.get(url)).json()
    assert form["step_id"] == "key_tracking_review"
    return url, form


async def submit(http, url, values):
    return await (await http.post(url, json=values)).json()


@pytest.mark.parametrize("real_change", [True, False])
async def test_partitioned_native_and_panel_review_changes_only_channels(hass, hass_ws_client, hass_client, hass_owner_user, hass_read_only_user, tracking, monkeypatch, real_change):
    entry, coordinator, row, calls, behavior, _ = tracking
    behavior["readback"] = real_change
    client, http = await hass_ws_client(hass), await hass_client()
    add = Mock()
    async_discover_key_controls(hass, entry, add)
    first, _ = await inventory(client, entry)
    assert first["tracking"] == {"controlled": True, "email": False, "push": True}
    assert first["can_change_tracking"]
    await hass.async_block_till_done()
    button, = (item for item in add.call_args.args[0] if item.translation_key == "key_verisure_tracking")
    button.hass = hass
    notice = Mock()
    monkeypatch.setattr("custom_components.my_verisure.keyring.async_create", notice)
    button.async_set_context(Context(user_id=hass_read_only_user.id))
    with pytest.raises(HomeAssistantError):
        await button.async_press()
    button.async_set_context(Context(user_id=hass_owner_user.id))
    await button.async_press()
    assert notice.call_args.kwargs["title"] == "Key tracking and alerts"
    assert f"key_device_id={first['device_id']}" in notice.call_args.args[1] and "Invented" not in notice.call_args.args[1]
    assert len(calls) == 1
    assert "key_tracking" in management_catalog(hass, entry.entry_id)["selected"]["private_actions"]
    url, form = await review(client, http, entry, first["device_id"])
    assert set(field["name"] for field in form["data_schema"]) == {"email", "push", "tracking_confirm"}
    assert json.loads(form["description_placeholders"]["snapshot"]) == ["Invented <key>", True, False, True]
    assert "fixture-holder" not in json.dumps(form)
    rejected = await request(client, "activation", config_entry_id=entry.entry_id, device_id=first["device_id"])
    assert rejected["result"]["reason"] == "key_activation_unavailable"
    concurrent = await open_tracking(client, entry, first["device_id"])
    assert concurrent["result"]["reason"] == "key_tracking_unavailable"
    assert (await submit(http, url, {"email": True, "push": True, "tracking_confirm": False}))["errors"]
    assert (await submit(http, url, {"email": False, "push": True, "tracking_confirm": True}))["errors"]
    assert (await http.post(url, json={"email": True, "push": False, "controlled": False, "tracking_confirm": True})).status == 400
    result = await submit(http, url, {"email": True, "push": False, "tracking_confirm": True})
    assert result["reason"] == ("key_tracking_saved" if real_change else "key_tracking_partial")
    assert row["controlled"] is True and row["sendEmail"] is real_change and row["sendPush"] is not real_change
    assert [root for root, _, _ in calls] == ["xSKeys", "xSKeys", "xSKeys", "xSUpdateKey", "xSKeys"]
    assert not button.available and coordinator.__dict__.get("_key_activation_scope") is None
    assert (await inventory(client, entry))[0]["device_id"] == first["device_id"] and button.available


async def test_legacy_tracking_requires_an_observed_rollout_and_can_expose_read_only_flags(hass, hass_ws_client, tracking):
    entry, _, row, calls, _, use_legacy = tracking
    use_legacy(None)
    row["sendEmail"] = None
    client = await hass_ws_client(hass)
    item, _ = await inventory(client, entry)
    assert item["tracking"] == {"controlled": True, "email": None, "push": True}
    assert not item["can_change_tracking"] and "key_tracking" not in management_catalog(hass, entry.entry_id)["selected"]["private_actions"]
    assert (await open_tracking(client, entry, item["device_id"]))["error"]["code"] == "keyring_unavailable"
    assert len(calls) == 1


@pytest.mark.parametrize("primary_sms", [True, False])
async def test_verified_legacy_followup_has_its_own_phone_and_private_code(hass, hass_ws_client, hass_client, tracking, primary_sms):
    entry, _, row, calls, behavior, use_legacy = tracking
    use_legacy(True)
    behavior.update(primary_sms=primary_sms, followup_sms=True)
    client, http = await hass_ws_client(hass), await hass_client()
    first, _ = await inventory(client, entry)
    url, form = await review(client, http, entry, first["device_id"])
    assert set(field["name"] for field in form["data_schema"]) == {"controlled", "email", "push", "tracking_confirm"}
    form = await submit(http, url, {"controlled": False, "email": False, "push": True, "tracking_confirm": True})
    if primary_sms:
        assert form["step_id"] == "key_tracking_phone"
        assert (await http.post(url, json={"otp_code": "012345"})).status == 400
        form = await submit(http, url, {"phone_id": "0"})
        assert form["step_id"] == "key_tracking_verify" and form["data_schema"][0]["selector"]["text"]["type"] == "password"
        assert (await submit(http, url, {"otp_code": "short"}))["errors"]
        form = await submit(http, url, {"otp_code": "012345"})
    assert form["step_id"] == "key_tracking_followup_phone"
    assert form["data_schema"][0]["selector"]["select"]["options"] == [{"value": "0", "label": "••••18"}]
    assert (await http.post(url, json={"otp_code": "012345"})).status == 400
    form = await submit(http, url, {"phone_id": "0"})
    assert form["step_id"] == "key_tracking_followup_verify" and form["data_schema"][0]["selector"]["text"]["type"] == "password"
    result = await submit(http, url, {"otp_code": "098765"})
    assert result["reason"] == "key_tracking_saved" and row["controlled"] is False
    secured = [(root, proof["token"]) for root, _, proof in calls if proof]
    assert secured == ([('xSUpdateKey', '012345')] if primary_sms else []) + [('xSUpdateKeyTrackingStatus', '098765')]
    assert all(proof is None for root, _, proof in calls if root == "xSKeys")
    assert (await http.post(url, json={"otp_code": "098765"})).status == 404


@pytest.mark.parametrize("loss", ["session", "removed", "rollout", "dismiss"])
async def test_tracking_cancels_when_scope_or_device_changes(hass, hass_ws_client, hass_client, tracking, loss):
    entry, coordinator, _, calls, behavior, use_legacy = tracking
    use_legacy(False)
    client, http = await hass_ws_client(hass), await hass_client()
    first, _ = await inventory(client, entry)
    url, _ = await review(client, http, entry, first["device_id"])
    if loss == "session":
        coordinator.get_session_hash.return_value = "another-session"
    elif loss == "removed":
        dr.async_get(hass).async_remove_device(first["device_id"])
    elif loss == "rollout":
        behavior["rollout"] = True
    else:
        assert (await http.delete(url)).status == 200
    reply = await http.post(url, json={"controlled": False, "email": False, "push": True, "tracking_confirm": True})
    assert reply.status == 404 if loss == "dismiss" else (await reply.json())["reason"] == "key_tracking_expired"
    assert len(calls) == 2 and coordinator.__dict__.get("_key_activation_scope") is None


@pytest.mark.parametrize("failure", ["primary_ack", "followup_ack", "already_paused", "late_challenge", "no_acknowledgement"])
async def test_tracking_reports_unverified_stages_without_repeating_packets(hass, hass_ws_client, hass_client, tracking, failure, monkeypatch):
    entry, coordinator, _, calls, behavior, use_legacy = tracking
    if failure == "followup_ack":
        use_legacy(True)
        behavior.update(followup_sms=True, ack=False)
    else:
        behavior.update(primary_sms=True, ack=False)
    client, http = await hass_ws_client(hass), await hass_client()
    first, _ = await inventory(client, entry)
    url, _ = await review(client, http, entry, first["device_id"])
    if failure == "already_paused":
        behavior["blocked"] = "xSUpdateKey"
    if failure in ("late_challenge", "no_acknowledgement"):
        original = coordinator.async_key_tracking_step
        flow = hass.config_entries.flow._progress[url.rsplit("/", 1)[-1]]._key_tracking_flow

        async def change(*args):
            if args[1] == "send":
                return None
            try:
                return await original(*args)
            except KeyTrackingVerificationRequired:
                if failure == "late_challenge":
                    flow.close()
                raise

        monkeypatch.setattr(coordinator, "async_key_tracking_step", change)
    payload = {"email": True, "push": True, "tracking_confirm": True}
    if failure == "followup_ack":
        payload.update(controlled=True)
    result = await submit(http, url, payload)
    if result["type"] == "form":
        result = await submit(http, url, {"phone_id": "0"})
    assert result["reason"] == {"primary_ack": "key_tracking_sms_unconfirmed", "followup_ack": "key_tracking_partial",
                                "already_paused": "key_tracking_paused", "late_challenge": "key_tracking_expired",
                                "no_acknowledgement": "key_tracking_sms_unconfirmed"}[failure]
    assert [root for root, _, _ in calls].count("xSUpdateKey") == 1


async def test_tracking_requires_admin_and_current_key_identity(hass, hass_ws_client, hass_read_only_access_token, tracking):
    entry, coordinator, _, calls, _, _ = tracking
    client = await hass_ws_client(hass)
    viewer = await hass_ws_client(hass, access_token=hass_read_only_access_token)
    item, unsupported = await inventory(client, entry)
    assert (await open_tracking(viewer, entry, item["device_id"]))["error"]["code"] == "unauthorized"
    for invalid in (unsupported["device_id"], "f" * 32, {}):
        assert (await open_tracking(client, entry, invalid))["error"]["code"] == "keyring_unavailable"
    flow = KeyTrackingConfigFlow(coordinator, unsupported["device_id"], Mock(), Mock(side_effect=lambda **result: result), Mock())
    assert (await flow.start())["reason"] == "key_tracking_unavailable"
    assert (await flow.step("key_tracking_review", {}))["reason"] == "key_tracking_expired"
    assert len(calls) == 1


async def test_tracking_review_rechecks_reported_tracking_flags_and_provider_pause(hass, hass_ws_client, tracking):
    entry, _, row, calls, behavior, _ = tracking
    client = await hass_ws_client(hass)
    item, _ = await inventory(client, entry)
    row["controlled"] = False
    assert (await open_tracking(client, entry, item["device_id"]))["result"]["reason"] == "key_tracking_unavailable"
    row["controlled"] = True
    behavior["blocked"] = "xSKeys"
    assert (await open_tracking(client, entry, item["device_id"]))["result"]["reason"] == "key_tracking_paused"
    assert [root for root, _, _ in calls] == ["xSKeys", "xSKeys", "xSKeys"]


async def test_tracking_concurrent_confirmation_cannot_dispatch_twice(hass, hass_ws_client, hass_client, tracking, monkeypatch):
    entry, coordinator, _, calls, _, _ = tracking
    client, http = await hass_ws_client(hass), await hass_client()
    first, _ = await inventory(client, entry)
    url, _ = await review(client, http, entry, first["device_id"])
    flow = hass.config_entries.flow
    flow_id = url.rsplit("/", 1)[-1]
    entered, finish = asyncio.Event(), asyncio.Event()
    original = coordinator.async_key_tracking_step

    async def stalled(*args):
        entered.set()
        await finish.wait()
        return await original(*args)

    monkeypatch.setattr(coordinator, "async_key_tracking_step", stalled)
    values = {"email": True, "push": False, "tracking_confirm": True}
    first_dispatch = asyncio.create_task(flow.async_configure(flow_id, values))
    try:
        await asyncio.wait_for(entered.wait(), 1)
        assert (await flow.async_configure(flow_id, values))["errors"] == {"base": "key_tracking_busy"}
    finally:
        finish.set()
        result = await first_dispatch
    assert result["reason"] == "key_tracking_saved" and [root for root, _, _ in calls].count("xSUpdateKey") == 1
