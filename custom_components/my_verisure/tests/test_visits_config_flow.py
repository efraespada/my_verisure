"""Private native/REST visit forms use invented cases and explicit human review."""

# flake8: noqa: F811
import asyncio
from copy import deepcopy
import logging
from unittest.mock import AsyncMock, Mock

from homeassistant.components.config import config_entries as config_entry_api
from homeassistant.config_entries import ConfigEntryState
from homeassistant.setup import async_setup_component
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
from pytest_homeassistant.common import MockConfigEntry
import pytest

from custom_components.my_verisure.core.application.exceptions import MyVerisureServiceBlockedError
from custom_components.my_verisure.core.application.management import ManagementError
from custom_components.my_verisure.core.application.protected_visits import (
    VisitCapacity, VisitInterventionRequired, VisitRoster, VisitVerification,
    VisitVerificationRequired,
)
from custom_components.my_verisure.core.const import DOMAIN
from custom_components.my_verisure.coordinator import MyVerisureDataUpdateCoordinator
from custom_components.my_verisure.core.api.management_client import ManagementClient
from custom_components.my_verisure.core.tests.unit.test_private_visits import raw
from custom_components.my_verisure.visits_config_flow import VisitsConfigFlow
from custom_components.my_verisure.tests.test_management_services import installation  # noqa:F401
from custom_components.my_verisure.tests.test_visit_admission import prepare


@pytest.fixture
def forms(hass, installation):
    _, _, coordinator, client = installation
    unused = prepare(coordinator, client)
    coordinator.release_visit_scope(unused.scope)
    unused.close()
    created = []
    def create():
        flow = VisitsConfigFlow(hass, coordinator, lambda **kw: {"type": "form", **kw}, lambda **kw: {"type": "abort", **kw}, Mock())
        created.append(flow)
        return flow
    yield create, coordinator, client
    for flow in created:
        flow.close()


async def selected(forms):
    create, coordinator, _ = forms
    flow = create()
    form = await flow.async_step(coordinator, "read", None)
    assert form["step_id"] == "visits_select"
    form = await flow.async_step(coordinator, "select", {"visit_ref": "0"})
    assert form["step_id"] == "visits_view"
    return flow


@pytest.mark.parametrize("cancel", [False, True])
async def test_native_review_is_explicit_and_confirmation_is_read_back(forms, cancel):
    _, c, client = forms
    flow = await selected(forms)
    form = await flow.async_step(c, "view", {"visit_action": "cancel" if cancel else "slots"})
    assert form["step_id"] == ("visits_cancel" if cancel else "visits_date")
    if cancel:
        form = await flow.async_step(c, "cancel", {"reason": "dontWant"})
    else:
        form = await flow.async_step(c, "date", {"date_from": "2027-01-09"})
        assert form["step_id"] == "visits_slots"
        form = await flow.async_step(c, "slots", {"slot_ref": "0"})
    assert form["step_id"] == "visits_review"
    assert "invented-visit" not in repr(form) and "technicianUrl" not in repr(form)
    before = client.visit_request.await_count
    assert (await flow.async_step(c, "review", {"confirm": False}))["errors"] == {"base": "visits_input_invalid"}
    assert client.visit_request.await_count == before
    result = await flow.async_step(c, "review", {"confirm": True})
    assert result["reason"] == "visits_confirmed"
    assert flow._selected is flow._dialogue is None


@pytest.mark.parametrize("bad", [{}, {"visit_ref": "00"}, {"visit_ref": "invented-visit"}, {"visit_ref": "9"}, {"visit_ref": "0", "extra": True}, []])
async def test_bad_resource_selection_stays_local(forms, bad):
    create, c, client = forms
    flow = create()
    await flow.async_step(c, "read", None)
    result = await flow.async_step(c, "select", bad)
    assert result["errors"] == {"base": "visits_input_invalid"}
    assert client.visit_request.await_count == 1


@pytest.mark.parametrize("command,bad", [("view", {}), ("view", {"visit_action": "foreign"}), ("date", {}), ("date", {"date_from": "2027-02-31"}), ("cancel", {}), ("cancel", {"reason": "foreign"})])
async def test_bad_local_action_date_or_reason_never_reaches_provider(forms, command, bad):
    _, c, client = forms
    flow = await selected(forms)
    if command != "view":
        await flow.async_step(c, "view", {"visit_action": "slots" if command == "date" else "cancel"})
    before = client.visit_request.await_count
    result = await flow.async_step(c, command, bad)
    assert result["errors"] == {"base": "visits_input_invalid"}
    assert client.visit_request.await_count == before


