"""Private native PIN forms do not expose writes before the owner decision."""

# flake8: noqa: F811

import asyncio
from copy import deepcopy
import logging
import re
from unittest.mock import AsyncMock, Mock

from homeassistant.components.config import config_entries as config_entry_api
from homeassistant.config_entries import ConfigEntryState
from homeassistant.setup import async_setup_component
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
from pytest_homeassistant.common import MockConfigEntry
import pytest

from custom_components.my_verisure import user_pin_config_flow as pin_forms
from custom_components.my_verisure.coordinator import MyVerisureDataUpdateCoordinator
from custom_components.my_verisure.core.api.management_client import ManagementClient
from custom_components.my_verisure.core.application.management import ManagementError
from custom_components.my_verisure.core.application.legacy_user_pin import LegacyUserPinSnapshot
from custom_components.my_verisure.core.application.exceptions import MyVerisureServiceBlockedError
from custom_components.my_verisure.core.application.protected_user_pin import (
    PinProtocol, PinUserCollection, UserPinVerification, UserPinVerificationRequired,
)
from custom_components.my_verisure.core.application.user_pin import UserPinDispatch, PinStatus
from custom_components.my_verisure.core.const import DOMAIN
from custom_components.my_verisure.management_websocket import management_catalog
from custom_components.my_verisure.tests.test_user_pin_admission import grant, roster
from custom_components.my_verisure.tests.test_management_services import installation, admin  # noqa: F401
from custom_components.my_verisure.core.tests.unit.test_protected_user_pin import original

_PIN_TOKEN = re.compile(r"(?<![\w.-])(?:0427|0429)(?![\w.-])")


def test_privacy_detector_matches_credential_values_without_matching_identifier_fragments():
    for text in ['{"pin":"0427"}', "{'codeDuress': '0429'}", "PIN:0427", "0429"]:
        assert _PIN_TOKEN.search(text)
    for text in ["sequence-0427-example", "a0429b", "0.04270009", "uuid-0427-aaaa"]:
        assert _PIN_TOKEN.search(text) is None


def required(packet, now):
    return UserPinVerificationRequired(UserPinVerification.open(packet, {
        "auth-type": "otp", "auth-code": "10001", "auth-otp-hash": "synthetic-hash",
        "auth-phones": [{"id": 7, "phone": "******01"}]}, now=now))


@pytest.fixture
def private_pins(hass, installation):
    _, _, coordinator, client = installation; grant(coordinator)
    client.user_pin_request.return_value = roster()
    helpers, enabled = [], [True]
    def create():
        helper = pin_forms.UserPinConfigFlow(hass, coordinator,
            lambda **kwargs: {"type": "form", **kwargs}, lambda **kwargs: {"type": "abort", **kwargs},
            Mock(), lambda: enabled[0])
        helpers.append(helper); return helper
    yield create, coordinator, client, enabled
    for helper in helpers: helper.close()


async def prepare_change(helper, coordinator):
    await helper.async_step(coordinator, "read", None, mode="change")
    await helper.async_step(coordinator, "select", {"user_ref": "0"})
    return await helper.async_step(coordinator, "edit", {"pin_value": "0427", "pin_repeat": "0427"})


async def open_mode(hass, installation, mode="read", prepare=None):
    entry, _, coordinator, client = installation
    grant(coordinator)
    client.user_pin_request.return_value = roster()
    if prepare is not None: prepare(client)
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "reconfigure", "entry_id": entry.entry_id})
    assert result["type"] == "menu" and "user_pin" in result["menu_options"]
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"next_step_id": "user_pin"})
    assert result["type"] == "menu" and "user_pin_read" in result["menu_options"]
    assert ("user_pin_change" in result["menu_options"]) is pin_forms.PIN_CHANGE_CONFIRMATION_APPROVED
    client.user_pin_request.assert_not_awaited()
    return await hass.config_entries.flow.async_configure(result["flow_id"], {"next_step_id": "user_pin_" + mode})


