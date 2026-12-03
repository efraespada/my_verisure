"""Private codewords use the same authenticated client, pacing and scope guard.

Generated with ha-integration@aurora-smart-home v1.1.0
https://github.com/tonylofgren/aurora-smart-home
"""

from copy import deepcopy
import json
import re
from time import monotonic
from unittest.mock import Mock

import pytest

from custom_components.my_verisure.core.api import management_client
from custom_components.my_verisure.core.api.management_client import ManagementClient
from custom_components.my_verisure.core.application.exceptions import MyVerisureAuthenticationError
from custom_components.my_verisure.core.application.management import ManagementContext, ManagementError
from custom_components.my_verisure.core.application.protected_codewords import (
    CodewordEdit, CodewordRequest, CodewordsScope, CodewordsSnapshot, CodewordVerification,
    CodewordWriteAccepted,
)
from custom_components.my_verisure.core.application.protected_codewords_port import CodewordsRepository
from custom_components.my_verisure.core.application.management import ManagementRepository
from custom_components.my_verisure.core.dependency_injection.composition_root import build_my_verisure_composition_root


def words():return {"securitas":"ALPHA","customer":"BRAVO","coercion":"CHARLIE","wordsKO":""}


@pytest.fixture
def private_wire(monkeypatch):
    calls=[];replies=[];state={"valid":True}
    context=ManagementContext("installation-a","SDVFAST","caps",{"404":{}})
    manager=Mock(hash_token="session-a",get_current_session_data=Mock(return_value={"user":"owner"}))
    client=ManagementClient(manager)
    monkeypatch.setattr(management_client,"_POLL_SECONDS",0)
    lease=CodewordsScope.open(context,"session-a",now=monotonic(),generation=0)
    def guard():
        if not state["valid"]:raise ManagementError("Unavailable")
        lease.require(context,manager.hash_token,now=monotonic(),generation=0)
    async def execute(document,variables,headers):
        root=re.match(r'(?:query|mutation) (\w+)\(',document)[1]
        calls.append((root,deepcopy(variables),deepcopy(headers)))
        result=replies.pop(0)
        if callable(result):result=result()
        if isinstance(result,BaseException):raise result
        return {"data":{root:result}}
    monkeypatch.setattr(client,"_execute_query_direct",execute)
    return client,context,lease,guard,calls,replies,manager,state


async def test_private_read_and_accepted_write_use_fixed_fields_and_the_current_headers(private_wire):
    client,context,lease,guard,calls,replies,_,_=private_wire
    replies.append(words());req=CodewordRequest(lease,"read")
    original=await client.codeword_request(context,req,guard)
    assert original.values()["customer"]=="BRAVO"
    edit=CodewordEdit.prepare(original,"customer","DELTA");req=CodewordRequest(lease,"write",edit,original)
    replies.append({"res":"OK"});result=await client.codeword_request(context,req,guard)
    assert isinstance(result,CodewordWriteAccepted) and len(calls)==2
    assert calls[0][0:2]==("xSCodeWords",{"numinst":"installation-a"})
    assert calls[1][0:2]==("xSUpdateCodeWords",{"numinst":"installation-a","input":{"customer":"DELTA"}})
    assert all(row[2]["panel"]=="SDVFAST" and row[2]["x-capabilities"]=="caps" for row in calls)


async def test_private_sms_and_code_use_the_acknowledged_request_once(private_wire):
    client,context,lease,guard,calls,replies,_,_=private_wire;req=CodewordRequest(lease,"read")
    verification=CodewordVerification.open(req,{"auth-type":"otp","auth-code":"10001","auth-otp-hash":"synthetic-hash","auth-phones":[{"id":7,"phone":"******001"}]},now=monotonic())
    replies.extend([{"res":"OK"},words()])
    await client.codeword_send_sms(context,req,verification,"0",guard)
    result=await client.codeword_verify(context,req,verification,"012345",guard)
    assert isinstance(result,CodewordsSnapshot) and len(calls)==2
    assert calls[0][:2]==("xSSendOtp",{"recordId":7,"otpHash":"synthetic-hash"})
    assert json.loads(calls[1][2]["Security"])["token"]=="012345"
    with pytest.raises(ManagementError):await client.codeword_verify(context,req,verification,"012345",guard)
    assert len(calls)==2


@pytest.mark.parametrize("when",["before","after_pacing","after_reply"])
async def test_authority_loss_is_checked_at_the_actual_transport_boundary(private_wire,monkeypatch,when):
    client,context,lease,guard,calls,replies,_,state=private_wire;req=CodewordRequest(lease,"read")
    if when=="before":state["valid"]=False
    if when=="after_pacing":
        client._next_management_request=monotonic()+1
        async def pause(_):state["valid"]=False
        monkeypatch.setattr(management_client.asyncio,"sleep",pause)
    if when=="after_reply":
        def result():state["valid"]=False;return words()
        replies.append(result)
    with pytest.raises(ManagementError):await client.codeword_request(context,req,guard)
    assert len(calls)==(1 if when=="after_reply" else 0)


async def test_changed_session_and_timeout_do_not_publish_or_replay(private_wire,monkeypatch):
    client,context,lease,guard,calls,replies,manager,_=private_wire;req=CodewordRequest(lease,"read")
    def changed():manager.hash_token="session-b";return words()
    replies.append(changed)
    with pytest.raises(MyVerisureAuthenticationError):await client.codeword_request(context,req,lambda:None)
    assert len(calls)==1
    manager.hash_token="session-a";replies.append(TimeoutError("PRIVATE"))
    with pytest.raises(ManagementError) as error:await client.codeword_request(context,req,guard)
    assert "PRIVATE" not in str(error.value) and len(calls)==2


async def test_missing_session_and_actual_operation_timeout_end_without_retry(private_wire,monkeypatch):
    import asyncio
    client,context,lease,guard,calls,_,manager,_=private_wire;req=CodewordRequest(lease,"read")
    manager.hash_token=None
    with pytest.raises(MyVerisureAuthenticationError):await client.codeword_request(context,req,lambda:None)
    assert calls==[]
    manager.hash_token="session-a";monkeypatch.setattr(management_client,"_OPERATION_SECONDS",0.01)
    count=[]
    async def stalled(*args):
        count.append(True);await asyncio.Event().wait()
    monkeypatch.setattr(client,"_execute_query_direct",stalled)
    with pytest.raises(ManagementError):await client.codeword_request(context,req,guard)
    assert count==[True]


def test_private_port_resolves_to_the_existing_paced_management_instance(tmp_path):
    first=build_my_verisure_composition_root(project_root=tmp_path/"first")
    second=build_my_verisure_composition_root(project_root=tmp_path/"second")
    assert first.get(CodewordsRepository) is first.get(ManagementRepository)
    assert first.get(CodewordsRepository) is not second.get(CodewordsRepository)
