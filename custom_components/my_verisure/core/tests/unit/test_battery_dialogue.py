"""Independent invented battery provider, including source loss during SMS."""

import asyncio
from copy import deepcopy
from unittest.mock import AsyncMock

import pytest

from custom_components.my_verisure.core.api.protected_batteries_client import ProtectedBatteriesClient
from custom_components.my_verisure.core.application.battery_dialogue import BatteryDialogue
from custom_components.my_verisure.core.application.exceptions import MyVerisureAuthenticationError, MyVerisureServiceBlockedError
from custom_components.my_verisure.core.application.management import ManagementError
from custom_components.my_verisure.core.application.protected_batteries import (
    BatteryAuthority, BatteryDelivery, BatteryHistory, BatteryInterventionRequired, BatteryRequest,
    BatteryRoster, BatteryVerification, BatteryVerificationRequired,
)
from .test_private_batteries import context, scope, snapshot
from .test_protected_batteries_client import challenge


class InventedBatteries:
    def __init__(self):
        self.ctx,self.now=context(),[1.0]
        self.authority=BatteryAuthority();self.scope=self.authority.open(self.ctx,'synthetic-session',now=1)
        self.dialogue=BatteryDialogue(self.scope,clock=lambda:self.now[0])
        self.rows=[{'idMant':'synthetic-case','state':1,'remainingDays':0,'alias':'<literal>'}]
        self.calls=[];self.blocks={};self.native=set();self.packet=None;self.overrides={}
        self.client=ProtectedBatteriesClient(self.wire,lambda:self.now[0])

    def guard(self):
        self.authority.require(self.scope,self.ctx,'synthetic-session',now=self.now[0])
        self.dialogue.require_live()

    async def wire(self,query,values,*,security,deadline,guard):
        guard();phase=self.packet.phase;self.calls.append((phase,query.root,deepcopy(values),security))
        if query.root=='xSSendOtp':return {'data':{query.root:{'res':'OK'}}}
        if security is None and (self.blocks.get(phase,0)>0 or phase in self.native):
            self.blocks[phase]=max(0,self.blocks.get(phase,0)-1)
            return challenge(self.packet,**({'auth-type':'OTP-DEVICE'} if phase in self.native else {}))
        if phase in self.overrides:
            result=self.overrides[phase]
            if callable(result):result=await result()
            if isinstance(result,BaseException):raise result
            return result
        if query.root=='xSDiyList':body={'res':'OK','DIYList':deepcopy(self.rows),'noDigitalDIYList':[]}
        elif query.root=='xSDiyGetBatteriesTracking':
            assert values=={'maintenanceId':'synthetic-case'}
            body={'res':'OK','maintenanceId':'synthetic-case','deliveryDeadlineDate':None,'courierCompany':'synthetic'}
        else:
            assert query.root=='xSDiyGetBatteriesTrackingDetails' and values=={'maintenanceId':'synthetic-case'}
            body={'tracking':[{'date':None,'status':'INCIDENT','incident':'ABSENT'}]}
        return {'data':{query.root:body}}

    async def battery_request(self,context,packet,guard):
        assert context is self.ctx;self.packet=packet
        return await self.client.request(packet,guard)

    async def battery_send_sms(self,context,packet,proof,choice,guard):
        self.packet=packet
        return await self.client.send_sms(packet,proof,choice,guard)

    async def battery_verify(self,context,packet,proof,code,guard):
        self.packet=packet
        return await self.client.verify(packet,proof,code,guard)

    async def run(self,command,value=None):
        return await self.dialogue.execute(command,self.ctx,self,self.guard,value)

    async def opened(self):
        await self.run('read');await self.run('select','0')

    async def send(self):
        await self.run('send','0')


@pytest.mark.parametrize('kind',['delivery','history'])
async def test_local_navigation_fresh_source_and_exact_read_counts(kind):
    p=InventedBatteries();await p.opened();assert len(p.calls)==1
    await p.run(kind)
    assert [row[0] for row in p.calls]==['list','check',kind]
    assert p.dialogue.state==kind
    assert isinstance(p.dialogue.observation,BatteryDelivery if kind=='delivery' else BatteryHistory)
    await p.run('back');assert len(p.calls)==3 and p.dialogue.selected is None
    await p.run('select','0');await p.run('read');assert len(p.calls)==4
    assert p.dialogue.state=='list' and p.dialogue.selected is None


@pytest.mark.parametrize('state',[-1,0,4,5,6,8,7,None,False,'1'])
async def test_fresh_source_state_cannot_be_promoted_to_tracking_permission(state):
    p=InventedBatteries();await p.opened();p.rows[0]['state']=state
    with pytest.raises(ManagementError):await p.run('delivery')
    assert [c[0] for c in p.calls]==['list','check']
    assert p.dialogue.state=='unavailable' and p.dialogue.collection is None


