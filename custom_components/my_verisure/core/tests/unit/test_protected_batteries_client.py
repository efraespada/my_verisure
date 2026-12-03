"""Fixed private battery packets and phase-owned SMS with invented replies."""

import asyncio
from copy import deepcopy
import json
from unittest.mock import Mock

import pytest

from custom_components.my_verisure.core.api import management_queries as q
from custom_components.my_verisure.core.api.protected_batteries_client import ProtectedBatteriesClient
from custom_components.my_verisure.core.application.exceptions import MyVerisureAuthenticationError, MyVerisureServiceBlockedError
from custom_components.my_verisure.core.application.management import ManagementError
from custom_components.my_verisure.core.application.protected_batteries import (
    BatteryDelivery, BatteryHistory, BatteryInterventionRequired, BatteryRequest,
    BatteryRoster, BatteryVerification, BatteryVerificationRequired,
)
from .test_private_batteries import scope, snapshot

PHASES=('list','check','recheck','delivery','history')


def packet(phase):
    s=scope()
    return BatteryRequest(s,phase,None if phase=='list' else snapshot(s),'delivery' if phase in ('check','recheck') else None)


def response(request):
    body = {'res':'OK','DIYList':[{'idMant':'synthetic-case','state':1,'remainingDays':0}]}
    if request.phase=='delivery':body={'res':'OK','maintenanceId':'synthetic-case','courierCompany':None}
    if request.phase=='history':body={'tracking':[{'date':None,'status':'IN_PREPARATION'}]}
    return {'data':{request.root:body}}


def challenge(request,**changes):
    return {'data':{request.root:None},'errors':[{'name':'SecurityError','path':[request.root],'data':{
        'auth-type':'OTP','auth-code':'10001','auth-otp-hash':'synthetic-hash',
        'auth-phones':[{'id':7,'phone':'******01'}],**changes}}]}


@pytest.fixture
def wire():
    calls,replies,now=[],[],[1.0]
    guard=Mock()
    async def send(query,values,*,security,deadline,guard):
        guard();calls.append((query,deepcopy(values),security,deadline))
        result=replies.pop(0)
        if callable(result):result=result()
        if isinstance(result,BaseException):raise result
        return result
    return ProtectedBatteriesClient(send,lambda:now[0]),calls,replies,guard,now


@pytest.mark.parametrize('phase',PHASES)
async def test_fixed_reads_have_no_tutorial_or_shipping_mutation_fields(wire,phase):
    client,calls,replies,guard,_=wire;request=packet(phase);replies.append(response(request))
    result=await client.request(request,guard)
    assert isinstance(result, BatteryDelivery if phase=='delivery' else BatteryHistory if phase=='history' else BatteryRoster)
    query= q.BATTERY_DELIVERY if phase=='delivery' else q.BATTERY_DELIVERY_HISTORY if phase=='history' else q.BATTERY_OVERVIEW
    assert calls==[(query,request.variables,None,301)]
    assert query.mutation is False
    assert all(field not in query.fields for field in ('steps','address','trackingToken','tutorial','mediaType'))
    assert guard.call_count>=3 and result.scope is request.scope


@pytest.mark.parametrize('phase',PHASES)
async def test_each_failed_packet_owns_ack_and_original_read_replay(wire,phase):
    client,calls,replies,guard,_=wire;request=packet(phase);replies.append(challenge(request))
    with pytest.raises(BatteryVerificationRequired) as required:await client.request(request,guard)
    proof=required.value.verification
    assert proof.choices=={'0':'••••01'} and not proof.sms_acknowledged
    with pytest.raises(ManagementError):await client.verify(request,proof,'012345',guard)
    assert len(calls)==1
    replies.append({'data':{'xSSendOtp':{'res':'OK'}}})
    await client.send_sms(request,proof,'0',guard)
    assert calls[-1][:2]==(q.SEND_KEY_RENAME_SMS,{'recordId':7,'otpHash':'synthetic-hash'})
    assert proof.sms_acknowledged
    replies.append(response(request))
    await client.verify(request,proof,'012345',guard)
    assert calls[-1][0] is calls[0][0] and calls[-1][1]==calls[0][1]
    assert json.loads(calls[-1][2])=={'type':'OTP','token':'012345','otpHash':'synthetic-hash'}
    assert proof.choices=={} and not proof.sms_acknowledged
    with pytest.raises(ManagementError):await client.verify(request,proof,'012345',guard)


