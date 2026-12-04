"""Private native codeword forms share actual HA admission and request phases.

Generated with ha-integration@aurora-smart-home v1.1.0
https://github.com/tonylofgren/aurora-smart-home
"""

# flake8: noqa: F811

import asyncio
from copy import deepcopy
from unittest.mock import Mock

import pytest
from homeassistant.components.config import config_entries as config_entry_api
from homeassistant.setup import async_setup_component

from custom_components.my_verisure.core.application.protected_codewords import (
    CodewordVerification, CodewordVerificationRequired, CodewordWriteAccepted,
)
from custom_components.my_verisure.core.application.management import ManagementError
from custom_components.my_verisure.core.const import DOMAIN
from custom_components.my_verisure.management_websocket import management_catalog
from custom_components.my_verisure.tests.test_codewords_admission import grant, words
from custom_components.my_verisure.tests.test_management_services import installation, admin  # noqa: F401

CHANGE={"word_kind":"customer","word_value":"DELTA","word_repeat":"DELTA","word_confirm":True}


def required(packet,now):
    return CodewordVerificationRequired(CodewordVerification.open(packet,{
        "auth-type":"otp","auth-code":"10001","auth-otp-hash":"synthetic-hash",
        "auth-phones":[{"id":7,"phone":"******001"}],
    },now=now))


async def open_mode(hass,installation,mode,prepare=None):
    entry,_,coordinator,client=installation;grant(coordinator)
    client.codeword_request.return_value=words()
    if prepare is not None:prepare(client)
    result=await hass.config_entries.flow.async_init(DOMAIN,context={"source":"reconfigure","entry_id":entry.entry_id})
    assert result["type"]=="menu" and "codewords" in result["menu_options"]
    result=await hass.config_entries.flow.async_configure(result["flow_id"],{"next_step_id":"codewords"})
    assert result["type"]=="menu" and result["menu_options"]==["codewords_read","codewords_change"]
    client.codeword_request.assert_not_awaited()
    return await hass.config_entries.flow.async_configure(result["flow_id"],{"next_step_id":"codewords_"+mode})


async def test_native_private_read_has_no_public_secret_and_hiding_releases_its_scope(hass,installation,enable_custom_integrations):
    entry,_,coordinator,client=installation;before=deepcopy(dict(entry.data)),deepcopy(dict(entry.options))
    result=await open_mode(hass,installation,"read")
    assert result["step_id"]=="codewords_view" and result["data_schema"]({})=={}
    assert result["description_placeholders"]["customer"]=='"BRAVO"'
    assert "BRAVO" not in repr(management_catalog(hass,entry.entry_id)) and "BRAVO" not in repr(hass.states.async_all())
    assert (entry.data,entry.options)==before
    handler=hass.config_entries.flow._progress[result["flow_id"]];scope=handler._codewords_flow._dialogue.scope
    result=await hass.config_entries.flow.async_configure(result["flow_id"],{})
    assert result["type"]=="abort" and result["reason"]=="codewords_closed"
    with pytest.raises(ManagementError):coordinator.require_codewords_scope(scope)
    assert client.codeword_request.await_count==1


async def test_native_word_edit_uses_password_fields_and_fresh_confirmed_readback(hass,installation,enable_custom_integrations):
    _,_,_,client=installation;result=await open_mode(hass,installation,"change")
    assert result["step_id"]=="codewords_change"
    schema=result["data_schema"].schema
    for field in ("word_value","word_repeat"):
        selector=next(value for key,value in schema.items() if key.schema==field)
        assert selector.config["type"]=="password"
    from custom_components.my_verisure.core.application.protected_codewords import CodewordsSnapshot
    client.codeword_request.side_effect=[words(),CodewordWriteAccepted(),CodewordsSnapshot.parse({"securitas":"ALPHA","customer":"DELTA","coercion":"CHARLIE","wordsKO":""})]
    result=await hass.config_entries.flow.async_configure(result["flow_id"],CHANGE)
    assert result["type"]=="abort" and result["reason"]=="codewords_verified"
    assert client.codeword_request.await_count==4


@pytest.mark.parametrize("value,error",[({**CHANGE,"word_repeat":"OTHER"},"codewords_input_invalid"),
    ({**CHANGE,"word_value":"áá","word_repeat":"áá"},"codewords_input_invalid"),
    ({**CHANGE,"word_confirm":False},"codewords_confirm_required")])