async def test_production_menu_only_reads_and_uses_opaque_local_selection(hass, installation, enable_custom_integrations):
    entry, _, coordinator, client = installation
    before = deepcopy(dict(entry.data)), deepcopy(dict(entry.options)), deepcopy(coordinator.data)
    form = await open_mode(hass, installation)
    assert form["step_id"] == "user_pin_select"
    selector = next(iter(form["data_schema"].schema.values()))
    assert selector.config["options"][0]["value"] == "0"
    assert form["data_schema"]({"user_ref": "0"}) == {"user_ref": "0"}
    handler = hass.config_entries.flow._progress[form["flow_id"]]
    scope = handler._user_pin_flow._dialogue.scope
    form = await hass.config_entries.flow.async_configure(form["flow_id"], {"user_ref": "0"})
    assert form["step_id"] == "user_pin_view" and "has_pin" in form["description_placeholders"]
    assert "synthetic-login" not in repr(form) and "example.invalid" not in repr(form)
    assert "synthetic-login" not in repr(management_catalog(hass, entry.entry_id))
    assert client.user_pin_request.await_count == 1
    assert (entry.data, entry.options) == before[:2]
    result = await hass.config_entries.flow.async_configure(form["flow_id"], {})
    assert result["reason"] == "user_pin_closed"
    with pytest.raises(ManagementError): coordinator.require_user_pin_scope(scope)


async def test_prepared_change_has_password_fields_explicit_duress_review_and_operation_result(hass, installation, enable_custom_integrations, monkeypatch):
    monkeypatch.setattr(pin_forms, "PIN_CHANGE_CONFIRMATION_APPROVED", True)
    _, _, _, client = installation
    form = await open_mode(hass, installation, "change")
    form = await hass.config_entries.flow.async_configure(form["flow_id"], {"user_ref": "0"})
    assert form["step_id"] == "user_pin_edit"
    assert all(value.config["type"] == "password" for value in form["data_schema"].schema.values())
    form = await hass.config_entries.flow.async_configure(form["flow_id"], {"pin_value": "0427", "pin_repeat": "0427"})
    assert form["step_id"] == "user_pin_review" and form["description_placeholders"]["duress"] == '"0429"'
    assert "0427" not in repr(form)
    client.user_pin_request.side_effect = [roster(), UserPinDispatch(None, True), roster()]
    form = await hass.config_entries.flow.async_configure(form["flow_id"], {"pin_confirm": True})
    assert form["reason"] == "user_pin_operation_confirmed"
    assert client.user_pin_request.await_count == 4


@pytest.mark.parametrize("event", ["expiry", "unload", "cancel_before_unload"])
async def test_native_lifetime_discards_roster_selection_and_registered_scope(hass, installation, enable_custom_integrations, event):
    entry, _, coordinator, _ = installation
    form = await open_mode(hass, installation)
    native = hass.config_entries.flow._progress[form["flow_id"]];helper = native._user_pin_flow
    dialogue, timer = helper._dialogue, helper._timer
    other = Mock();unsubscribe = entry.async_on_state_change(other)
    if event == "expiry": helper._expire()
    else:
        entry._async_set_state(hass, ConfigEntryState.UNLOAD_IN_PROGRESS, None)
        if event == "cancel_before_unload": hass.config_entries.flow.async_abort(form["flow_id"])
        await hass.async_block_till_done();other.assert_called_once()
    assert dialogue.collection is None and helper._dialogue is helper._selected is helper._review is None
    assert timer.cancelled() and helper._unsubscribe is helper._close_handle is None
    with pytest.raises(ManagementError): coordinator.require_user_pin_scope(dialogue.scope)
    native._expire_user_pin_flow();unsubscribe()