async def test_read_only_scope_or_unreadable_visit_exposes_no_change_choice(forms):
    create, c, client = forms
    c.data["detailed_installation"]["installation"]["services"] = []
    flow = await selected(forms)
    form = await flow.async_step(c, "view", None)
    selector = next(iter(form["data_schema"].schema.values()))
    assert selector.config["options"] == ["back", "close"]
    assert (await flow.async_step(c, "view", {"visit_action": "slots"}))["errors"]["base"] == "visits_input_invalid"
    form = await flow.async_step(c, "view", {"visit_action": "back"})
    assert form["step_id"] == "visits_select"
    await flow.async_step(c, "select", {"visit_ref": "0"})
    assert (await flow.async_step(c, "view", {"visit_action": "close"}))["reason"] == "visits_closed"


@pytest.mark.parametrize("kind,reason", [("empty", "visits_empty"), ("unknown", "visits_unknown"), ("no-slots", "visits_no_slots"), ("partial-slots", "visits_slots_unknown")])
async def test_missing_and_confirmed_empty_lists_or_slots_have_distinct_outcomes(forms, kind, reason):
    create, c, client = forms
    original = client.visit_request.side_effect
    async def reply(ctx, packet, guard):
        if kind in ("empty", "unknown"):
            return VisitRoster(packet.scope, () if kind == "empty" else None)
        if packet.phase == "capacity":
            return VisitCapacity(packet.scope, packet.original, packet.date_from, () if kind == "no-slots" else None, ())
        return await original(ctx, packet, guard)
    client.visit_request.side_effect = reply
    flow = create()
    result = await flow.async_step(c, "read", None)
    if kind.endswith("slots"):
        await flow.async_step(c, "select", {"visit_ref": "0"})
        await flow.async_step(c, "view", {"visit_action": "slots"})
        result = await flow.async_step(c, "date", {"date_from": "2027-01-09"})
    assert result["reason"] == reason


@pytest.mark.parametrize("event", ["expiry", "unload", "scope", "cancel", "cancel-after-unload"])
async def test_every_lifetime_exit_hides_details_and_releases_authority(forms, hass, event):
    _, c, _ = forms
    flow = await selected(forms)
    dialogue = flow._dialogue
    if event == "expiry": flow._expire()
    elif event == "cancel": flow.close()
    elif event in ("unload", "cancel-after-unload"):
        c.config_entry._async_set_state(hass, ConfigEntryState.UNLOAD_IN_PROGRESS, None)
        if event == "cancel-after-unload": flow.close()
        await hass.async_block_till_done()
    else:
        c.get_session_hash.return_value = "other"
        c.async_set_updated_data(c.data)
        await hass.async_block_till_done()
    assert flow._dialogue is flow._selected is None and dialogue.collection is None
    assert flow._timer is flow._unsubscribe is flow._unsubscribe_update is None
    with pytest.raises(ManagementError): c.require_visit_scope(dialogue.scope)


async def open_read(hass, entry):
    menu = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "reconfigure", "entry_id": entry.entry_id})
    assert "visits" in menu["menu_options"]
    menu = await hass.config_entries.flow.async_configure(menu["flow_id"], {"next_step_id": "visits"})
    assert menu["menu_options"] == ["visits_read"]
    return await hass.config_entries.flow.async_configure(menu["flow_id"], {"next_step_id": "visits_read"})


async def test_actual_native_flow_closes_and_removes_private_helper(hass, installation, enable_custom_integrations):
    entry, _, c, client = installation
    prepare(c, client)
    form = await open_read(hass, entry)
    form = await hass.config_entries.flow.async_configure(form["flow_id"], {"visit_ref": "0"})
    result = await hass.config_entries.flow.async_configure(form["flow_id"], {"visit_action": "close"})
    assert result["reason"] == "visits_closed"