@pytest.mark.parametrize('phase',['list','check','delivery','history'])
async def test_each_phase_owns_one_send_ack_and_read_resume(phase):
    p=InventedBatteries();p.blocks[phase]=1
    if phase=='list':await p.run('read')
    else:await p.opened();await p.run('history' if phase=='history' else 'delivery')
    assert p.dialogue.state=='phone'
    with pytest.raises(ManagementError):await p.run('verify','012345')
    await p.send();assert p.dialogue.state=='code'
    await p.run('verify','012345')
    assert p.dialogue.state==('list' if phase=='list' else 'history' if phase=='history' else 'delivery')
    assert sum(c[1]=='xSSendOtp' for c in p.calls)==1
    if phase in ('delivery','history'):
        assert [c[0] for c in p.calls if c[1]!='xSSendOtp']==['list','check',phase,'recheck',phase]


@pytest.mark.parametrize('kind',['delivery','history'])
async def test_nested_source_sms_discards_inputs_and_requires_both_codes_in_one_execution(kind):
    p=InventedBatteries();await p.opened();p.blocks[kind]=1;p.blocks['recheck']=1
    await p.run(kind);await p.send();original_proof=p.dialogue.verification
    await p.run('verify','012345')
    assert p.dialogue.state=='phone' and p.dialogue.requires_resource_code
    assert '012345' not in repr(p.dialogue.__dict__)
    assert sum(c[0]==kind and c[3] is not None for c in p.calls)==0
    await p.send()
    with pytest.raises(ManagementError):await p.run('verify','654321')
    p.rows[0]['state']=2
    await p.run('verify',{'code':'654321','resource_code':'012345'})
    assert p.dialogue.state==kind and p.dialogue.selected.details()['state']==2
    assert not p.dialogue.requires_resource_code and not original_proof.choices
    assert sum(c[0]==kind and c[3] is not None for c in p.calls)==1
    assert '012345' not in repr(p.dialogue.__dict__) and '654321' not in repr(p.dialogue.__dict__)


@pytest.mark.parametrize('rows',[[],None,[{'idMant':'synthetic-case','state':4}],
                                 [{'idMant':'synthetic-case','state':1},{'idMant':'synthetic-case','state':1}]])
async def test_source_disappearance_or_ambiguity_during_human_wait_prevents_original_replay(rows):
    p=InventedBatteries();await p.opened();p.blocks['delivery']=1
    await p.run('delivery');await p.send();proof=p.dialogue.verification;p.rows=rows
    with pytest.raises(ManagementError):await p.run('verify','012345')
    assert not proof.choices and p.dialogue.state=='unavailable'
    assert sum(c[0]=='delivery' and c[3] is not None for c in p.calls)==0


@pytest.mark.parametrize('phase',['list','check','delivery','recheck'])
async def test_native_proof_closes_without_sms_fallback(phase):
    p=InventedBatteries()
    if phase=='list':
        p.native.add(phase)
        with pytest.raises(BatteryInterventionRequired):await p.run('read')
    else:
        await p.opened();p.native.add(phase)
        if phase=='recheck':
            p.blocks['delivery']=1;await p.run('delivery');await p.send()
            with pytest.raises(BatteryInterventionRequired):await p.run('verify','012345')
        else:
            with pytest.raises(BatteryInterventionRequired):await p.run('delivery')
    assert p.dialogue.state=='intervention_required' and p.dialogue.pending is None
    assert sum(c[1]=='xSSendOtp' for c in p.calls)==(1 if phase=='recheck' else 0)


async def test_expiry_close_and_inflight_cancellation_discard_private_state():
    p=InventedBatteries();await p.opened();p.now[0]=301
    with pytest.raises(ManagementError):await p.run('delivery')
    assert p.dialogue.collection is None
    p=InventedBatteries();entered=asyncio.Event();release=asyncio.Event()
    async def waiting():entered.set();await release.wait();return {'data':{'xSDiyList':{'res':'OK','DIYList':[]}}}
    p.overrides['list']=waiting
    first=asyncio.create_task(p.run('read'));await entered.wait()
    with pytest.raises(ManagementError):await p.run('read')
    p.dialogue.close();release.set()
    with pytest.raises(ManagementError):await first
    assert p.dialogue.state=='closed' and p.dialogue.collection is None