@pytest.mark.parametrize("phase", ["read", "preflight", "write", "status", "readback"])
async def test_every_prepared_phase_uses_acknowledged_sms_then_private_code(private_pins, hass, phase):
    create, coordinator, client, _ = private_pins; helper = create()
    if phase == "read": replies = [required]
    else: replies = [roster(), *{"preflight": [required], "write": [roster(), required],
        "status": [roster(), UserPinDispatch("synthetic-ref", False), required],
        "readback": [roster(), UserPinDispatch(None, True), required]}[phase]]
    async def request(context, packet, guard):
        guard(); item = replies.pop(0)
        if item is required: raise required(packet, hass.loop.time())
        return item
    client.user_pin_request.side_effect = request
    if phase == "read": form = await helper.async_step(coordinator, "read", None, mode="read")
    else:
        await prepare_change(helper, coordinator)
        helper._dialogue._sleep = asyncio.sleep if phase != "status" else _no_delay
        form = await helper.async_step(coordinator, "review", {"pin_confirm": True})
    assert form["step_id"] == f"user_pin_{phase}_phone" and "otp_code" not in repr(form)
    async def send(context, packet, proof, choice, guard):
        proof.start_send(packet, choice, now=hass.loop.time()); proof.mark_sent(packet, now=hass.loop.time())
    async def verify(context, packet, proof, code, guard):
        proof.start_confirmation(packet, code, now=hass.loop.time())
        return roster() if phase in ("read", "preflight", "readback") else PinStatus.COMPLETED if phase == "status" else UserPinDispatch(None, True)
    client.user_pin_send_sms.side_effect = send; client.user_pin_verify.side_effect = verify
    form = await helper.async_step(coordinator, "send", {"phone_id": "0"})
    assert form["step_id"] == f"user_pin_{phase}_verify"
    assert next(iter(form["data_schema"].schema.values())).config["type"] == "password"
    replies.extend([UserPinDispatch(None, True), roster()] if phase == "preflight" else [roster(), roster()] if phase == "write" else [roster()] if phase == "status" else [])
    form = await helper.async_step(coordinator, "verify", {"otp_code": "012345"})
    assert form.get("reason", form.get("step_id")) == ("user_pin_select" if phase == "read" else "user_pin_operation_confirmed")


async def _no_delay(delay):
    return None


@pytest.mark.parametrize("operation,value", [("select", {}), ("select", {"user_ref": "999"}),
    ("select", {"user_ref": "01"}), ("select", {"user_ref": 0}),
    ("edit", {"pin_value": "0427", "pin_repeat": "other"}),
    ("edit", {"pin_value": "0000", "pin_repeat": "0000"}),
    ("edit", {"pin_value": "0427", "pin_repeat": "0427", "extra": True}),
    ("review", {}), ("review", {"pin_confirm": False}), ("review", {"pin_confirm": None})])
async def test_invalid_steps_do_not_query_again_or_echo_input(private_pins, operation, value):
    create, coordinator, client, _ = private_pins; helper = create()
    await helper.async_step(coordinator, "read", None, mode="change")
    if operation != "select": await helper.async_step(coordinator, "select", {"user_ref": "0"})
    if operation == "review": await helper.async_step(coordinator, "edit", {"pin_value": "0427", "pin_repeat": "0427"})
    result = await helper.async_step(coordinator, operation, value)
    assert result["errors"] and "0427" not in repr(result)
    assert client.user_pin_request.await_count == 1


@pytest.mark.parametrize("condition", ["disabled_start", "disabled_resume", "invalid_start", "wrong_coordinator", "wrong_step", "ended", "missing_dialogue", "invalid_state"])
async def test_private_flow_denies_noncurrent_or_disabled_routes(private_pins, condition):
    create, coordinator, client, enabled = private_pins; helper = create()
    if condition == "disabled_start":
        enabled[0] = False
        result = await helper.async_step(coordinator, "change", None, mode="change")
        assert result["reason"] == "user_pin_changes_unavailable";client.user_pin_request.assert_not_awaited();return
    if condition == "invalid_start":
        assert (await helper.async_step(coordinator, "read", {}, mode="read"))["reason"] == "user_pin_expired";return
    await helper.async_step(coordinator, "read", None, mode="change")
    if condition == "disabled_resume": enabled[0] = False
    elif condition == "wrong_coordinator": coordinator = Mock()
    elif condition == "ended": helper.close()
    elif condition == "missing_dialogue": helper.close();helper._dialogue = None;helper._ended = False
    elif condition == "invalid_state":
        helper._dialogue.state = "invalid"
        assert helper._render()["reason"] == "user_pin_unconfirmed";return
    result = await helper.async_step(coordinator, "view", None)
    assert result["reason"] == ("user_pin_changes_unavailable" if condition == "disabled_resume" else "user_pin_expired")