async def test_invalid_input_never_repeats_a_provider_read_or_echoes_the_secret(hass,installation,enable_custom_integrations,value,error):
    _,_,_,client=installation;result=await open_mode(hass,installation,"change")
    result=await hass.config_entries.flow.async_configure(result["flow_id"],value)
    assert error in result["errors"].values() and "DELTA" not in repr(result)
    assert client.codeword_request.await_count==1


@pytest.mark.parametrize("phase",["read","preflight","write","readback"])
async def test_sms_destination_code_and_readback_keep_the_original_request_phase(hass,installation,enable_custom_integrations,phase):
    from custom_components.my_verisure.core.application.protected_codewords import CodewordsSnapshot
    _,_,_,client=installation
    updated=CodewordsSnapshot.parse({"securitas":"ALPHA","customer":"DELTA","coercion":"CHARLIE","wordsKO":""})
    replies=[required] if phase=="read" else [words(),required] if phase=="preflight" else [words(),words(),required] if phase=="write" else [words(),words(),CodewordWriteAccepted(),required]
    async def request(context,packet,guard):
        guard();row=replies.pop(0)
        if row is required:raise required(packet,hass.loop.time())
        return row
    result=await open_mode(hass,installation,"read" if phase=="read" else "change",lambda c:setattr(c.codeword_request,"side_effect",request))
    if phase!="read":result=await hass.config_entries.flow.async_configure(result["flow_id"],CHANGE)
    assert result["step_id"]==f"codewords_{phase}_phone"
    async def send(context,packet,verification,choice,guard):
        verification.start_send(packet,choice,now=hass.loop.time());verification.mark_sent(packet,now=hass.loop.time())
    client.codeword_send_sms.side_effect=send
    result=await hass.config_entries.flow.async_configure(result["flow_id"],{"phone_id":"0"})
    assert result["step_id"]==f"codewords_{phase}_verify"
    if phase=="write":replies.extend([words(),updated])
    if phase=="preflight":replies.extend([CodewordWriteAccepted(),updated])
    async def verify(context,packet,verification,code,guard):
        verification.start_confirmation(packet,code,now=hass.loop.time())
        return CodewordWriteAccepted() if phase=="write" else words() if phase in ("read","preflight") else updated
    client.codeword_verify.side_effect=verify
    result=await hass.config_entries.flow.async_configure(result["flow_id"],{"otp_code":"012345"})
    assert result["step_id"]=="codewords_view" if phase=="read" else result["reason"]=="codewords_verified"
    assert client.codeword_verify.await_args.args[1].phase==phase


@pytest.mark.parametrize("mode",["read","change","cancel","session"])
async def test_real_private_rest_never_publishes_secrets_or_sends_an_ordinary_service(hass,hass_client,installation,enable_custom_integrations,mode,caplog):
    from custom_components.my_verisure.core.application.protected_codewords import CodewordsSnapshot
    entry,_,coordinator,client=installation;grant(coordinator)
    client.codeword_request.return_value=words()
    assert await async_setup_component(hass,"config",{})
    config_entry_api.async_setup(hass);http=await hass_client();base="/api/config/config_entries/flow"
    events=[];unsubscribe=hass.bus.async_listen("call_service",lambda event:events.append(event.data))
    response=await http.post(base,json={"handler":DOMAIN,"entry_id":entry.entry_id});assert response.status==200
    menu=await response.json();resource=base+"/"+menu["flow_id"]
    assert (await http.post(resource,json={"next_step_id":"codewords"})).status==200
    selected="read" if mode=="read" else "change"
    response=await http.post(resource,json={"next_step_id":"codewords_"+selected});form=await response.json()
    if mode=="read":
        assert form["data_schema"]==[] and form["description_placeholders"]["customer"]=='"BRAVO"'
    else:
        assert all(next(x for x in form["data_schema"] if x["name"]==key)["selector"]["text"]["type"]=="password" for key in ("word_value","word_repeat"))
    if mode in ("read","cancel"):
        assert (await http.delete(resource)).status==200
    else:
        if mode=="session":coordinator.get_session_hash.return_value="other"
        else:client.codeword_request.side_effect=[words(),CodewordWriteAccepted(),CodewordsSnapshot.parse({"securitas":"ALPHA","customer":"DELTA","coercion":"CHARLIE","wordsKO":""})]
        response=await http.post(resource,json=CHANGE);result=await response.json()
        assert result["reason"]==("codewords_expired" if mode=="session" else "codewords_verified")
    unsubscribe()
    assert not hass.config_entries.flow.async_progress() and client.codeword_request.await_count==(4 if mode=="change" else 1)
    public=repr(management_catalog(hass,entry.entry_id))+repr(hass.states.async_all())+repr(entry.data)+repr(entry.options)+repr(events)+caplog.text
    assert not any(word in public for word in ("ALPHA","BRAVO","CHARLIE","DELTA"))


