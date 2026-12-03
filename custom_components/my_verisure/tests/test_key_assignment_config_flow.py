"""Exercise one targeted key assignment through native HA and private REST."""

# flake8: noqa: F811
import asyncio
from copy import deepcopy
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
from custom_components.my_verisure.core.application.key_assignment import KeyAssignmentVerificationRequired
from custom_components.my_verisure.core.tests.unit.test_key_assignment import user
from custom_components.my_verisure.core.tests.unit.test_protected_key_activation import denial, hardware_key
from custom_components.my_verisure.key_assignment_config_flow import KeyAssignmentConfigFlow
from custom_components.my_verisure.keyring import async_discover_key_controls
from custom_components.my_verisure.management_websocket import async_setup_management_catalog
from .test_keyring import request
from .test_management_services import installation  # noqa:F401


@pytest.fixture
async def assignment(hass, installation, enable_custom_integrations, monkeypatch):
    entry, _, coordinator, _ = installation
    stored = coordinator.data["detailed_installation"]["installation"]
    stored["panel"] = "SDVECU"
    stored["services"].append({"id_service": "40", "active": True, "visible": True})
    coordinator._async_ensure_installation_context.return_value = ("SDVECU", "permissions")
    client = ManagementClient(Mock(hash_token="session", get_current_session_data=Mock(return_value={"user": "fixture-owner"})))
    coordinator.composition_root.get.return_value = client
    row = hardware_key(activate=True, user={"idUser": "fixture-source"}, alias="Invented <key>")
    users = [user("fixture-source", alias="Invented <holder>", role="OWNER", tag={"lixCu": row["lixCu"]}),
             user("fixture-destination", alias="Invented recipient"), user("fixture-spare", alias="Invented spare", role="RESTRICTED")]
    calls = []
    behavior = {"sms": True, "ack": True, "readback": True}

    async def execute(query, variables, headers):
        root = re.match(r"(?:query|mutation) (\w+)\(", query)[1]
        calls.append(root)
        assert headers["numinst"] == "test" and headers["panel"] == "SDVECU"
        if behavior.get("blocked") == root:
            raise MyVerisureServiceBlockedError("fixture paused")
        if root == "xSKeys":
            data = {"keysList": [row.copy(), hardware_key(lix="hidden-slot", lixCu="hidden-cu", serialNumber="hidden-serial", lostKey=True)]}
        elif root == "xSUsers":
            assert all(field not in query for field in ("email", "login", "phone", "serialNumber"))
            data = deepcopy(users)
        elif root == "xSSendOtp":
            assert "Security" not in headers
            data = {"res": "OK" if behavior["ack"] else "KO"}
        else:
            assert root == "xSUpdateKey"
            if behavior["sms"] and "Security" not in headers:
                return denial()
            if behavior["sms"]:
                assert json.loads(headers["Security"])["token"] == "012345"
            patch = variables["input"]
            assert patch["activate"] == patch["controlled"] == 0
            assert patch["oldUserId"] == (row["user"]["idUser"] if row["user"] else None)
            if behavior["readback"]:
                for item in users:
                    if item["idUser"] == patch["newUserId"]:
                        item["tag"] = {"lixCu": row["lixCu"]}
                    elif item["idUser"] == patch["oldUserId"]:
                        item["tag"] = None
                row["user"] = {"idUser": patch["newUserId"]}
            data = {"res": "OK"}
        return {"data": {root: data}}

    monkeypatch.setattr(management_client, "_POLL_SECONDS", 0)
    monkeypatch.setattr(client, "_execute_query_direct", execute)
    assert await async_setup_component(hass, "config", {})
    config_entry_api.async_setup(hass)
    async_setup_management_catalog(hass)
    return entry, coordinator, row, users, calls, behavior


async def inventory(client, entry):
    result = (await request(client, "read", config_entry_id=entry.entry_id))["result"]
    first, other = result["items"]
    assert first["can_assign"] and not other["can_assign"]
    assert all("fixture-" not in json.dumps(row) for row in result["items"])
    return first["device_id"], other["device_id"]