@pytest.mark.parametrize("outcome", ["error", "paused", "pending_status", "readback", "conflict"])
async def test_failed_outcomes_have_distinct_safe_messages_and_drop_private_intents(private_pins, outcome):
    create, coordinator, client, _ = private_pins;helper = create();await prepare_change(helper, coordinator)
    changed = roster().users[0].values();changed["alias"] = "changed"
    conflict = PinUserCollection(PinProtocol.DEFAULT, (LegacyUserPinSnapshot.parse(changed),))
    client.user_pin_request.side_effect = {
        "error": [RuntimeError("PRIVATE")], "paused": [MyVerisureServiceBlockedError()],
        "conflict": [conflict], "pending_status": [roster(), UserPinDispatch("synthetic-ref", False), RuntimeError("PRIVATE")],
        "readback": [roster(), UserPinDispatch(None, True), conflict]}[outcome]
    helper._dialogue._sleep = _no_delay
    result = await helper.async_step(coordinator, "review", {"pin_confirm": True})
    assert result["reason"] == {'error':'user_pin_unconfirmed','paused':'user_pin_paused','conflict':'user_pin_conflict','pending_status':'user_pin_operation_unconfirmed','readback':'user_pin_readback_unconfirmed'}[outcome]
    assert helper._dialogue is helper._review is helper._selected is None and "PRIVATE" not in repr(result)


@pytest.mark.parametrize("condition", ["empty", "uneditable", "scope_lost", "refresh", "nonmapping", "render_closed"])
async def test_empty_unknown_and_stale_users_are_distinct_and_never_mutated(private_pins, condition):
    create, coordinator, client, _ = private_pins; helper = create()
    if condition == "empty": client.user_pin_request.return_value = PinUserCollection(PinProtocol.DEFAULT, ())
    elif condition == "uneditable":
        value = roster().users[0].values();value["role"] = "MINIMUM"
        client.user_pin_request.return_value = PinUserCollection(PinProtocol.DEFAULT, (LegacyUserPinSnapshot.parse(value),))
    if condition == "render_closed":
        assert helper._render()["reason"] == "user_pin_expired";return
    result = await helper.async_step(coordinator, "read", None, mode="change")
    if condition == "empty":
        assert result["reason"] == "user_pin_empty";return
    if condition == "scope_lost":
        coordinator.last_update_success = False
        assert (await helper.async_step(coordinator, "select", None))["reason"] == "user_pin_expired"
    elif condition == "refresh":
        assert (await helper.async_step(coordinator, "select", None))["step_id"] == "user_pin_select"
    else:
        result = await helper.async_step(coordinator, "select", "PRIVATE" if condition == "nonmapping" else {"user_ref": "0"})
        assert result["errors"] and "PRIVATE" not in repr(result)
    assert client.user_pin_request.await_count == 1


@pytest.mark.parametrize("acknowledged", [False, True])
async def test_invalid_sms_inputs_and_missing_ack_never_expose_unacknowledged_code(private_pins, hass, acknowledged):
    create, coordinator, client, _ = private_pins;helper = create()
    async def blocked(context, packet, guard): raise required(packet, hass.loop.time())
    client.user_pin_request.side_effect = blocked
    await helper.async_step(coordinator, "read", None, mode="read")
    for value in ["PRIVATE", {}, {"phone_id": []}, {"phone_id": "unknown"}]:
        assert (await helper.async_step(coordinator, "send", value))["errors"]
    async def send(context, packet, proof, choice, guard):
        proof.start_send(packet, choice, now=hass.loop.time())
        if acknowledged: proof.mark_sent(packet, now=hass.loop.time())
    client.user_pin_send_sms.side_effect = send
    result = await helper.async_step(coordinator, "send", {"phone_id": "0"})
    if not acknowledged:
        assert result["reason"] == "user_pin_unconfirmed";client.user_pin_verify.assert_not_awaited();return
    for value in [{}, {"otp_code": 123456}, {"otp_code": "１２３４５６"}]:
        assert (await helper.async_step(coordinator, "verify", value))["errors"]
    assert client.user_pin_request.await_count == 1