@pytest.mark.parametrize('error',[MyVerisureAuthenticationError('synthetic'),MyVerisureServiceBlockedError('synthetic'),asyncio.CancelledError(),RuntimeError('private detail')])
async def test_failures_preserve_auth_pause_cancellation_and_do_not_echo(error):
    p=InventedBatteries();p.overrides['list']=error
    with pytest.raises(ManagementError if isinstance(error,RuntimeError) else type(error)):await p.run('read')
    assert not p.dialogue.busy and p.dialogue.state=='unavailable'


@pytest.mark.parametrize('command,value',[('back',None),('select','0'),('read',{}),('send','0'),('verify','012345'),('unknown',None)])
async def test_invalid_steps_do_not_start_provider_operations(command,value):
    p=InventedBatteries()
    with pytest.raises(ManagementError):await p.run(command,value)
    assert not p.calls


async def test_empty_unknown_and_ineligible_cases_are_readable_but_have_no_delivery_action():
    p=InventedBatteries();p.rows=None;await p.run('read')
    with pytest.raises(ManagementError):await p.run('select','0')
    p.rows=[];await p.run('read')
    with pytest.raises(ManagementError):await p.run('select','0')
    p.rows=[{'state':0}];await p.run('read');await p.run('select','0')
    with pytest.raises(ManagementError):await p.run('delivery')
    assert p.dialogue.state=='view'
    p.dialogue.close()
    with pytest.raises(ManagementError):p.dialogue.require_live()
    with pytest.raises(ManagementError):BatteryDialogue(None)


async def test_missing_ack_wrong_typed_results_and_unsolicited_proof_close():
    p=InventedBatteries();p.blocks['list']=1;await p.run('read')
    p.battery_send_sms=AsyncMock()
    with pytest.raises(ManagementError):await p.send()
    p=InventedBatteries();p.battery_request=AsyncMock(return_value=None)
    with pytest.raises(ManagementError):await p.run('read')
    p=InventedBatteries();p.battery_request=AsyncMock(return_value=BatteryRoster(scope(),()))
    with pytest.raises(ManagementError):await p.run('read')
    p=InventedBatteries();p.blocks['list']=1;await p.run('read');await p.send()
    request=p.dialogue.pending;proof=BatteryVerification.open(request,challenge(request)['errors'][0]['data'],now=1)
    p.battery_verify=AsyncMock(side_effect=BatteryVerificationRequired(proof))
    with pytest.raises(ManagementError):await p.run('verify','012345')
    assert not proof.choices


async def test_invalid_phone_and_code_never_consume_pending_proof():
    p=InventedBatteries();p.blocks['list']=1;await p.run('read')
    for value in ('missing',None):
        with pytest.raises(ManagementError):await p.run('send',value)
    await p.send()
    for value in ('bad',None,{'code':'012345'}):
        with pytest.raises(ManagementError):await p.run('verify',value)
    assert len(p.calls)==2 and p.dialogue.verification.sms_acknowledged


def test_typed_result_and_saved_recheck_cannot_cross_resource_or_phase():
    p=InventedBatteries();d=p.dialogue;s=p.scope;row=snapshot(s)
    for phase,result in (('list',BatteryDelivery(s,'synthetic-case',())),
                         ('delivery',BatteryRoster(s,())),('history',BatteryHistory(s,'foreign',()))):
        request=BatteryRequest(s,phase,None if phase=='list' else row);d.pending=request
        with pytest.raises(ManagementError):d._accept(request,result)
    for held_kind in ('missing','phase','identity'):
        request=BatteryRequest(s,'recheck',row,'delivery');d.pending=request
        if held_kind=='missing':d._held_read=None
        else:
            held=BatteryRequest(s,'history' if held_kind=='phase' else 'delivery',snapshot(s,idMant='foreign') if held_kind=='identity' else row)
            proof=BatteryVerification.open(held,challenge(held)['errors'][0]['data'],now=1)
            d._held_read=held,proof
        with pytest.raises(ManagementError):d._accept(request,BatteryRoster(s,(row,)))
    d.close()


def test_unsolicited_or_foreign_phone_challenge_is_closed_before_publication():
    p=InventedBatteries();request=BatteryRequest(p.scope,'list')
    for pending in (None,BatteryRequest(p.scope,'list')):
        proof=BatteryVerification.open(request,challenge(request)['errors'][0]['data'],now=1)
        p.dialogue.pending=pending
        with pytest.raises(ManagementError):p.dialogue._challenge(BatteryVerificationRequired(proof),p.guard)
        assert not proof.choices


async def test_resource_replay_cannot_be_called_without_an_admitted_current_packet():
    p=InventedBatteries()
    with pytest.raises(ManagementError):await p.dialogue._replay(None,p.ctx,p,p.guard)
