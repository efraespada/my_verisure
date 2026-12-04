"""Fixed private wire contracts, invented SMS and no accepted-write/readback conflation.

Generated with ha-integration@aurora-smart-home v1.1.0
https://github.com/tonylofgren/aurora-smart-home
"""

import asyncio
from copy import deepcopy
import json
from unittest.mock import Mock

import pytest

from custom_components.my_verisure.core.api import management_queries as q
from custom_components.my_verisure.core.api.protected_codewords_client import ProtectedCodewordsClient
from custom_components.my_verisure.core.application.exceptions import MyVerisureAuthenticationError, MyVerisureServiceBlockedError
from custom_components.my_verisure.core.application.management import ManagementContext, ManagementError
from custom_components.my_verisure.core.application.protected_codewords import (
    CodewordEdit, CodewordRequest, CodewordsScope, CodewordsSnapshot,
    CodewordVerification, CodewordVerificationRequired, CodewordWriteAccepted,
)


def words():
    return {"securitas":"ALPHA","customer":"BRAVO","coercion":"CHARLIE","wordsKO":""}


def request(phase="read"):
    context=ManagementContext("installation-a","SDVFAST","caps",{"404":{}})
    scope=CodewordsScope.open(context,"session-a",now=10,generation=0)
    original=CodewordsSnapshot.parse(words());edit=CodewordEdit.prepare(original,"customer","DELTA")
    return CodewordRequest(scope,phase,None if phase=="read" else edit,original if phase=="write" else None)


def blocked(req,**changes):
    metadata={"auth-type":"otp","auth-code":"10001","auth-otp-hash":"synthetic-hash",
              "auth-phones":[{"id":7,"phone":"******001"}],**changes}
    return {"data":{req.root:None},"errors":[{"name":"SecurityError","message":"Unauthorized","path":[req.root],"data":metadata}]}


@pytest.fixture
def transport():
    calls=[];replies=[];guard=Mock();clock=[20.0]
    async def wire(query,values,*,security,deadline,guard):
        guard()
        calls.append((query,deepcopy(values),security,deadline))
        value=replies.pop(0)
        if isinstance(value,BaseException):raise value
        return value
    return ProtectedCodewordsClient(wire,lambda:clock[0]),calls,replies,guard,clock


@pytest.mark.parametrize("phase",["read","preflight","readback"])
async def test_fixed_read_returns_a_private_snapshot_without_inventing_res(transport,phase):
    client,calls,replies,guard,_=transport;req=request(phase);replies.append({"data":{req.root:words()}})
    reply=await client.request(req,guard)
    assert isinstance(reply,CodewordsSnapshot) and reply.values()["customer"]=="BRAVO"
    assert len(calls)==1 and calls[0]==(q.CODEWORDS,{},None,310)
    assert "mutation" not in calls[0][0].document and "res" not in q.CODEWORDS.fields
    assert guard.call_count>=2


async def test_write_only_marks_acceptance_and_needs_independent_readback(transport):
    client,calls,replies,guard,_=transport;req=request("write");replies.append({"data":{req.root:{"res":"OK","msg":"PRIVATE"}}})
    result=await client.request(req,guard)
    assert isinstance(result,CodewordWriteAccepted)
    assert not hasattr(result,"confirmed") and len(calls)==1
    assert calls[0][:3]==(q.SET_CODEWORD,{"input":{"customer":"DELTA"}},None)
    assert "operator" not in q.SET_CODEWORD.document and "CodeWordsInput!" in q.SET_CODEWORD.document


@pytest.mark.parametrize("phase",["read","write"])
async def test_eligible_challenge_does_not_send_sms_or_replay_its_request(transport,phase):
    client,calls,replies,guard,_=transport;req=request(phase);replies.append(blocked(req))
    with pytest.raises(CodewordVerificationRequired) as error:await client.request(req,guard)
    assert error.value.verification.choices=={"0":"••••01"} and len(calls)==1
    assert "synthetic-hash" not in str(error.value) and "ALPHA" not in str(error.value)


async def test_sms_delivery_acknowledgement_precedes_one_private_replay(transport):
    client,calls,replies,guard,_=transport;req=request();verification=CodewordVerification.open(req,blocked(req)["errors"][0]["data"],now=20)
    replies.append({"data":{"xSSendOtp":{"res":"OK"}}})
    await client.send_sms(req,verification,"0",guard)
    assert calls==[(q.SEND_KEY_RENAME_SMS,{"recordId":7,"otpHash":"synthetic-hash"},None,310)]
    replies.append({"data":{req.root:words()}})
    result=await client.verify(req,verification,"012345",guard)
    assert result.values()["customer"]=="BRAVO" and len(calls)==2
    assert json.loads(calls[-1][2])=={"type":"otp","token":"012345","otpHash":"synthetic-hash"}
    with pytest.raises(ManagementError):await client.verify(req,verification,"012345",guard)
    assert len(calls)==2 and verification._request is None


