"""Private dialogue preserves phase, scope and accepted-write-only readback.

Generated with ha-integration@aurora-smart-home v1.1.0
https://github.com/tonylofgren/aurora-smart-home
"""

import asyncio
from unittest.mock import AsyncMock

import pytest

from custom_components.my_verisure.core.application.codewords_dialogue import CodewordsDialogue
from custom_components.my_verisure.core.application.management import ManagementContext, ManagementError
from custom_components.my_verisure.core.application.protected_codewords import (
    CodewordRequest, CodewordsScope, CodewordsSnapshot, CodewordVerification, CodewordVerificationRequired, CodewordWriteAccepted,
)


def words(**values):
    return CodewordsSnapshot.parse({"securitas":"ALPHA","customer":"BRAVO","coercion":"CHARLIE","wordsKO":"",**values})


def challenge(packet):
    return CodewordVerificationRequired(CodewordVerification.open(packet,{
        "auth-type":"otp","auth-code":"10001","auth-otp-hash":"synthetic-hash",
        "auth-phones":[{"id":7,"phone":"******001"}],
    },now=20))


@pytest.fixture
def harness():
    context=ManagementContext("installation-a","SDVFAST","caps",{"404":{}})
    lease=CodewordsScope.open(context,"session-a",now=10,generation=0)
    replies=[];calls=[];before=AsyncMock();clock=[20.0];valid=[True]
    class Port:
        async def reply(self,packet):
            value=replies.pop(0)
            if callable(value):value=value(packet)
            if isinstance(value,BaseException):raise value
            return value
        async def codeword_request(self,context,packet,guard):
            guard();calls.append(("request",packet.phase));return await self.reply(packet)
        async def codeword_send_sms(self,context,packet,verification,choice,guard):
            guard();verification.start_send(packet,choice,now=clock[0]);calls.append(("send",packet.phase))
            verification.mark_sent(packet,now=clock[0])
        async def codeword_verify(self,context,packet,verification,code,guard):
            guard();verification.start_confirmation(packet,code,now=clock[0]);calls.append(("verify",packet.phase))
            return await self.reply(packet)
    port=Port()
    async def run(dialogue,command,value=None):
        def guard():
            dialogue.require_live()
            if not valid[0]:raise ManagementError("Scope unavailable")
            lease.require(context,"session-a",now=clock[0],generation=0)
        return await dialogue.execute(command,context,port,guard,before,value)
    return lease,replies,calls,run,before,clock,valid,port


async def test_read_and_complete_edit_keep_secrets_private_and_use_three_distinct_requests(harness):
    lease,replies,calls,run,before,*_=harness;d=CodewordsDialogue(lease,"change")
    replies.append(words());await run(d,"read")
    assert d.state=="view" and d.snapshot.values()["customer"]=="BRAVO"
    replies.extend([words(),CodewordWriteAccepted(),words(customer="DELTA")])
    await run(d,"change",{"kind":"customer","word":"delta"})
    assert d.state=="confirmed" and d.accepted and d.snapshot is None and d.pending is None
    assert calls==[("request","read"),("request","preflight"),("request","write"),("request","readback")]
    before.assert_awaited_once()
    with pytest.raises(ManagementError):await run(d,"change",{"kind":"customer","word":"ECHO"})


async def test_same_value_reconciles_then_skips_write_and_conflict_stops_before_mutation(harness):
    lease,replies,calls,run,before,*_=harness
    d=CodewordsDialogue(lease,"change");replies.extend([words(),words()]);await run(d,"read")
    await run(d,"change",{"kind":"customer","word":"BRAVO"})
    assert d.state=="confirmed" and not d.accepted and len(calls)==2
    before.assert_not_awaited()
    d=CodewordsDialogue(lease,"change");replies.extend([words(),words(securitas="OTHER")]);await run(d,"read")
    with pytest.raises(ManagementError):await run(d,"change",{"kind":"customer","word":"DELTA"})
    assert d.reason=="conflict" and d.state=="unconfirmed" and d.snapshot is None


