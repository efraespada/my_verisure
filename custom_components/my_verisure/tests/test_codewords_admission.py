"""Private credential calls use current HA scope and never publish their words.

Generated with ha-integration@aurora-smart-home v1.1.0
https://github.com/tonylofgren/aurora-smart-home
"""

# Imported shared pytest fixtures are intentionally shadowed by test arguments.
# flake8: noqa: F811

import asyncio
from copy import deepcopy
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from homeassistant.config_entries import ConfigEntryState

from custom_components.my_verisure.core.application.management import ManagementError
from custom_components.my_verisure.core.application.codewords_dialogue import CodewordsDialogue
from custom_components.my_verisure.core.application.exceptions import MyVerisureError, MyVerisureAuthenticationError
from custom_components.my_verisure.core.application.protected_codewords import (
    CodewordEdit, CodewordRequest, CodewordsSnapshot, CodewordVerification, CodewordWriteAccepted,
)
from custom_components.my_verisure.core.application.protected_codewords_port import CodewordsRepository
from custom_components.my_verisure.diagnostics import async_get_config_entry_diagnostics
from custom_components.my_verisure.management_websocket import management_catalog
from custom_components.my_verisure.tests.test_management_services import installation  # noqa: F401


def grant(coordinator):
    coordinator.data["detailed_installation"]["installation"]["services"].append({"id_service":"404","active":True,"visible":True})


def words():return CodewordsSnapshot.parse({"securitas":"ALPHA","customer":"BRAVO","coercion":"CHARLIE","wordsKO":""})


async def test_opening_scope_and_catalog_are_local_and_private_reply_stays_out_of_public_data(hass,installation):
    entry,_,coordinator,client=installation;grant(coordinator)
    before=deepcopy(dict(entry.data)),deepcopy(dict(entry.options)),deepcopy(coordinator.data)
    scope=coordinator.open_codewords_scope();req=CodewordRequest(scope,"read")
    assert "codewords" in management_catalog(hass,entry.entry_id)["selected"]["private_actions"]
    assert not any("codeword" in x for x in management_catalog(hass,entry.entry_id)["selected"]["actions"])
    client.codeword_request.assert_not_awaited()
    client.codeword_request.return_value=words()
    result=await coordinator.async_codeword_call(req)
    assert result.values()["customer"]=="BRAVO"
    assert coordinator.composition_root.get.call_args.args==(CodewordsRepository,)
    assert "BRAVO" not in repr(management_catalog(hass,entry.entry_id))
    assert "BRAVO" not in repr(hass.states.async_all())
    assert "BRAVO" not in repr(await async_get_config_entry_diagnostics(hass,entry))
    assert (entry.data,entry.options,coordinator.data)==before
    coordinator.release_codewords_scope(scope)
    with pytest.raises(ManagementError):coordinator.require_codewords_scope(scope)


@pytest.mark.parametrize("loss",["management","role","service","stale","panel","caps","installation","runtime","state","domain","closing"])
async def test_every_current_scope_boundary_denies_before_provider_access(hass,installation,loss):
    entry,_,coordinator,client=installation;grant(coordinator)
    scope=coordinator.open_codewords_scope();req=CodewordRequest(scope,"read")
    detail=coordinator.data["detailed_installation"]["installation"]
    if loss=="management":hass.config_entries.async_update_entry(entry,options={"management_enabled":False})
    elif loss=="role":detail["role"]="USER"
    elif loss=="service":detail["services"]=[]
    elif loss=="stale":coordinator.last_update_success=False
    elif loss=="panel":detail["panel"]="OTHER"
    elif loss=="caps":detail["capabilities"]=""
    elif loss=="installation":coordinator.installation_id="other"
    elif loss=="runtime":entry.runtime_data=None
    elif loss=="state":entry._async_set_state(hass,ConfigEntryState.NOT_LOADED,None)
    elif loss=="domain":coordinator.config_entry=SimpleNamespace(domain="other",entry_id=entry.entry_id)
    else:coordinator._closing=True
    with pytest.raises(MyVerisureError):await coordinator.async_codeword_call(req)
    client.codeword_request.assert_not_awaited()


@pytest.mark.parametrize("loss",["session","role","permission","closing"])
async def test_late_private_result_is_not_delivered_after_authority_loss(hass,installation,loss):
    _,_,coordinator,client=installation;grant(coordinator);req=CodewordRequest(coordinator.open_codewords_scope(),"read")
    async def execute(*args):
        detail=coordinator.data["detailed_installation"]["installation"]
        if loss=="session":coordinator.get_session_hash.return_value="other"
        elif loss=="role":detail["role"]="USER"
        elif loss=="permission":detail["services"]=[]
        else:coordinator._closing=True
        return words()
    client.codeword_request.side_effect=execute
    with pytest.raises(ManagementError):await coordinator.async_codeword_call(req)