@pytest.mark.parametrize("stop", ["cancel", "close", "ended_adapter"])
async def test_busy_or_late_results_do_not_restore_private_form_material(private_pins, stop):
    create, coordinator, client, _ = private_pins;helper = create()
    if stop == "ended_adapter":
        coordinator.async_user_pin_dialogue = AsyncMock(side_effect=lambda *args: helper.close())
        assert (await helper.async_step(coordinator, "read", None, mode="read"))["reason"] == "user_pin_expired";return
    entered, resume = asyncio.Event(), asyncio.Event()
    async def stalled(*args): entered.set();await resume.wait();return roster()
    client.user_pin_request.side_effect = stalled
    task = asyncio.create_task(helper.async_step(coordinator, "read", None, mode="read"))
    try:
        await asyncio.wait_for(entered.wait(), 5)
        with pytest.raises(ManagementError): await helper.async_step(coordinator, "read", None, mode="read")
        if stop == "cancel":
            task.cancel()
            with pytest.raises(asyncio.CancelledError): await task
        else:
            helper.close();resume.set();assert (await task)["reason"] == "user_pin_expired"
    finally:
        resume.set();helper.close()
        if not task.done(): task.cancel()


async def test_user_details_preserve_literal_empty_unknown_and_duplicate_labels(private_pins):
    create, coordinator, client, _ = private_pins;helper = create()
    first = roster().users[0].values(); first.update(alias="<literal> [link](https://example.invalid)", hasPin=None, appAccess=None)
    second = deepcopy(first);second.update(idUser="synthetic-other", role=None)
    client.user_pin_request.return_value = PinUserCollection.parse(PinProtocol.DEFAULT, [first, second])
    result = await helper.async_step(coordinator, "read", None, mode="read")
    options = next(iter(result["data_schema"].schema.values())).config["options"]
    assert options[0]["value"] == "0" and options[1]["value"] == "1" and options[0]["label"] != options[1]["label"]
    result = await helper.async_step(coordinator, "select", {"user_ref": "1"})
    assert result["description_placeholders"]["has_pin"] == "null" and result["description_placeholders"]["role"] == "null"
    assert r"\<literal\>" in result["description_placeholders"]["alias"]
    assert client.user_pin_request.await_count == 1


async def test_loaded_entry_notifications_do_not_expire_an_active_private_read(private_pins):
    create, coordinator, _, _ = private_pins; helper = create()
    await helper.async_step(coordinator, "read", None, mode="read")
    coordinator.config_entry._async_process_on_state_change()
    assert not helper._ended and helper._close_handle is None and not helper._timer.cancelled()


async def test_prepared_nested_sms_discards_the_entered_write_code(private_pins, hass):
    create, coordinator, client, _ = private_pins;helper = create()
    replies = [roster(), roster(), required, required, roster()]
    async def request(context, packet, guard):
        value = replies.pop(0)
        if value is required: raise required(packet, hass.loop.time())
        return value
    async def send(context, packet, proof, choice, guard):
        proof.start_send(packet, choice, now=hass.loop.time());proof.mark_sent(packet, now=hass.loop.time())
    async def verify(context, packet, proof, code, guard):
        proof.start_confirmation(packet, code, now=hass.loop.time())
        return roster() if packet.phase == "preflight" else UserPinDispatch(None, True)
    client.user_pin_request.side_effect = request;client.user_pin_send_sms.side_effect = send;client.user_pin_verify.side_effect = verify
    await prepare_change(helper, coordinator)
    assert (await helper.async_step(coordinator, "review", {"pin_confirm": True}))["step_id"] == "user_pin_write_phone"
    await helper.async_step(coordinator, "send", {"phone_id": "0"})
    result = await helper.async_step(coordinator, "verify", {"otp_code": "012345"})
    assert result["step_id"] == "user_pin_preflight_phone" and "012345" not in repr(result)
    await helper.async_step(coordinator, "send", {"phone_id": "0"})
    result = await helper.async_step(coordinator, "verify", {"otp_code": "123456"})
    assert result["step_id"] == "user_pin_write_resume" and "123456" not in repr(result)
    assert (await helper.async_step(coordinator, "verify", {"otp_code": "012345"}))["reason"] == "user_pin_operation_confirmed"
    assert helper._review is helper._dialogue is None and client.user_pin_send_sms.await_count == 2