async def open_assignment(client, entry, device_id):
    return await request(client, "assignment", config_entry_id=entry.entry_id, device_id=device_id)


async def selection(client, http, entry, device_id):
    reply = await open_assignment(client, entry, device_id)
    assert set(reply["result"]) == {"type", "handler", "flow_id"}
    url = "/api/config/config_entries/flow/" + reply["result"]["flow_id"]
    form = await (await http.get(url)).json()
    choices = form["data_schema"][0]["selector"]["select"]["options"]
    assert form["step_id"] == "key_assignment_user"
    return url, form, choices


async def review(http, url, choices):
    form = await (await http.post(url, json={"assignment_user": choices[0]["value"]})).json()
    assert form["step_id"] == "key_assignment_review"
    return form


async def confirm(http, url, value=True):
    return await (await http.post(url, json={"assignment_confirm": value})).json()


async def test_assignment_from_native_child_and_panel_confirms_only_after_sms_and_fresh_reads(hass, hass_ws_client, hass_client, hass_owner_user, hass_read_only_user, assignment, monkeypatch):
    entry, coordinator, row, users, calls, _ = assignment
    client, http = await hass_ws_client(hass), await hass_client()
    add = Mock()
    async_discover_key_controls(hass, entry, add)
    device_id, _ = await inventory(client, entry)
    await hass.async_block_till_done()
    button, = (item for item in add.call_args.args[0] if item.translation_key == "key_verisure_assignment")
    button.hass = hass
    notice = Mock()
    monkeypatch.setattr("custom_components.my_verisure.keyring.async_create", notice)
    button.async_set_context(Context(user_id=hass_read_only_user.id))
    with pytest.raises(HomeAssistantError):
        await button.async_press()
    button.async_set_context(Context(user_id=hass_owner_user.id))
    await button.async_press()
    assert notice.call_args.kwargs["title"] == "Assign key in Verisure"
    assert f"key_device_id={device_id}" in notice.call_args.args[1] and "Invented" not in notice.call_args.args[1]
    url, form, choices = await selection(client, http, entry, device_id)
    assert [option["label"] for option in choices] == ["Invented recipient · Administrator", "Invented spare · Restricted"]
    assert len(choices[0]["value"]) == 64 and "fixture-" not in json.dumps(form)
    competing = await request(client, "activation", config_entry_id=entry.entry_id, device_id=device_id)
    assert competing["result"]["reason"] == "key_activation_unavailable"
    form = await review(http, url, choices)
    assert json.loads(form["description_placeholders"]["assignment"]) == [
        "Invented <key>", "Invented <holder> · Owner", "Invented recipient · Administrator"]
    assert r"\<holder\>" in form["description_placeholders"]["current_user"]
    assert (await confirm(http, url, False))["errors"] == {"assignment_confirm": "key_assignment_confirm_required"}
    assert calls == ["xSKeys", "xSKeys", "xSUsers"]
    form = await confirm(http, url)
    assert form["step_id"] == "key_assignment_phone"
    assert form["data_schema"][0]["selector"]["select"]["options"] == [{"value": "0", "label": "••••18"}]
    assert (await http.post(url, json={"otp_code": "012345"})).status == 400
    form = await (await http.post(url, json={"phone_id": "0"})).json()
    assert form["step_id"] == "key_assignment_verify" and form["data_schema"][0]["selector"]["text"]["type"] == "password"
    assert (await (await http.post(url, json={"otp_code": "short"})).json())["errors"] == {"otp_code": "otp_invalid"}
    saved = await (await http.post(url, json={"otp_code": "012345"})).json()
    assert saved["reason"] == "key_assignment_saved"
    assert row["activate"] is True and users[0]["tag"] is None and users[1]["tag"] == {"lixCu": row["lixCu"]}
    assert calls == ["xSKeys", "xSKeys", "xSUsers", "xSKeys", "xSUsers", "xSUpdateKey", "xSSendOtp", "xSKeys", "xSUsers", "xSUpdateKey", "xSKeys", "xSUsers"]
    assert (await http.post(url, json={"otp_code": "012345"})).status == 404
    assert not button.available and coordinator.__dict__.get("_key_activation_scope") is None
    assert (await inventory(client, entry))[0] == device_id and button.available