@pytest.mark.parametrize("phase",["read","preflight","write","readback"])
async def test_each_challenge_replays_only_its_original_phase_and_readback_never_rewrites(harness,phase):
    lease,replies,calls,run,before,*_=harness;d=CodewordsDialogue(lease,"change")
    if phase=="read":
        replies.append(challenge);await run(d,"read")
    else:
        replies.append(words());await run(d,"read")
        replies.extend({"preflight":[challenge],"write":[words(),challenge],"readback":[words(),CodewordWriteAccepted(),challenge]}[phase])
        await run(d,"change",{"kind":"customer","word":"DELTA"})
    assert d.state=="phone" and d.pending.phase==phase
    assert d.verification.choices=={"0":"••••01"}
    await run(d,"send","0");assert d.state=="code"
    if phase=="read":replies.append(words())
    elif phase=="preflight":replies.extend([words(),CodewordWriteAccepted(),words(customer="DELTA")])
    elif phase=="write":replies.extend([words(),CodewordWriteAccepted(),words(customer="DELTA")])
    else:replies.append(words(customer="DELTA"))
    start=len(calls);await run(d,"verify","012345")
    assert d.state==("view" if phase=="read" else "confirmed")
    assert calls[start][1]==("preflight" if phase=="write" else phase)
    if phase=="readback":assert calls[start:]==[("verify","readback")]
    assert d.verification is None


async def test_nested_preflight_has_its_own_sms_and_discards_the_entered_write_code(harness):
    lease,replies,calls,run,*_=harness;d=CodewordsDialogue(lease,"change")
    replies.extend([words(),words(),challenge]);await run(d,"read");await run(d,"change",{"kind":"customer","word":"DELTA"})
    await run(d,"send","0");old=d.verification;replies.append(challenge)
    await run(d,"verify","012345")
    assert d.state=="phone" and d.pending.phase=="preflight" and d.verification is not old and not d.accepted
    assert not any(op=="verify" for op,_ in calls)
    await run(d,"send","0");replies.append(words())
    await run(d,"verify","123456")
    assert d.state=="code" and d.pending.phase=="write" and d.verification is old and d.previous_write_sms
    replies.extend([CodewordWriteAccepted(),words(customer="DELTA")])
    start=len(calls);await run(d,"verify","012345")
    assert d.state=="confirmed" and d.accepted
    assert calls[start:]==[("verify","write"),("request","readback")]
    assert old._request is None


@pytest.mark.parametrize("reply",[None,{},CodewordWriteAccepted(),words(securitas="OTHER",customer="DELTA")])
async def test_readback_failure_preserves_accepted_outcome_without_replaying_write(harness,reply):
    lease,replies,calls,run,*_=harness;d=CodewordsDialogue(lease,"change")
    replies.extend([words(),words(),CodewordWriteAccepted(),reply]);await run(d,"read")
    with pytest.raises(ManagementError):await run(d,"change",{"kind":"customer","word":"DELTA"})
    assert d.accepted and d.reason=="readback_unconfirmed" and d.snapshot is None
    assert sum(phase=="write" for _,phase in calls)==1


@pytest.mark.parametrize("reply",[None,{},words()])
async def test_wrong_mutation_reply_cannot_become_accepted(harness,reply):
    lease,replies,_,run,*_=harness;d=CodewordsDialogue(lease,"change")
    replies.extend([words(),words(),reply]);await run(d,"read")
    with pytest.raises(ManagementError):await run(d,"change",{"kind":"customer","word":"DELTA"})
    assert not d.accepted and d.reason=="unconfirmed"


async def test_local_input_and_wrong_phase_never_consume_private_authority(harness):
    lease,replies,calls,run,*_=harness
    for mode in (None,"other",[]):
        with pytest.raises(ManagementError):CodewordsDialogue(lease,mode)
    with pytest.raises(ManagementError):CodewordsDialogue(None,"read")
    d=CodewordsDialogue(lease,"change")
    for command,value in [("other",None),("change",{}),("send","0"),("verify","012345")]:
        with pytest.raises(ManagementError):await run(d,command,value)
    assert calls==[]
    replies.append(words());await run(d,"read")
    for value in (None,{},[],{"kind":"customer","word":"A"},{"kind":"customer","word":"DELTA","extra":True}):
        with pytest.raises(ManagementError):await run(d,"change",value)
    assert d.state=="view" and len(calls)==1
    d.close();assert d.snapshot is None and d.pending is None
    with pytest.raises(ManagementError):d.require_live()
    d=CodewordsDialogue(lease,"read");replies.append(words());await run(d,"read")
    with pytest.raises(ManagementError):await run(d,"change",{"kind":"customer","word":"DELTA"})