@pytest.mark.parametrize("mode", ["read", "change", "cancel", "session"])
async def test_actual_private_rest_uses_same_forms_and_no_public_state(hass, hass_client, installation, enable_custom_integrations, monkeypatch, caplog, mode):
    entry, _, coordinator, client = installation;grant(coordinator)
    # A public identifier can coincidentally contain four PIN-shaped digits.
    hass.states.async_set("sensor.synthetic_public_counter", "sequence-0427-example")
    if mode != "read": monkeypatch.setattr(pin_forms, "PIN_CHANGE_CONFIRMATION_APPROVED", True)
    client.user_pin_request.return_value = roster()
    before = deepcopy(dict(entry.data)), deepcopy(dict(entry.options)), deepcopy(coordinator.data)
    assert await async_setup_component(hass, "config", {})
    config_entry_api.async_setup(hass);http = await hass_client();base = "/api/config/config_entries/flow"
    events = [];unsubscribe = hass.bus.async_listen("call_service", lambda event: events.append(event.data))
    menu = await (await http.post(base, json={"handler": DOMAIN, "entry_id": entry.entry_id})).json()
    resource = base + "/" + menu["flow_id"]
    await http.post(resource, json={"next_step_id": "user_pin"})
    selected = "read" if mode == "read" else "change"
    form = await (await http.post(resource, json={"next_step_id": "user_pin_" + selected})).json()
    assert form["step_id"] == "user_pin_select" and form["data_schema"][0]["selector"]["select"]["options"][0]["value"] == "0"
    form = await (await http.post(resource, json={"user_ref": "0"})).json()
    if mode in ("read", "cancel"):
        assert (await http.delete(resource)).status == 200
    else:
        assert all(field["selector"]["text"]["type"] == "password" for field in form["data_schema"])
        form = await (await http.post(resource, json={"pin_value": "0427", "pin_repeat": "0427"})).json()
        assert form["step_id"] == "user_pin_review" and form["description_placeholders"]["duress"] == '"0429"'
        if mode == "session": coordinator.get_session_hash.return_value = "other"
        else: client.user_pin_request.side_effect = [roster(), UserPinDispatch(None, True), roster()]
        result = await (await http.post(resource, json={"pin_confirm": True})).json()
        assert result["reason"] == ("user_pin_expired" if mode == "session" else "user_pin_operation_confirmed")
    unsubscribe()
    assert not hass.config_entries.flow.async_progress() and client.user_pin_request.await_count == (4 if mode == "change" else 1)
    assert (entry.data, entry.options, coordinator.data) == before
    public = repr(management_catalog(hass, entry.entry_id)) + repr(hass.states.async_all()) + repr(entry.data) + repr(entry.options) + repr(events) + caplog.text
    assert _PIN_TOKEN.search(public) is None
    assert not any(value in public for value in ("synthetic-login", "example.invalid"))


async def test_rest_denies_authenticated_nonadministrator_before_roster(hass, hass_client, hass_read_only_access_token, installation, enable_custom_integrations):
    entry, _, coordinator, client = installation;grant(coordinator)
    assert await async_setup_component(hass, "config", {}) and await async_setup_component(hass, "api", {})
    config_entry_api.async_setup(hass);http = await hass_client(hass_read_only_access_token)
    assert (await http.get("/api/")).status == 200
    assert (await http.post("/api/config/config_entries/flow", json={"handler": DOMAIN, "entry_id": entry.entry_id})).status == 401
    client.user_pin_request.assert_not_awaited()


async def test_direct_unoffered_change_is_denied_before_private_read(hass, installation, enable_custom_integrations):
    entry, _, coordinator, client = installation;grant(coordinator)
    menu = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "reconfigure", "entry_id": entry.entry_id})
    handler = hass.config_entries.flow._progress[menu["flow_id"]]
    result = await handler.async_step_user_pin_change()
    assert result["reason"] == "user_pin_changes_unavailable"
    client.user_pin_request.assert_not_awaited()
    hass.config_entries.flow.async_abort(menu["flow_id"])


async def test_normal_coordinator_updates_close_revoked_forms_without_extra_queries(private_pins, hass):
    create, coordinator, client, _ = private_pins; helper = create()
    coordinator.async_update_listeners()  # No roster or scope exists yet.
    await helper.async_step(coordinator, "read", None, mode="read")
    coordinator.async_update_listeners()
    assert not helper._ended
    coordinator.data["detailed_installation"]["installation"]["role"] = "USER"
    coordinator.async_update_listeners();coordinator.async_update_listeners()
    await hass.async_block_till_done()
    assert helper._ended and helper._dialogue is helper._unsubscribe_update is None
    assert client.user_pin_request.await_count == 1