@pytest.mark.parametrize("phase", ["read", "capacity", "preflight", "preflight_slots", "write", "readback"])
async def test_actual_rest_phase_sms_requires_ack_and_verifies_without_public_state(hass, hass_client, installation, enable_custom_integrations, caplog, phase):
    entry, _, c, client = installation
    prepare(c, client)
    original = client.visit_request.side_effect
    challenged = []
    async def query(ctx, packet, guard):
        if packet.phase == phase and not challenged:
            challenged.append(packet)
            raise VisitVerificationRequired(VisitVerification.open(packet, {"auth-type": "otp", "auth-code": "10001", "auth-otp-hash": "invented-hash", "auth-phones": [{"id": 7, "phone": "******01"}]}, now=hass.loop.time()))
        return await original(ctx, packet, guard)
    async def send(ctx, packet, proof, choice, guard):
        guard()
        proof.start_send(packet, choice, now=hass.loop.time())
        proof.mark_sent(packet, now=hass.loop.time())
    async def verify(ctx, packet, proof, code, guard):
        guard()
        assert packet is challenged[0]
        proof.start_confirmation(packet, code, now=hass.loop.time())
        return await original(ctx, packet, guard)
    client.visit_request.side_effect = query
    client.visit_send_sms.side_effect = send
    client.visit_verify.side_effect = verify
    before = deepcopy(c.data), dict(entry.data), dict(entry.options)
    events = []
    unsubscribe = hass.bus.async_listen("call_service", lambda event: events.append(event.data))
    assert await async_setup_component(hass, "config", {})
    config_entry_api.async_setup(hass)
    http = await hass_client()
    base = "/api/config/config_entries/flow"
    result = await (await http.post(base, json={"handler": DOMAIN, "entry_id": entry.entry_id})).json()
    url = base + "/" + result["flow_id"]
    for step in ("visits", "visits_read"):
        result = await (await http.post(url, json={"next_step_id": step})).json()
    async def resume(form):
        assert form["step_id"] == ("visits_readback_phone" if phase == "readback" else "visits_phone")
        assert all(field["name"] != "otp_code" for field in form["data_schema"])
        client.visit_send_sms.assert_not_awaited()
        form = await (await http.post(url, json={"phone_id": "0"})).json()
        assert form["data_schema"][0]["selector"]["text"]["type"] == "password"
        assert "012345" not in repr(form)
        return await (await http.post(url, json={"otp_code": "012345"})).json()
    if phase == "read": result = await resume(result)
    result = await (await http.post(url, json={"visit_ref": "0"})).json()
    result = await (await http.post(url, json={"visit_action": "slots"})).json()
    result = await (await http.post(url, json={"date_from": "2027-01-09"})).json()
    if phase == "capacity": result = await resume(result)
    result = await (await http.post(url, json={"slot_ref": "0"})).json()
    assert result["step_id"] == "visits_review"
    result = await (await http.post(url, json={"confirm": True})).json()
    if phase not in ("read", "capacity"): result = await resume(result)
    assert result["reason"] == "visits_confirmed" and len(challenged) == 1
    assert (c.data, dict(entry.data), dict(entry.options)) == before
    assert not events and "012345" not in caplog.text and "invented-hash" not in caplog.text
    unsubscribe()


async def test_rest_non_administrator_cannot_start_a_private_visit_query(hass, hass_client, hass_read_only_access_token, installation, enable_custom_integrations):
    entry, _, c, client = installation
    prepare(c, client)
    assert await async_setup_component(hass, "config", {}) and await async_setup_component(hass, "api", {})
    config_entry_api.async_setup(hass)
    http = await hass_client(hass_read_only_access_token)
    assert (await http.get("/api/")).status == 200
    assert (await http.post("/api/config/config_entries/flow", json={"handler": DOMAIN, "entry_id": entry.entry_id})).status == 401
    client.visit_request.assert_not_awaited()


@pytest.mark.parametrize("command,values", [("select", None), ("read", {}), ("send", None)])
async def test_unopened_step_cannot_allocate_or_query(forms, command, values):
    create, c, client = forms
    assert (await create().async_step(c, command, values))["reason"] == "visits_expired"
    client.visit_request.assert_not_awaited()


async def test_missing_foreign_busy_or_wrong_live_scope_is_rejected(forms):
    create, c, _ = forms
    assert create()._render()["reason"] == "visits_expired"
    flow = create()
    assert (await flow.async_step(Mock(), "read", None))["reason"] == "visits_expired"
    assert (await flow.async_step(c, "read", None))["reason"] == "visits_expired"
    flow = await selected(forms)
    flow._busy = True
    with pytest.raises(ManagementError): await flow.async_step(c, "view", None)
    flow._busy = False
    c.get_session_hash.return_value = "other"
    assert (await flow.async_step(c, "view", None))["reason"] == "visits_expired"