@pytest.mark.parametrize("outcome", ["saved", "unconfirmed", "sms_unconfirmed", "paused"])
async def test_plain_assignment_and_reconciliation_outcomes(hass, hass_ws_client, hass_client, assignment, outcome):
    entry, coordinator, row, users, calls, behavior = assignment
    behavior.update(sms=outcome == "sms_unconfirmed", readback=outcome == "saved", ack=False)
    row.update(user=None, activate=False)
    users[0].update(tag=None, alias=None)
    client, http = await hass_ws_client(hass), await hass_client()
    device_id, _ = await inventory(client, entry)
    url, form, choices = await selection(client, http, entry, device_id)
    assert json.loads(form["description_placeholders"]["assignment"])[1] is None
    assert [choice["label"] for choice in choices] == ["Invented recipient · Administrator", "Invented spare · Restricted"]
    await review(http, url, choices)
    if outcome == "paused":
        behavior["blocked"] = "xSUpdateKey"
    result = await confirm(http, url)
    if outcome == "sms_unconfirmed":
        result = await (await http.post(url, json={"phone_id": "0"})).json()
    assert result["reason"] == "key_assignment_" + outcome
    assert calls.count("xSUpdateKey") == 1 and coordinator.__dict__.get("_key_activation_scope") is None


@pytest.mark.parametrize("case", ["duplicate-holder", "duplicate-destination", "occupied", "paused"])
async def test_assignment_rejects_unidentifiable_users_and_blocked_review(hass, hass_ws_client, hass_client, assignment, case):
    entry, _, row, users, calls, behavior = assignment
    client, http = await hass_ws_client(hass), await hass_client()
    device_id, _ = await inventory(client, entry)
    if case == "duplicate-holder":
        users[2].update(alias=users[0]["alias"].upper(), role="OWNER")
    elif case == "duplicate-destination":
        users[2].update(alias=users[1]["alias"].upper(), role="ADMIN")
    elif case == "occupied":
        users[1]["tag"], users[2]["ngsTag"] = {"lixCu": "unrelated"}, {"lixCu": "another"}
    else:
        behavior["blocked"] = "xSUsers"
    result = (await open_assignment(client, entry, device_id))["result"]
    expected = {"duplicate-holder": "unavailable", "duplicate-destination": "no_users", "occupied": "no_users", "paused": "paused"}[case]
    assert result["reason"] == "key_assignment_" + expected
    assert calls == ["xSKeys", "xSKeys", "xSUsers"] and row["activate"] is True


@pytest.mark.parametrize("loss", ["session", "removed", "grant", "dismiss"])
async def test_assignment_releases_when_scope_or_target_is_lost(hass, hass_ws_client, hass_client, assignment, loss):
    entry, coordinator, _, _, calls, _ = assignment
    client, http = await hass_ws_client(hass), await hass_client()
    device_id, _ = await inventory(client, entry)
    url, _, choices = await selection(client, http, entry, device_id)
    await review(http, url, choices)
    if loss == "session":
        coordinator.get_session_hash.return_value = "another-session"
    elif loss == "removed":
        dr.async_get(hass).async_remove_device(device_id)
    elif loss == "grant":
        coordinator.data["detailed_installation"]["installation"]["services"] = []
    else:
        assert (await http.delete(url)).status == 200
    reply = await http.post(url, json={"assignment_confirm": True})
    assert reply.status == 404 if loss == "dismiss" else (await reply.json())["reason"] == "key_assignment_expired"
    assert calls == ["xSKeys", "xSKeys", "xSUsers"] and coordinator.__dict__.get("_key_activation_scope") is None