async def test_panel_and_native_share_the_same_read_and_pending_change_admission(hass, installation, enable_custom_integrations, monkeypatch):
    entry, _, coordinator, client = installation;grant(coordinator)
    view = management_catalog(hass, entry.entry_id)["selected"]
    assert "user_pin_read" in view["private_actions"] and "user_pin_change" not in view["private_actions"]
    monkeypatch.setattr(pin_forms, "PIN_CHANGE_CONFIRMATION_APPROVED", True)
    assert "user_pin_change" in management_catalog(hass, entry.entry_id)["selected"]["private_actions"]
    coordinator.last_update_success = False
    assert "user_pin_read" not in management_catalog(hass, entry.entry_id)["selected"]["private_actions"]
    client.user_pin_request.assert_not_awaited()


async def test_two_entries_keep_native_and_rest_rosters_and_scopes_independent(hass, hass_client, installation, enable_custom_integrations):
    first, _, owner, client = installation
    native = await open_mode(hass, installation)
    owned = hass.config_entries.flow._progress[native["flow_id"]]._user_pin_flow._dialogue.scope
    second = MockConfigEntry(domain=DOMAIN, state=ConfigEntryState.LOADED, data={"installation_id": "other"}, options={"management_enabled": True});second.add_to_hass(hass)
    other = object.__new__(MyVerisureDataUpdateCoordinator)
    DataUpdateCoordinator.__init__(other, hass, logging.getLogger(__name__), name="other PIN users", config_entry=second)
    other.config_entry = second;other.installation_id = "other";second.runtime_data = other
    other.async_login = AsyncMock(return_value=True);other.get_session_hash = Mock(return_value="other-session")
    other.data = deepcopy(owner.data);other.data["detailed_installation"]["installation"]["numinst"] = "other"
    other.composition_root = Mock();transport = Mock(spec=ManagementClient);other.composition_root.get.return_value = transport
    value = roster().users[0].values();value["alias"] = "Other private synthetic alias"
    transport.user_pin_request.return_value = PinUserCollection.parse(PinProtocol.DEFAULT, [value])
    assert await async_setup_component(hass, "config", {})
    config_entry_api.async_setup(hass);http = await hass_client();base = "/api/config/config_entries/flow"
    menu = await (await http.post(base, json={"handler": DOMAIN, "entry_id": second.entry_id})).json()
    resource = base + "/" + menu["flow_id"]
    await http.post(resource, json={"next_step_id": "user_pin"})
    form = await (await http.post(resource, json={"next_step_id": "user_pin_read"})).json()
    second_scope = hass.config_entries.flow._progress[form["flow_id"]]._user_pin_flow._dialogue.scope
    with pytest.raises(ManagementError): owner.require_user_pin_scope(second_scope)
    with pytest.raises(ManagementError): other.require_user_pin_scope(owned)
    result = await (await http.post(resource, json={"user_ref": "0"})).json()
    assert "Other private synthetic alias" in result["description_placeholders"]["alias"]
    assert transport.user_pin_request.await_count == client.user_pin_request.await_count == 1
    assert transport.user_pin_request.await_args.args[0].installation_id == "other"
    owner.require_user_pin_scope(owned)
    assert (await http.delete(resource)).status == 200
    assert (await hass.config_entries.flow.async_configure(native["flow_id"], {"user_ref": "0"}))["step_id"] == "user_pin_view"
    assert (await hass.config_entries.flow.async_configure(native["flow_id"], {}))["reason"] == "user_pin_closed"


async def test_private_presenter_accepts_a_separately_selected_modern_protocol(private_pins, monkeypatch):
    create, coordinator, client, _ = private_pins
    open_scope = coordinator.open_user_pin_scope
    monkeypatch.setattr(coordinator, "open_user_pin_scope", lambda: open_scope(PinProtocol.DEVICES))
    client.user_pin_request.return_value = PinUserCollection(PinProtocol.DEVICES, (original(PinProtocol.DEVICES),))
    helper = create()
    assert (await helper.async_step(coordinator, "read", None, mode="read"))["step_id"] == "user_pin_select"
    assert (await helper.async_step(coordinator, "select", {"user_ref": "0"}))["step_id"] == "user_pin_view"