async def test_current_page_wrong_page_and_closed_dialogue_do_not_query_again(forms):
    create, c, client = forms
    flow = create()
    await flow.async_step(c, "read", None)
    assert (await flow.async_step(c, "select", None))["step_id"] == "visits_select"
    assert (await flow.async_step(c, "view", {}))["reason"] == "visits_expired"
    flow = create()
    await flow.async_step(c, "read", None)
    flow._dialogue.state = "closed"
    assert flow._render()["reason"] == "visits_unconfirmed"


@pytest.mark.parametrize("failure", ["error", "pause", "cancel", "late", "late-error", "native"])
async def test_awaited_failure_or_late_result_cannot_republish_private_forms(forms, failure):
    create, c, _ = forms
    flow = create()
    async def command(*args):
        if failure.startswith("late"): flow.close()
        if failure == "native": raise VisitInterventionRequired("Use the official app")
        if failure == "pause": raise MyVerisureServiceBlockedError("PRIVATE")
        if failure == "cancel": raise asyncio.CancelledError()
        if failure in ("error", "late-error"): raise ValueError("PRIVATE")
    c.async_visit_dialogue = AsyncMock(side_effect=command)
    if failure == "cancel":
        with pytest.raises(asyncio.CancelledError): await flow.async_step(c, "read", None)
    else:
        result = await flow.async_step(c, "read", None)
        assert result["type"] == "abort" and "PRIVATE" not in repr(result)
    assert flow._dialogue is flow._selected is None


@pytest.mark.parametrize("failure,reason", [("error", "visits_readback_unconfirmed"), ("pause", "visits_readback_paused"), ("native", "visits_readback_intervention_required"), ("late", "visits_readback_unconfirmed")])
async def test_accepted_change_remains_distinct_when_confirmation_fails(forms, failure, reason):
    _, c, client = forms
    flow = await selected(forms)
    await flow.async_step(c, "view", {"visit_action": "slots"})
    await flow.async_step(c, "date", {"date_from": "2027-01-09"})
    await flow.async_step(c, "slots", {"slot_ref": "0"})
    original = client.visit_request.side_effect
    async def reply(ctx, packet, guard):
        if packet.phase == "readback":
            if failure == "pause": raise MyVerisureServiceBlockedError("PRIVATE")
            if failure == "native": raise VisitInterventionRequired("Use the official app")
            if failure == "late":
                result = await original(ctx, packet, guard)
                flow.close()
                return result
            raise ValueError("PRIVATE")
        return await original(ctx, packet, guard)
    client.visit_request.side_effect = reply
    result = await flow.async_step(c, "review", {"confirm": True})
    assert result["reason"] == reason
    assert [call.args[1].phase for call in client.visit_request.await_args_list].count("write") == 1


@pytest.mark.parametrize("bad", [{}, {"slot_ref": "00"}, {"slot_ref": "9"}])
async def test_bad_offer_is_local(forms, bad):
    _, c, client = forms
    flow = await selected(forms)
    await flow.async_step(c, "view", {"visit_action": "slots"})
    await flow.async_step(c, "date", {"date_from": "2027-01-09"})
    before = client.visit_request.await_count
    assert (await flow.async_step(c, "slots", bad))["errors"]["base"] == "visits_input_invalid"
    assert client.visit_request.await_count == before