async def test_invalid_phone_and_code_keep_the_acknowledged_step_without_more_io(harness):
    lease,replies,calls,run,*_=harness;d=CodewordsDialogue(lease,"read");replies.append(challenge);await run(d,"read")
    with pytest.raises(ManagementError):await run(d,"send","8")
    assert d.state=="phone" and len(calls)==1
    await run(d,"send","0")
    for code in (None,True,"１２３４５６","12345"):
        with pytest.raises(ManagementError):await run(d,"verify",code)
    assert d.state=="code" and len(calls)==2


@pytest.mark.parametrize("failure",["cancel","scope","late_close","sms_failure","no_sms_ack","repeated_challenge"])
async def test_interruption_drops_private_state_and_never_automatically_retries(harness,failure):
    lease,replies,calls,run,_,_,valid,port=harness;d=CodewordsDialogue(lease,"read")
    if failure in ("cancel","scope","late_close"):
        def result(packet):
            if failure=="cancel":raise asyncio.CancelledError()
            if failure=="scope":valid[0]=False
            if failure=="late_close":d.close()
            return words()
        replies.append(result)
        with pytest.raises((ManagementError,asyncio.CancelledError)):await run(d,"read")
    else:
        replies.append(challenge);await run(d,"read");verification=d.verification
        if failure in ("sms_failure","no_sms_ack"):
            async def send(*args):
                if failure=="sms_failure":raise RuntimeError("PRIVATE")
            port.codeword_send_sms=send
            with pytest.raises(ManagementError):await run(d,"send","0")
        else:
            await run(d,"send","0");replies.append(challenge)
            with pytest.raises(ManagementError):await run(d,"verify","012345")
        assert verification._request is None
    assert d.snapshot is None and d.pending is None and d.verification is None


async def test_busy_duplicate_does_not_close_or_replace_the_original_request(harness):
    lease,replies,calls,run,_,_,_,port=harness;d=CodewordsDialogue(lease,"read")
    entered=asyncio.Event();resume=asyncio.Event()
    async def request(*args):entered.set();await resume.wait();return words()
    port.codeword_request=request;task=asyncio.create_task(run(d,"read"))
    try:
        await entered.wait()
        with pytest.raises(ManagementError):await run(d,"read")
        resume.set();await task
        assert d.state=="view"
    finally:
        if not task.done():task.cancel();await asyncio.gather(task,return_exceptions=True)


@pytest.mark.parametrize("nested",[False,True])
async def test_late_challenge_drops_its_request_when_scope_is_lost(harness,nested):
    lease,replies,_,run,_,_,valid,_=harness;d=CodewordsDialogue(lease,"change");created=[]
    if nested:
        replies.extend([words(),words(),challenge]);await run(d,"read")
        await run(d,"change",{"kind":"customer","word":"DELTA"});await run(d,"send","0")
    def lost(packet):
        error=challenge(packet);created.append(error.verification);valid[0]=False;return error
    replies.append(lost)
    with pytest.raises(ManagementError):await run(d,"verify" if nested else "read","012345" if nested else None)
    assert all(v._request is None for v in created) and d.verification is None


@pytest.mark.parametrize("nested",[False,True])
async def test_changed_preflight_after_sms_closes_both_possible_authorizations(harness,nested):
    lease,replies,calls,run,*_=harness;d=CodewordsDialogue(lease,"change")
    replies.extend([words(),words(),challenge]);await run(d,"read")
    await run(d,"change",{"kind":"customer","word":"DELTA"});await run(d,"send","0")
    old=d.verification
    if nested:
        replies.append(challenge);await run(d,"verify","012345");current=d.verification
        d.close();assert old._request is None and current._request is None
    else:
        replies.append(words(securitas="OTHER"))
        with pytest.raises(ManagementError):await run(d,"verify","012345")
        assert d.reason=="conflict" and old._request is None
    assert not any(op=="verify" and phase=="write" for op,phase in calls)


def test_an_equal_late_packet_cannot_publish_into_another_pending_request(harness):
    lease,*_=harness;d=CodewordsDialogue(lease,"read")
    d.pending=CodewordRequest(lease,"read")
    with pytest.raises(ManagementError):d._accept(CodewordRequest(lease,"read"),words())
    assert d.snapshot is None