async def test_private_rest_denies_an_authenticated_nonadministrator(hass,hass_client,hass_read_only_access_token,installation,enable_custom_integrations):
    entry,_,coordinator,client=installation;grant(coordinator)
    assert await async_setup_component(hass,"config",{})
    assert await async_setup_component(hass,"api",{})
    config_entry_api.async_setup(hass);http=await hass_client(hass_read_only_access_token)
    assert (await http.get("/api/")).status==200
    response=await http.post("/api/config/config_entries/flow",json={"handler":DOMAIN,"entry_id":entry.entry_id})
    assert response.status==401 and not hass.config_entries.flow.async_progress()
    client.codeword_request.assert_not_awaited()


@pytest.mark.parametrize("acknowledged", [False, True])
async def test_real_rest_sms_requires_delivery_ack_before_the_private_code_field(hass,hass_client,installation,enable_custom_integrations,acknowledged):
    entry,_,coordinator,client=installation;grant(coordinator)
    async def request(context,packet,guard):
        raise required(packet,hass.loop.time())
    async def send(context,packet,verification,choice,guard):
        verification.start_send(packet,choice,now=hass.loop.time())
        if acknowledged:verification.mark_sent(packet,now=hass.loop.time())
    client.codeword_request.side_effect=request;client.codeword_send_sms.side_effect=send
    async def verify(context,packet,verification,code,guard):
        verification.start_confirmation(packet,code,now=hass.loop.time());return words()
    client.codeword_verify.side_effect=verify
    assert await async_setup_component(hass,"config",{})
    config_entry_api.async_setup(hass);http=await hass_client();base="/api/config/config_entries/flow"
    first=await (await http.post(base,json={"handler":DOMAIN,"entry_id":entry.entry_id})).json()
    resource=base+"/"+first["flow_id"]
    await http.post(resource,json={"next_step_id":"codewords"})
    phone=await (await http.post(resource,json={"next_step_id":"codewords_read"})).json()
    assert phone["step_id"]=="codewords_read_phone" and "otp_code" not in repr(phone)
    assert phone["data_schema"][0]["selector"]["select"]["options"]==[{"value":"0","label":"••••01"}]
    result=await (await http.post(resource,json={"phone_id":"0"})).json()
    if acknowledged:
        assert result["step_id"]=="codewords_read_verify"
        assert result["data_schema"][0]["selector"]["text"]["type"]=="password"
        result=await (await http.post(resource,json={"otp_code":"012345"})).json()
        assert result["step_id"]=="codewords_view"
        assert (await http.delete(resource)).status==200
    else:
        assert result["type"]=="abort" and result["reason"]=="codewords_unconfirmed"
        client.codeword_verify.assert_not_awaited()
    assert client.codeword_send_sms.await_count==1 and not hass.config_entries.flow.async_progress()