@pytest.mark.parametrize("phase", ["read", "preflight", "write", "status", "readback"])
async def test_every_sms_phase_is_serialized_through_actual_ha_rest(hass, hass_client, installation, enable_custom_integrations, monkeypatch, phase):
    entry, _, coordinator, client = installation;grant(coordinator)
    monkeypatch.setattr(pin_forms, "PIN_CHANGE_CONFIRMATION_APPROVED", True)
    replies = [required] if phase == "read" else [roster(), *{"preflight": [required], "write": [roster(), required],
        "status": [roster(), UserPinDispatch("synthetic-ref", False), required], "readback": [roster(), UserPinDispatch(None, True), required]}[phase]]
    async def request(context, packet, guard):
        guard();item = replies.pop(0)
        if item is required: raise required(packet, hass.loop.time())
        return item
    async def send(context, packet, proof, choice, guard):
        proof.start_send(packet, choice, now=hass.loop.time());proof.mark_sent(packet, now=hass.loop.time())
    async def verify(context, packet, proof, code, guard):
        proof.start_confirmation(packet, code, now=hass.loop.time())
        return roster() if phase in ("read", "preflight", "readback") else PinStatus.COMPLETED if phase == "status" else UserPinDispatch(None, True)
    client.user_pin_request.side_effect = request;client.user_pin_send_sms.side_effect = send;client.user_pin_verify.side_effect = verify
    assert await async_setup_component(hass, "config", {})
    config_entry_api.async_setup(hass);http = await hass_client();base = "/api/config/config_entries/flow"
    menu = await (await http.post(base, json={"handler": DOMAIN, "entry_id": entry.entry_id})).json()
    resource = base + "/" + menu["flow_id"]
    await http.post(resource, json={"next_step_id": "user_pin"})
    form = await (await http.post(resource, json={"next_step_id": "user_pin_read" if phase == "read" else "user_pin_change"})).json()
    if phase != "read":
        hass.config_entries.flow._progress[menu["flow_id"]]._user_pin_flow._dialogue._sleep = _no_delay
        await http.post(resource, json={"user_ref": "0"})
        await http.post(resource, json={"pin_value": "0427", "pin_repeat": "0427"})
        form = await (await http.post(resource, json={"pin_confirm": True})).json()
    assert form["step_id"] == f"user_pin_{phase}_phone" and "otp_code" not in repr(form)
    assert form["data_schema"][0]["selector"]["select"]["options"] == [{"value": "0", "label": "••••01"}]
    code = await (await http.post(resource, json={"phone_id": "0"})).json()
    assert code["step_id"] == f"user_pin_{phase}_verify" and code["data_schema"][0]["selector"]["text"]["type"] == "password"
    replies.extend([UserPinDispatch(None, True), roster()] if phase == "preflight" else [roster(), roster()] if phase == "write" else [roster()] if phase == "status" else [])
    result = await (await http.post(resource, json={"otp_code": "012345"})).json()
    assert result.get("reason", result.get("step_id")) == ("user_pin_select" if phase == "read" else "user_pin_operation_confirmed")
    if phase == "read": assert (await http.delete(resource)).status == 200
    assert not hass.config_entries.flow.async_progress() and client.user_pin_send_sms.await_count == 1


async def test_missing_sms_ack_aborts_actual_rest_without_showing_code(hass, hass_client, installation, enable_custom_integrations):
    entry, _, coordinator, client = installation;grant(coordinator)
    async def blocked(context, packet, guard): raise required(packet, hass.loop.time())
    client.user_pin_request.side_effect = blocked;client.user_pin_send_sms.return_value = None
    assert await async_setup_component(hass, "config", {})
    config_entry_api.async_setup(hass);http = await hass_client();base = "/api/config/config_entries/flow"
    menu = await (await http.post(base, json={"handler": DOMAIN, "entry_id": entry.entry_id})).json()
    resource = base + "/" + menu["flow_id"]
    await http.post(resource, json={"next_step_id": "user_pin"})
    await http.post(resource, json={"next_step_id": "user_pin_read"})
    result = await (await http.post(resource, json={"phone_id": "0"})).json()
    assert result["reason"] == "user_pin_unconfirmed" and "otp_code" not in repr(result)
    client.user_pin_verify.assert_not_awaited()