async def test_assignment_admission_validates_admin_and_current_hardware(hass, hass_ws_client, hass_read_only_access_token, assignment):
    entry, coordinator, _, _, calls, _ = assignment
    client = await hass_ws_client(hass)
    viewer = await hass_ws_client(hass, access_token=hass_read_only_access_token)
    device_id, unavailable = await inventory(client, entry)
    assert (await open_assignment(viewer, entry, device_id))["error"]["code"] == "unauthorized"
    for invalid in (unavailable, "f" * 32, {}):
        assert (await open_assignment(client, entry, invalid))["error"]["code"] == "keyring_unavailable"
    flow = KeyAssignmentConfigFlow(coordinator, unavailable, Mock(), Mock(side_effect=lambda **result: result), Mock())
    assert (await flow.start())["reason"] == "key_assignment_unavailable"
    assert (await flow.step("key_assignment_user", {}))["reason"] == "key_assignment_expired"
    assert calls == ["xSKeys"]


async def test_assignment_cannot_confirm_twice_with_concurrent_submission(hass, hass_ws_client, hass_client, assignment, monkeypatch):
    entry, coordinator, _, _, calls, behavior = assignment
    behavior["sms"] = False
    client, http = await hass_ws_client(hass), await hass_client()
    device_id, _ = await inventory(client, entry)
    url, _, choices = await selection(client, http, entry, device_id)
    management = hass.config_entries.flow
    flow_id = url.rsplit("/", 1)[-1]
    # The internal flow still fails closed if validation is bypassed.
    flow = management._progress[flow_id]._key_assignment_flow
    assert (await flow.step("key_assignment_user", {"assignment_user": []}))["errors"]
    assert (await flow.step("key_assignment_user", {"assignment_user": "f" * 64}))["errors"]
    await review(http, url, choices)
    entered, finish = asyncio.Event(), asyncio.Event()
    original = coordinator.async_key_assignment_step

    async def stalled(*args):
        entered.set()
        await finish.wait()
        return await original(*args)

    monkeypatch.setattr(coordinator, "async_key_assignment_step", stalled)
    first = asyncio.create_task(management.async_configure(flow_id, {"assignment_confirm": True}))
    try:
        await asyncio.wait_for(entered.wait(), 1)
        assert (await management.async_configure(flow_id, {"assignment_confirm": True}))["errors"] == {"base": "key_assignment_busy"}
    finally:
        finish.set()
        saved = await first
    assert saved["reason"] == "key_assignment_saved" and calls.count("xSUpdateKey") == 1


@pytest.mark.parametrize("phase", ["dismiss_during_challenge", "no_acknowledgement"])
async def test_assignment_discards_late_challenges_and_requires_acknowledgement(hass, hass_ws_client, hass_client, assignment, phase, monkeypatch):
    entry, coordinator, _, _, calls, _ = assignment
    client, http = await hass_ws_client(hass), await hass_client()
    device_id, _ = await inventory(client, entry)
    url, _, choices = await selection(client, http, entry, device_id)
    await review(http, url, choices)
    owner = hass.config_entries.flow._progress[url.rsplit("/", 1)[-1]]._key_assignment_flow
    original = coordinator.async_key_assignment_step

    async def dispatch(*args):
        if args[1] == "send":
            return None
        try:
            return await original(*args)
        except KeyAssignmentVerificationRequired:
            if phase == "dismiss_during_challenge":
                owner.close()
            raise

    monkeypatch.setattr(coordinator, "async_key_assignment_step", dispatch)
    result = await confirm(http, url)
    if phase == "no_acknowledgement":
        assert result["step_id"] == "key_assignment_phone"
        result = await (await http.post(url, json={"phone_id": "0"})).json()
    expected = "expired" if phase == "dismiss_during_challenge" else "sms_unconfirmed"
    assert result["reason"] == "key_assignment_" + expected
    assert owner._proof is None and calls.count("xSUpdateKey") == 1 and "xSSendOtp" not in calls