async def test_write_reservation_keeps_its_dialogue_and_revokes_old_foreign_form(hass,installation):
    _,_,coordinator,client=installation;grant(coordinator)
    own=coordinator.open_codewords_scope();other=coordinator.open_codewords_scope()
    original=words();edit=CodewordEdit.prepare(original,"customer","DELTA");req=CodewordRequest(own,"write",edit,original)
    client.codeword_request.return_value=CodewordWriteAccepted()
    await coordinator.async_codeword_call(req)
    assert coordinator.codewords_form_generation()==1
    coordinator.require_codewords_scope(own)
    with pytest.raises(ManagementError):coordinator.require_codewords_scope(other)
    assert client.codeword_request.await_count==1
    coordinator.release_codewords_scope(own)
    with pytest.raises(ManagementError):coordinator.require_codewords_scope(own)


async def test_sms_steps_route_to_the_same_private_port_without_public_services(hass,installation):
    _,_,coordinator,client=installation;grant(coordinator)
    req=CodewordRequest(coordinator.open_codewords_scope(),"read")
    verify=CodewordVerification.open(req,{"auth-type":"otp","auth-code":"10001","auth-otp-hash":"synthetic-hash","auth-phones":[{"id":1,"phone":"******001"}]},now=hass.loop.time())
    client.codeword_verify.return_value=words()
    await coordinator.async_codeword_call(req,step="send",verification=verify,value="0")
    await coordinator.async_codeword_call(req,step="verify",verification=verify,value="012345")
    assert client.codeword_send_sms.await_args.args[1:4]==(req,verify,"0")
    assert client.codeword_verify.await_args.args[1:4]==(req,verify,"012345")
    assert not hass.services.has_service("my_verisure","codeword_request")


@pytest.mark.parametrize("reply",[None,{},True,CodewordWriteAccepted()])
async def test_private_ha_delivery_rejects_an_invalid_or_wrong_phase_reply(hass,installation,reply):
    _,_,coordinator,client=installation;grant(coordinator)
    req=CodewordRequest(coordinator.open_codewords_scope(),"read")
    client.codeword_request.return_value=reply
    with pytest.raises(ManagementError):await coordinator.async_codeword_call(req)


async def test_invalid_steps_busy_duplicate_cancel_and_login_denial_end_without_a_second_request(hass,installation):
    _,_,coordinator,client=installation;grant(coordinator);req=CodewordRequest(coordinator.open_codewords_scope(),"read")
    for args in [(None,{}),(req,{"step":"other"}),(req,{"step":"send"}),(req,{"step":"verify"})]:
        with pytest.raises(ManagementError):await coordinator.async_codeword_call(args[0],**args[1])
    client.codeword_request.assert_not_awaited()
    coordinator.async_login.return_value=False
    with pytest.raises(MyVerisureAuthenticationError):await coordinator.async_codeword_call(req)
    coordinator.async_login.return_value=True
    entered=asyncio.Event();resume=asyncio.Event()
    async def execute(*args):entered.set();await resume.wait();return words()
    client.codeword_request=AsyncMock(side_effect=execute)
    task=asyncio.create_task(coordinator.async_codeword_call(req))
    try:
        await asyncio.wait_for(entered.wait(),5)
        with pytest.raises(ManagementError):await coordinator.async_codeword_call(req)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):await task
        assert not coordinator._get_operation_state().lock.locked()
    finally:
        resume.set()
        if not task.done():task.cancel();await asyncio.gather(task,return_exceptions=True)


async def test_dialogue_holds_the_shared_operation_lock_across_preflight_write_and_readback(hass,installation):
    _,_,coordinator,client=installation;grant(coordinator)
    dialogue=CodewordsDialogue(coordinator.open_codewords_scope(),"change")
    replies=[words(),words(),CodewordWriteAccepted(),CodewordsSnapshot.parse({"securitas":"ALPHA","customer":"DELTA","coercion":"CHARLIE","wordsKO":""})]
    calls=[]
    async def execute(context,packet,guard):
        guard();assert coordinator._get_operation_state().lock.locked()
        calls.append(packet.phase);await asyncio.sleep(0);guard();return replies.pop(0)
    client.codeword_request.side_effect=execute
    await coordinator.async_codewords_dialogue(dialogue,"read")
    await coordinator.async_codewords_dialogue(dialogue,"change",{"kind":"customer","word":"DELTA"})
    assert calls==["read","preflight","write","readback"] and dialogue.state=="confirmed"
    assert coordinator.async_login.await_count==2 and coordinator.codewords_form_generation()==1
    assert not coordinator._get_operation_state().lock.locked()


async def test_dialogue_cancellation_during_a_provider_wait_prevents_late_private_publication(hass,installation):
    _,_,coordinator,client=installation;grant(coordinator)
    dialogue=CodewordsDialogue(coordinator.open_codewords_scope(),"read");entered=asyncio.Event();resume=asyncio.Event()
    async def execute(context,packet,guard):entered.set();await resume.wait();guard();return words()
    client.codeword_request.side_effect=execute
    task=asyncio.create_task(coordinator.async_codewords_dialogue(dialogue,"read"))
    try:
        await asyncio.wait_for(entered.wait(),5)
        with pytest.raises(ManagementError):await coordinator.async_codewords_dialogue(dialogue,"read")
        dialogue.close();coordinator.release_codewords_scope(dialogue.scope);resume.set()
        with pytest.raises(ManagementError):await task
        assert dialogue.snapshot is None and not coordinator._get_operation_state().lock.locked()
    finally:
        resume.set()
        if not task.done():task.cancel();await asyncio.gather(task,return_exceptions=True)