async def test_actual_rest_nested_read_requires_two_password_fields_after_their_acks(hass, hass_client, installation, enable_custom_integrations):
    entry, _, c, client = installation
    prepare(c, client)
    original = client.visit_request.side_effect
    blocks, verified = {"write": 1}, []
    async def query(ctx, packet, guard):
        if blocks.get(packet.phase, 0):
            blocks[packet.phase] -= 1
            raise VisitVerificationRequired(VisitVerification.open(packet, {"auth-type": "otp", "auth-code": "10001", "auth-otp-hash": "invented-" + packet.phase, "auth-phones": [{"id": 7, "phone": "******01"}]}, now=hass.loop.time()))
        return await original(ctx, packet, guard)
    async def send(ctx, packet, proof, choice, guard):
        proof.start_send(packet, choice, now=hass.loop.time())
        proof.mark_sent(packet, now=hass.loop.time())
    async def verify(ctx, packet, proof, code, guard):
        verified.append(packet.phase)
        proof.start_confirmation(packet, code, now=hass.loop.time())
        return await original(ctx, packet, guard)
    client.visit_request.side_effect = query
    client.visit_send_sms.side_effect = send
    client.visit_verify.side_effect = verify
    assert await async_setup_component(hass, "config", {})
    config_entry_api.async_setup(hass)
    http = await hass_client()
    base = "/api/config/config_entries/flow"
    result = await (await http.post(base, json={"handler": DOMAIN, "entry_id": entry.entry_id})).json()
    url = base + "/" + result["flow_id"]
    for values in ({"next_step_id": "visits"}, {"next_step_id": "visits_read"}, {"visit_ref": "0"}, {"visit_action": "slots"}, {"date_from": "2027-01-09"}, {"slot_ref": "0"}, {"confirm": True}, {"phone_id": "0"}):
        result = await (await http.post(url, json=values)).json()
    assert result["step_id"] == "visits_verify"
    blocks.update(preflight=1, preflight_slots=1)
    result = await (await http.post(url, json={"otp_code": "012345"})).json()
    for read_code in ("112233", "445566"):
        assert result["step_id"] == "visits_phone" and "write" not in verified
        result = await (await http.post(url, json={"phone_id": "0"})).json()
        assert result["step_id"] == "visits_nested_verify"
        assert len(result["data_schema"]) == 2
        assert all(field["selector"]["text"]["type"] == "password" for field in result["data_schema"])
        # HA schema enforcement rejects an unoffered incomplete proof before
        # the integration sees it; no original write can use that code.
        assert (await http.post(url, json={"otp_code": read_code})).status == 400
        result = await (await http.post(url, json={"otp_code": read_code, "write_otp_code": "012345"})).json()
    assert result["reason"] == "visits_confirmed"
    assert verified == ["preflight", "preflight_slots", "write"]


@pytest.mark.parametrize("unscheduled", [False, True])
async def test_native_unchanged_confirmation_and_unscheduled_action_choices(forms, unscheduled):
    create, c, client = forms
    original = client.visit_request.side_effect
    async def reply(ctx, packet, guard):
        if packet.phase in ("read", "preflight"):
            return VisitRoster.parse(packet.scope, {"res": "OK", "maintenances": [raw(date=None if unscheduled else "2027-01-09", slot=None if unscheduled else "9-13")]})
        return await original(ctx, packet, guard)
    client.visit_request.side_effect = reply
    flow = await selected(forms)
    result = await flow.async_step(c, "view", None)
    choices = next(iter(result["data_schema"].schema.values())).config["options"]
    assert ("cancel" not in choices) is unscheduled
    if unscheduled:
        return
    await flow.async_step(c, "view", {"visit_action": "slots"})
    await flow.async_step(c, "date", {"date_from": "2027-01-09"})
    await flow.async_step(c, "slots", {"slot_ref": "0"})
    assert (await flow.async_step(c, "review", {"confirm": True}))["reason"] == "visits_unchanged"
    assert not any(call.args[1].phase == "write" for call in client.visit_request.await_args_list)


async def test_invalid_phone_and_code_are_local_to_the_current_native_step(forms, hass):
    create, c, client = forms
    async def blocked(ctx, packet, guard):
        raise VisitVerificationRequired(VisitVerification.open(packet, {"auth-type": "otp", "auth-code": "10001", "auth-otp-hash": "invented-hash", "auth-phones": [{"id": 7, "phone": "******01"}]}, now=hass.loop.time()))
    async def send(ctx, packet, proof, choice, guard):
        proof.start_send(packet, choice, now=hass.loop.time())
        proof.mark_sent(packet, now=hass.loop.time())
    client.visit_request.side_effect = blocked
    client.visit_send_sms.side_effect = send
    flow = create()
    await flow.async_step(c, "read", None)
    assert (await flow.async_step(c, "send", {"phone_id": "9"}))["errors"]["base"] == "visits_input_invalid"
    client.visit_send_sms.assert_not_awaited()
    await flow.async_step(c, "send", {"phone_id": "0"})
    assert (await flow.async_step(c, "verify", {"otp_code": "wrong"}))["errors"]["base"] == "visits_input_invalid"
    client.visit_verify.assert_not_awaited()