@pytest.mark.parametrize("reply",[None,[],{}, {"data":{}}, {"data":{"other":{}}},
    {"data":{"xSCodeWords":None}}, {"data":{"xSCodeWords":[]}},
    {"data":{"xSCodeWords":False}},
    {"errors":[]}, {"data":{"xSCodeWords":words()},"errors":[]},
    {"data":{"xSCodeWords":words(),"other":{}}}, {"data":{"xSCodeWords":{"customer":"BRAVO"}}}])
async def test_malformed_read_never_becomes_an_empty_confirmed_snapshot(transport,reply):
    client,calls,replies,guard,_=transport;replies.append(reply)
    with pytest.raises(ManagementError) as error:await client.request(request(),guard)
    assert "BRAVO" not in str(error.value) and len(calls)==1


@pytest.mark.parametrize("alter",["other_root","multiple","partial_data","not_authorization","unsupported_type","wrong_code","no_metadata","bad_path"])
async def test_only_the_exact_failed_root_can_offer_sms(transport,alter):
    client,calls,replies,guard,_=transport;req=request();reply=blocked(req)
    if alter=="other_root":reply["data"]={"other":None}
    if alter=="multiple":reply["errors"]*=2
    if alter=="partial_data":reply["data"]={req.root:words()}
    if alter=="not_authorization":reply["errors"][0].update(name="Other",message="PRIVATE")
    if alter=="unsupported_type":reply["errors"][0]["data"]["auth-type"]="OTP-BIOMET"
    if alter=="wrong_code":reply["errors"][0]["data"]["auth-code"]="10004"
    if alter=="no_metadata":reply["errors"][0].pop("data")
    if alter=="bad_path":reply["errors"][0]["path"]=["other"]
    replies.append(reply)
    with pytest.raises(ManagementError) as error:await client.request(req,guard)
    assert not isinstance(error.value,CodewordVerificationRequired) and "PRIVATE" not in str(error.value)
    assert len(calls)==1


@pytest.mark.parametrize("res",[None,"WAIT","DENIED",True])
async def test_mutation_non_ok_never_marks_write_acceptance(transport,res):
    client,calls,replies,guard,_=transport;req=request("write");replies.append({"data":{req.root:{"res":res}}})
    with pytest.raises(ManagementError):await client.request(req,guard)
    assert len(calls)==1


@pytest.mark.parametrize("failure",["malformed","denied","transport","cancel","scope","late"])
async def test_sms_failure_consumes_send_and_never_opens_code_input(transport,failure):
    client,calls,replies,guard,clock=transport;req=request();verification=CodewordVerification.open(req,blocked(req)["errors"][0]["data"],now=20)
    reply={"data":{"xSSendOtp":{"res":"OK"}}}
    if failure=="malformed":reply=None
    if failure=="denied":reply={"data":{"xSSendOtp":{"res":"DENIED","msg":"PRIVATE"}}}
    if failure=="transport":reply=RuntimeError("PRIVATE")
    if failure=="cancel":reply=asyncio.CancelledError()
    if failure=="scope":guard.side_effect=ManagementError("Unavailable")
    if failure=="late":
        def late_ack():
            if guard.call_count==3:clock[0]=310
        guard.side_effect=late_ack
    replies.append(reply)
    with pytest.raises((ManagementError,asyncio.CancelledError)):await client.send_sms(req,verification,"0",guard)
    assert verification._request is None
    with pytest.raises(ManagementError):await client.verify(req,verification,"123456",guard)
    assert len(calls)<=1
    if failure=="late":assert len(calls)==1


async def test_repeated_verification_error_never_opens_another_sms_flow(transport):
    client,calls,replies,guard,_=transport;req=request();verification=CodewordVerification.open(req,blocked(req)["errors"][0]["data"],now=20)
    replies.extend([{"data":{"xSSendOtp":{"res":"OK"}}},blocked(req)])
    await client.send_sms(req,verification,"0",guard)
    with pytest.raises(ManagementError) as error:await client.verify(req,verification,"123456",guard)
    assert not isinstance(error.value,CodewordVerificationRequired) and len(calls)==2


@pytest.mark.parametrize("error",[MyVerisureAuthenticationError("Session changed"),MyVerisureServiceBlockedError("Paused"),asyncio.CancelledError(),RuntimeError("PRIVATE")])
async def test_transport_control_errors_propagate_and_other_errors_are_sanitized(transport,error):
    client,calls,replies,guard,_=transport;replies.append(error)
    expected=ManagementError if isinstance(error,RuntimeError) else type(error)
    with pytest.raises(expected) as result:await client.request(request(),guard)
    assert "PRIVATE" not in str(result.value) and len(calls)==1


async def test_scope_denial_and_expiry_prevent_transport(transport):
    client,calls,_,guard,clock=transport;guard.side_effect=ManagementError("Unavailable")
    with pytest.raises(ManagementError):await client.request(request(),guard)
    assert calls==[]
    guard.side_effect=None;clock[0]=310
    with pytest.raises(ManagementError):await client.request(request(),guard)
    assert calls==[]