@pytest.mark.parametrize('kind',['OTP-DEVICE','OTP-BIOMET','UNKNOWN',None,''])
async def test_native_or_unknown_proof_never_sends_alternative_sms(wire,kind):
    client,calls,replies,guard,_=wire;request=packet('delivery');replies.append(challenge(request,**{'auth-type':kind}))
    with pytest.raises(BatteryInterventionRequired):await client.request(request,guard)
    assert len(calls)==1


@pytest.mark.parametrize('payload',[None,{}, {'data':{}}, {'data':{'xSDiyList':None}},
                                  {'data':{'xSDiyList':{'res':'WAIT'}}},
                                  {'data':{'xSDiyList':{'res':'OK'},'foreign':{}}},
                                  {'data':{'xSDiyList':{'res':'OK'}},'errors':[]}])
async def test_partial_and_malformed_replies_are_unavailable(wire,payload):
    client,_,replies,guard,_=wire;replies.append(payload)
    with pytest.raises(ManagementError):await client.request(packet('list'),guard)


@pytest.mark.parametrize('error',[MyVerisureAuthenticationError('synthetic'),MyVerisureServiceBlockedError('synthetic'),asyncio.CancelledError(),RuntimeError('private provider text')])
async def test_transport_failure_preserves_cancellation_auth_pause_without_echo(wire,error):
    client,_,replies,guard,_=wire;replies.append(error)
    expected=ManagementError if isinstance(error,RuntimeError) else type(error)
    with pytest.raises(expected) as result:await client.request(packet('list'),guard)
    if isinstance(error,RuntimeError):assert 'private provider text' not in str(result.value)


async def test_invalid_packet_deadline_and_post_response_revocation(wire):
    client,calls,replies,guard,now=wire
    with pytest.raises(ManagementError):await client.request(None,guard)
    with pytest.raises(ManagementError):client._guard(None,guard)
    now[0]=301
    with pytest.raises(ManagementError):await client.request(packet('list'),guard)
    assert not calls
    now[0]=1;request=packet('list')
    def expired():now[0]=301;return response(request)
    replies.append(expired)
    with pytest.raises(ManagementError):await client.request(request,guard)


@pytest.mark.parametrize('reply',[None,{'data':{'xSSendOtp':{'res':'WAIT'}}},{'data':{'xSSendOtp':True}},RuntimeError('synthetic failure')])
async def test_missing_ack_closes_proof_and_has_no_code_stage(wire,reply):
    client,_,replies,guard,_=wire;request=packet('list')
    proof=BatteryVerification.open(request,challenge(request)['errors'][0]['data'],now=1)
    replies.append(reply)
    with pytest.raises(ManagementError):await client.send_sms(request,proof,'0',guard)
    assert not proof.sms_acknowledged and not proof.choices


async def test_foreign_proofs_and_failed_verification_cannot_be_retried(wire):
    client,calls,replies,guard,_=wire;request=packet('history')
    for action,value in (('send_sms','0'),('verify','012345')):
        with pytest.raises(ManagementError):await getattr(client,action)(request,None,value,guard)
    proof=BatteryVerification.open(request,challenge(request)['errors'][0]['data'],now=1)
    replies.append({'data':{'xSSendOtp':{'res':'OK'}}});await client.send_sms(request,proof,'0',guard)
    replies.append(challenge(request))
    with pytest.raises(ManagementError):await client.verify(request,proof,'012345',guard)
    assert not proof.choices and len(calls)==2


async def test_ordinary_metadata_must_match_root_and_have_usable_hash(wire):
    client,_,replies,guard,_=wire;request=packet('list')
    for changes in ({'auth-code':'other'},{'auth-otp-hash':None}):
        replies.append(challenge(request,**changes))
        with pytest.raises(ManagementError):await client.request(request,guard)