async def test_native_and_rest_installations_keep_independent_words_authority_and_transport(hass,hass_client,installation,enable_custom_integrations):
    import logging
    from unittest.mock import AsyncMock
    from homeassistant.config_entries import ConfigEntryState
    from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
    from pytest_homeassistant.common import MockConfigEntry
    from custom_components.my_verisure.coordinator import MyVerisureDataUpdateCoordinator
    from custom_components.my_verisure.core.api.management_client import ManagementClient
    from custom_components.my_verisure.core.application.protected_codewords import CodewordsSnapshot
    first,_,owner,client=installation
    native=await open_mode(hass,installation,"read")
    original=hass.config_entries.flow._progress[native["flow_id"]]._codewords_flow._dialogue.scope
    second=MockConfigEntry(domain=DOMAIN,state=ConfigEntryState.LOADED,data={"installation_id":"other"},options={"management_enabled":True})
    second.add_to_hass(hass)
    other=object.__new__(MyVerisureDataUpdateCoordinator)
    DataUpdateCoordinator.__init__(other,hass,logging.getLogger(__name__),name="other words",config_entry=second)
    other.config_entry=second;other.installation_id="other";second.runtime_data=other
    other.async_login=AsyncMock(return_value=True);other.get_session_hash=Mock(return_value="other-session")
    other._async_ensure_installation_context=AsyncMock(return_value=("SDVFAST","permissions"))
    other.data=deepcopy(owner.data);other.data["detailed_installation"]["installation"]["numinst"]="other"
    other.composition_root=Mock();transport=Mock(spec=ManagementClient);other.composition_root.get.return_value=transport
    different=CodewordsSnapshot.parse({"securitas":"ECHO","customer":"FOXTROT","coercion":"GOLF","wordsKO":""})
    transport.codeword_request.side_effect=[different,different,CodewordWriteAccepted(),CodewordsSnapshot.parse({"securitas":"ECHO","customer":"DELTA","coercion":"GOLF","wordsKO":""})]
    assert await async_setup_component(hass,"config",{})
    config_entry_api.async_setup(hass);http=await hass_client();base="/api/config/config_entries/flow"
    menu=await (await http.post(base,json={"handler":DOMAIN,"entry_id":second.entry_id})).json()
    resource=base+"/"+menu["flow_id"]
    await http.post(resource,json={"next_step_id":"codewords"})
    form=await (await http.post(resource,json={"next_step_id":"codewords_change"})).json()
    scope=hass.config_entries.flow._progress[form["flow_id"]]._codewords_flow._dialogue.scope
    with pytest.raises(ManagementError):owner.require_codewords_scope(scope)
    with pytest.raises(ManagementError):other.require_codewords_scope(original)
    final=await (await http.post(resource,json=CHANGE)).json()
    assert final["reason"]=="codewords_verified" and transport.codeword_request.await_count==4
    owner.require_codewords_scope(original)
    assert client.codeword_request.await_count==1 and first.runtime_data is owner and second.runtime_data is other
    assert all(call.args[0].installation_id=="other" for call in transport.codeword_request.await_args_list)
    assert native["description_placeholders"]["customer"]=='"BRAVO"'
    assert (await hass.config_entries.flow.async_configure(native["flow_id"],{}))["reason"]=="codewords_closed"
    assert not hass.config_entries.flow.async_progress()


@pytest.mark.parametrize("event",["expiry","unload","cancel_before_unload"])
async def test_native_lifetime_releases_private_material_without_skipping_other_entry_listeners(hass,installation,enable_custom_integrations,event):
    from homeassistant.config_entries import ConfigEntryState
    entry,_,coordinator,_=installation;form=await open_mode(hass,installation,"read")
    native=hass.config_entries.flow._progress[form["flow_id"]];helper=native._codewords_flow
    dialogue=helper._dialogue;timer=helper._timer;other=Mock();unsubscribe=entry.async_on_state_change(other)
    if event=="expiry":helper._expire()
    else:
        entry._async_set_state(hass,ConfigEntryState.UNLOAD_IN_PROGRESS,None)
        if event=="cancel_before_unload":hass.config_entries.flow.async_abort(form["flow_id"])
        await hass.async_block_till_done();other.assert_called_once()
    assert dialogue.snapshot is None and helper._dialogue is None and timer.cancelled()
    assert helper._unsubscribe is None and helper._close_handle is None and not hass.config_entries.flow.async_progress()
    with pytest.raises(ManagementError):coordinator.require_codewords_scope(dialogue.scope)
    native._expire_codewords_flow();unsubscribe()


