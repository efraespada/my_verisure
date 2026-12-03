"""Read-only private terminal transport uses invented responses and SMS."""

import asyncio
import json
from unittest.mock import Mock

import pytest

from custom_components.my_verisure.core.api import management_queries as q
from custom_components.my_verisure.core.api.trusted_terminals_client import TrustedTerminalsClient
from custom_components.my_verisure.core.application.exceptions import MyVerisureAuthenticationError, MyVerisureServiceBlockedError
from custom_components.my_verisure.core.application.management import ManagementError
from custom_components.my_verisure.core.application.trusted_terminals import TerminalAuthority, TerminalRequest, TerminalVerification, TerminalVerificationRequired, TerminalInterventionRequired
from .test_trusted_terminals import context,row


def packet(): return TerminalRequest(TerminalAuthority().open(context(),'session',now=10))


def blocked(request,**changes):
    return {'data':{request.root:None},'errors':[{'name':'SecurityError','message':'Unauthorized','path':[request.root], 'data':{'auth-type':'OTP','auth-code':'10001','auth-otp-hash':'invented-hash','auth-phones':[{'id':7,'phone':'******12'}],**changes}}]}


@pytest.fixture
def transport():
    replies=[];calls=[];clock=[20.0];guard=Mock()
    async def wire(query,values,**options):
        options['guard']();calls.append((query,values,options))
        result=replies.pop(0)
        if isinstance(result,BaseException):raise result
        return result
    return TrustedTerminalsClient(wire,lambda:clock[0]),replies,calls,clock,guard


async def test_fixed_read_returns_raw_private_roster_without_pending_grant_or_mutation(transport):
    client,replies,calls,_,guard=transport;request=packet()
    replies.append({'data':{request.root:{'res':'OK','devices':[row()]}}})
    value=await client.request(request,guard)
    assert value.devices[0].details()['status']=='UNRECOGNIZED'
    assert len(calls)==1 and calls[0][0] is q.TRUSTED_TERMINALS and calls[0][1]=={}
    assert not q.TRUSTED_TERMINALS.mutation and calls[0][2]['deadline']==310
    assert 'expirationDate' in q.TRUSTED_TERMINALS.fields
    assert all(term not in q.TRUSTED_TERMINALS.document for term in ('revokeOtherDevices','onlyUpdateAlias','PendingAuth','operator','mutation'))


async def test_challenge_is_explicit_send_ack_then_one_same_read_replay(transport):
    client,replies,calls,_,guard=transport;request=packet();replies.append(blocked(request))
    with pytest.raises(TerminalVerificationRequired) as error: await client.request(request,guard)
    proof=error.value.verification;assert len(calls)==1 and proof.choices=={'0':'••••12'}
    replies.append({'data':{'xSSendOtp':{'res':'OK'}}});await client.send_sms(request,proof,'0',guard)
    assert proof.sms_acknowledged
    replies.append({'data':{request.root:{'res':'OK','devices':[]}}})
    assert (await client.verify(request,proof,'001234',guard)).devices==()
    assert json.loads(calls[-1][2]['security'])=={'type':'OTP','token':'001234','otpHash':'invented-hash'}
    with pytest.raises(ManagementError):await client.verify(request,proof,'001234',guard)
    assert len(calls)==3 and proof._request is None


@pytest.mark.parametrize('bad',[{},None,{'data':{}},{'data':{'xSGetTrustedDevices':{'res':'KO','msg':'PRIVATE'}}},{'errors':[]},{'data':{'xSGetTrustedDevices':[]}}])
async def test_bad_reply_is_generic_and_never_automatically_retried(transport,bad):
    client,replies,calls,_,guard=transport;replies.append(bad)
    with pytest.raises(ManagementError) as error:await client.request(packet(),guard)
    assert 'PRIVATE' not in str(error.value) and len(calls)==1


@pytest.mark.parametrize('kind',['OTP-DEVICE','OTP-BIOMET'])
async def test_native_proof_does_not_send_sms_or_grant_an_ha_terminal(transport,kind):
    client,replies,calls,_,guard=transport;request=packet();replies.append(blocked(request,**{'auth-type':kind}))
    with pytest.raises(TerminalInterventionRequired):await client.request(request,guard)
    assert len(calls)==1


@pytest.mark.parametrize('error',[MyVerisureAuthenticationError('PRIVATE'),MyVerisureServiceBlockedError('PRIVATE'),asyncio.CancelledError(),ValueError('PRIVATE')])
async def test_domain_failures_preserved_other_wire_failures_sanitized(transport,error):
    client,replies,calls,_,guard=transport;replies.append(error)
    expected=type(error) if not isinstance(error,ValueError) else ManagementError
    with pytest.raises(expected):await client.request(packet(),guard)
    assert len(calls)==1


async def test_guard_type_expiry_and_late_clock_fail_before_publication(transport):
    client,replies,calls,clock,guard=transport
    with pytest.raises(ManagementError):await client.request(None,guard)
    with pytest.raises(ManagementError):await client._call(None,q.TRUSTED_TERMINALS,{},guard)
    clock[0]=310
    with pytest.raises(ManagementError):await client.request(packet(),guard)
    clock[0]=20;guard.side_effect=ManagementError('private')
    with pytest.raises(ManagementError):await client.request(packet(),guard)
    guard.side_effect=None
    async def late(*args,**kwargs):clock[0]=311;return {'data':{'xSGetTrustedDevices':{'res':'OK','devices':[]}}}
    client._wire=late
    with pytest.raises(ManagementError):await client.request(packet(),guard)
    assert calls==[]


@pytest.mark.parametrize('bad',[None,{'data':{'xSSendOtp':{'res':'KO','msg':'PRIVATE'}}}])
async def test_no_ack_drops_proof_and_never_opens_code_input(transport,bad):
    client,replies,calls,_,guard=transport;request=packet();proof=TerminalVerification.open(request,blocked(request)['errors'][0]['data'],now=20)
    replies.append(bad)
    with pytest.raises(ManagementError):await client.send_sms(request,proof,'0',guard)
    assert not proof.sms_acknowledged and proof._request is None and len(calls)==1


async def test_replay_challenge_is_not_another_sms_or_read_retry(transport):
    client,replies,calls,_,guard=transport;request=packet();proof=TerminalVerification.open(request,blocked(request)['errors'][0]['data'],now=20)
    proof.start_send(request,'0',now=20);proof.mark_sent(request,now=20);replies.append(blocked(request))
    with pytest.raises(ManagementError):await client.verify(request,proof,'001234',guard)
    assert len(calls)==1 and proof._request is None