async def test_lifetime_listeners_handle_loaded_not_started_and_duplicate_revocation(forms, monkeypatch, hass):
    create, c, _ = forms
    old = c.config_entry.async_on_state_change
    callbacks = []
    def subscribe(callback):
        callbacks.append(callback)
        return old(callback)
    monkeypatch.setattr(c.config_entry, "async_on_state_change", subscribe)
    flow = create()
    callbacks[0]()  # Already loaded: no spurious expiration.
    c.async_set_updated_data(c.data)  # No private read has started.
    assert flow._close_handle is None
    await flow.async_step(c, "read", None)
    c.async_set_updated_data(c.data)
    assert flow._close_handle is None
    c.get_session_hash.return_value = "other"
    c.async_set_updated_data(c.data)
    pending = flow._close_handle
    c.async_set_updated_data(c.data)
    assert pending is not None and flow._close_handle is pending
    await hass.async_block_till_done()
    assert flow._dialogue is None


async def test_dispatch_revokes_and_erases_other_open_native_observations(forms, hass):
    older = await selected(forms)
    newer = await selected(forms)
    _, c, _ = forms
    await newer.async_step(c, "view", {"visit_action": "slots"})
    await newer.async_step(c, "date", {"date_from": "2027-01-09"})
    await newer.async_step(c, "slots", {"slot_ref": "0"})
    await newer.async_step(c, "review", {"confirm": True})
    await hass.async_block_till_done()
    assert older._dialogue is older._selected is None
    assert older._timer is older._unsubscribe is older._unsubscribe_update is None
    assert older._unsubscribe_scope is None


async def test_two_entries_keep_native_and_rest_scopes_records_and_cleanup_independent(hass, hass_client, installation, enable_custom_integrations):
    first, _, owner, client = installation
    unused = prepare(owner, client)
    owner.release_visit_scope(unused.scope)
    native = await open_read(hass, first)
    owned = hass.config_entries.flow._progress[native["flow_id"]]._visits_flow._dialogue.scope
    second = MockConfigEntry(domain=DOMAIN, state=ConfigEntryState.LOADED, data={"installation_id": "other"}, options={"management_enabled": True})
    second.add_to_hass(hass)
    other = object.__new__(MyVerisureDataUpdateCoordinator)
    DataUpdateCoordinator.__init__(other, hass, logging.getLogger(__name__), name="other invented visits", config_entry=second)
    other.config_entry, other.installation_id, second.runtime_data = second, "other", other
    other.async_login = AsyncMock(return_value=True)
    other.get_session_hash = Mock(return_value="other-session")
    other.data = deepcopy(owner.data)
    other.data["detailed_installation"]["installation"]["numinst"] = "other"
    other.composition_root = Mock()
    transport = Mock(spec=ManagementClient)
    other.composition_root.get.return_value = transport
    async def read(context, packet, guard):
        guard()
        return VisitRoster.parse(packet.scope, {"res": "OK", "maintenances": [raw(id="other-private-visit", date="2027-02-11", type="Other invented visit")]})
    transport.visit_request = AsyncMock(side_effect=read)
    assert await async_setup_component(hass, "config", {})
    config_entry_api.async_setup(hass)
    http = await hass_client()
    base = "/api/config/config_entries/flow"
    menu = await (await http.post(base, json={"handler": DOMAIN, "entry_id": second.entry_id})).json()
    resource = base + "/" + menu["flow_id"]
    await http.post(resource, json={"next_step_id": "visits"})
    form = await (await http.post(resource, json={"next_step_id": "visits_read"})).json()
    other_scope = hass.config_entries.flow._progress[form["flow_id"]]._visits_flow._dialogue.scope
    with pytest.raises(ManagementError): owner.require_visit_scope(other_scope)
    with pytest.raises(ManagementError): other.require_visit_scope(owned)
    result = await (await http.post(resource, json={"visit_ref": "0"})).json()
    assert "Other invented visit" in result["description_placeholders"]["details"]
    assert "other-private-visit" not in repr(result)
    assert transport.visit_request.await_args.args[0].installation_id == "other"
    assert transport.visit_request.await_count == client.visit_request.await_count == 1
    owner.require_visit_scope(owned)
    assert (await http.delete(resource)).status == 200
    assert (await hass.config_entries.flow.async_configure(native["flow_id"], {"visit_ref": "0"}))["step_id"] == "visits_view"
    await hass.config_entries.flow.async_configure(native["flow_id"], {"visit_action": "close"})