async def test_nested_sms_restores_the_original_write_code_step_without_retaining_its_input(hass,installation,enable_custom_integrations):
    from custom_components.my_verisure.core.application.protected_codewords import CodewordsSnapshot
    _,_,_,client=installation
    replies=[words(),words(),required,required,CodewordsSnapshot.parse({"securitas":"ALPHA","customer":"DELTA","coercion":"CHARLIE","wordsKO":""})]
    async def request(context,packet,guard):
        row=replies.pop(0)
        if row is required:raise required(packet,hass.loop.time())
        return row
    form=await open_mode(hass,installation,"change",lambda c:setattr(c.codeword_request,"side_effect",request))
    form=await hass.config_entries.flow.async_configure(form["flow_id"],CHANGE)
    async def send(context,packet,verification,choice,guard):
        verification.start_send(packet,choice,now=hass.loop.time());verification.mark_sent(packet,now=hass.loop.time())
    async def verify(context,packet,verification,code,guard):
        assert code==("012345" if packet.phase=="write" else "123456")
        verification.start_confirmation(packet,code,now=hass.loop.time())
        return CodewordWriteAccepted() if packet.phase=="write" else words()
    client.codeword_send_sms.side_effect=send;client.codeword_verify.side_effect=verify
    flow=form["flow_id"]
    await hass.config_entries.flow.async_configure(flow,{"phone_id":"0"})
    query=await hass.config_entries.flow.async_configure(flow,{"otp_code":"012345"})
    assert query["step_id"]=="codewords_preflight_phone" and "012345" not in repr(query)
    await hass.config_entries.flow.async_configure(flow,{"phone_id":"0"})
    resumed=await hass.config_entries.flow.async_configure(flow,{"otp_code":"123456"})
    assert resumed["step_id"]=="codewords_write_resume" and "123456" not in repr(resumed)
    final=await hass.config_entries.flow.async_configure(flow,{"otp_code":"012345"})
    assert final["reason"]=="codewords_verified" and client.codeword_send_sms.await_count==2


@pytest.mark.parametrize("accepted",[False,True])
async def test_provider_pause_keeps_accepted_and_unconfirmed_outcomes_distinct(hass,installation,enable_custom_integrations,accepted):
    from custom_components.my_verisure.core.application.exceptions import MyVerisureServiceBlockedError
    _,_,_,client=installation;form=await open_mode(hass,installation,"change")
    client.codeword_request.side_effect=[words(),CodewordWriteAccepted(),MyVerisureServiceBlockedError("Paused")] if accepted else [MyVerisureServiceBlockedError("Paused")]
    result=await hass.config_entries.flow.async_configure(form["flow_id"],CHANGE)
    assert result["reason"]==("codewords_paused_after_write" if accepted else "codewords_paused")


@pytest.fixture
def private_words(hass,installation):
    from custom_components.my_verisure.codewords_config_flow import CodewordsConfigFlow
    _,_,coordinator,client=installation;grant(coordinator);client.codeword_request.return_value=words();owned=[]
    def create():
        value=CodewordsConfigFlow(hass,coordinator,lambda **kw:{"type":"form",**kw},lambda **kw:{"type":"abort",**kw},Mock())
        owned.append(value);return value
    yield create,coordinator,client
    for item in owned:item.close()


async def test_private_adapter_defends_empty_foreign_closed_and_wrong_phase_forms(private_words):
    create,coordinator,client=private_words
    for command,value,mode in [("change",CHANGE,"change"),("verify",None,None)]:
        helper=create();assert (await helper.async_step(coordinator,command,value,mode=mode))["reason"]=="codewords_expired"
    helper=create();assert helper._render()["reason"]=="codewords_expired"
    helper=create();await helper.async_step(coordinator,"read",None,mode="read")
    assert (await helper.async_step(coordinator,"view",None))["step_id"]=="codewords_view"
    assert (await helper.async_step(object(),"view",{}))["reason"]=="codewords_expired"
    assert (await helper.async_step(coordinator,"view",{}))["reason"]=="codewords_expired"
    helper=create();await helper.async_step(coordinator,"change",None,mode="change")
    assert (await helper.async_step(coordinator,"view",{}))["reason"]=="codewords_expired"
    helper=create();await helper.async_step(coordinator,"read",None,mode="read")
    assert (await helper.async_step(coordinator,"change",CHANGE))["reason"]=="codewords_expired"


async def test_private_adapter_schema_failures_do_not_keep_submitted_words_or_codes(private_words,hass):
    create,coordinator,client=private_words;helper=create()
    await helper.async_step(coordinator,"change",None,mode="change")
    for value in ([],{}, {**CHANGE,"extra":"PRIVATE"}):
        result=await helper.async_step(coordinator,"change",value)
        assert result["errors"]=={"base":"codewords_input_invalid"} and "PRIVATE" not in repr(result)
    helper.close();helper=create()
    async def blocked(context,packet,guard):raise required(packet,hass.loop.time())
    client.codeword_request.side_effect=blocked
    await helper.async_step(coordinator,"read",None,mode="read")
    for value in ({},{"phone_id":[]},{"phone_id":"other"}):
        assert (await helper.async_step(coordinator,"send",value))["errors"]
    async def send(context,packet,verification,choice,guard):
        verification.start_send(packet,choice,now=hass.loop.time());verification.mark_sent(packet,now=hass.loop.time())
    client.codeword_send_sms.side_effect=send
    await helper.async_step(coordinator,"send",{"phone_id":"0"})
    assert (await helper.async_step(coordinator,"verify",None))["step_id"]=="codewords_read_verify"
    for value in ({},{"otp_code":True},{"otp_code":"１２３４５６"}):
        assert (await helper.async_step(coordinator,"verify",value))["errors"]
    client.codeword_verify.assert_not_awaited()


@pytest.mark.parametrize("outcome",["conflict","accepted","error","invalid_state"])
async def test_private_adapter_sanitizes_failed_dialogues_and_drops_their_material(private_words,outcome):
    from custom_components.my_verisure.core.application.protected_codewords import CodewordsSnapshot
    create,coordinator,client=private_words;helper=create()
    await helper.async_step(coordinator,"change",None,mode="change")
    if outcome=="invalid_state":
        helper._dialogue.state="invalid"
        assert helper._render()["reason"]=="codewords_unconfirmed";return
    if outcome=="conflict":client.codeword_request.side_effect=[CodewordsSnapshot.parse({"securitas":"OTHER","customer":"BRAVO","coercion":"CHARLIE","wordsKO":""})]
    elif outcome=="accepted":client.codeword_request.side_effect=[words(),CodewordWriteAccepted(),words()]
    else:client.codeword_request.side_effect=RuntimeError("PRIVATE")
    result=await helper.async_step(coordinator,"change",CHANGE)
    assert result["reason"]=={"conflict":"codewords_conflict","accepted":"codewords_readback_unconfirmed","error":"codewords_unconfirmed"}[outcome]
    assert "PRIVATE" not in repr(result) and helper._dialogue is None


@pytest.mark.parametrize("stop",["cancel","close","ended_adapter"])
async def test_private_adapter_does_not_adopt_late_results_after_close_or_cancellation(private_words,stop):
    from unittest.mock import AsyncMock
    create,coordinator,client=private_words;helper=create()
    if stop=="ended_adapter":
        coordinator.async_codewords_dialogue=AsyncMock(side_effect=lambda *args:helper.close())
        assert (await helper.async_step(coordinator,"read",None,mode="read"))["reason"]=="codewords_expired";return
    entered=asyncio.Event();resume=asyncio.Event()
    async def stalled(*args):entered.set();await resume.wait();return words()
    client.codeword_request.side_effect=stalled
    task=asyncio.create_task(helper.async_step(coordinator,"read",None,mode="read"))
    try:
        await asyncio.wait_for(entered.wait(),5)
        with pytest.raises(ManagementError):await helper.async_step(coordinator,"read",None,mode="read")
        if stop=="cancel":
            task.cancel()
            with pytest.raises(asyncio.CancelledError):await task
        else:
            helper.close();resume.set();assert (await task)["reason"]=="codewords_expired"
        assert helper._dialogue is None
    finally:
        resume.set()
        if not task.done():task.cancel();await asyncio.gather(task,return_exceptions=True)


async def test_private_legacy_words_are_quoted_escaped_and_preserve_missing_or_empty(private_words):
    from custom_components.my_verisure.core.application.protected_codewords import CodewordsSnapshot
    create,coordinator,client=private_words;client.codeword_request.return_value=CodewordsSnapshot.parse({"securitas":"https://example.invalid/<literal>","customer":"","coercion":None,"wordsKO":None})
    result=await create().async_step(coordinator,"read",None,mode="read")
    values=result["description_placeholders"]
    assert values["customer"]=='""' and values["coercion"]=="—"
    assert "https://" not in values["securitas"] and "<literal>" not in values["securitas"]
