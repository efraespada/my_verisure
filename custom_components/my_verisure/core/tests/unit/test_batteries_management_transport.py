"""Actual shared entry wire binds all private battery packets and proof headers."""

# flake8: noqa: F811
import asyncio
import json
from time import monotonic

import pytest

from custom_components.my_verisure.core.api import management_client
from custom_components.my_verisure.core.application.management import ManagementContext, ManagementError, ManagementRepository
from custom_components.my_verisure.core.application.protected_batteries import BatteryAuthority, BatteryRequest, BatteryRoster, BatteryVerification
from custom_components.my_verisure.core.application.protected_batteries_port import BatteryRepository
from custom_components.my_verisure.core.dependency_injection.composition_root import build_my_verisure_composition_root
from .test_terminals_management_transport import private_wire  # noqa:F401


@pytest.fixture
def battery_wire(private_wire):
    client,_,_,_,calls,replies,manager,state=private_wire
    ctx=ManagementContext('installation-a','SDVFAST','caps',{'66':{}})
    owner=BatteryAuthority();scope=owner.open(ctx,'session-a',now=monotonic())
    def guard():
        if not state['valid']:raise ManagementError('Unavailable')
        owner.require(scope,ctx,manager.hash_token,now=monotonic())
    return client,ctx,scope,guard,calls,replies,manager,state


async def test_overview_and_tracking_have_the_exact_source_and_variable_contract(battery_wire):
    client,ctx,scope,guard,calls,replies,_,_=battery_wire
    replies.append({'res':'OK','DIYList':[{'idMant':'synthetic-case','state':1}]})
    roster=await client.battery_request(ctx,BatteryRequest(scope,'list'),guard)
    assert isinstance(roster,BatteryRoster)
    assert calls[0][:2]==('xSDiyList',{'numinst':'installation-a','panel':'SDVFAST'})
    replies.append({'res':'OK','maintenanceId':'synthetic-case'})
    await client.battery_request(ctx,BatteryRequest(scope,'delivery',roster.tasks[0]),guard)
    assert calls[1][:2]==('xSDiyGetBatteriesTracking',{'maintenanceId':'synthetic-case'})
    assert calls[1][2]['numinst']=='installation-a' and calls[1][2]['x-capabilities']=='caps'


async def test_sms_uses_one_exact_packet_and_private_header(battery_wire):
    client,ctx,scope,guard,calls,replies,_,_=battery_wire;request=BatteryRequest(scope,'list')
    proof=BatteryVerification.open(request,{'auth-type':'OTP','auth-code':'10001','auth-otp-hash':'synthetic-hash','auth-phones':[{'id':7,'phone':'******01'}]},now=monotonic())
    replies.extend([{'res':'OK'},{'res':'OK','DIYList':[]}])
    await client.battery_send_sms(ctx,request,proof,'0',guard)
    result=await client.battery_verify(ctx,request,proof,'012345',guard)
    assert result.tasks==() and calls[0][:2]==('xSSendOtp',{'recordId':7,'otpHash':'synthetic-hash'})
    assert json.loads(calls[1][2]['Security'])['token']=='012345'
    assert not proof.choices


@pytest.mark.parametrize('change',['installation','service','session'])
async def test_real_wire_rechecks_scope_independently_of_adapter_guard(battery_wire,change):
    client,ctx,scope,_,calls,_,manager,_=battery_wire
    if change=='installation':ctx=ManagementContext('other','SDVFAST','caps',{'66':{}})
    elif change=='service':ctx=ManagementContext('installation-a','SDVFAST','caps',{})
    else:manager.hash_token='other'
    with pytest.raises(ManagementError):await client.battery_request(ctx,BatteryRequest(scope,'list'),lambda:None)
    assert not calls


async def test_timeout_and_post_response_revocation_never_publish_or_replay(battery_wire,monkeypatch):
    client,ctx,scope,guard,calls,replies,_,state=battery_wire
    def revoked():state['valid']=False;return {'res':'OK','DIYList':[]}
    replies.append(revoked)
    with pytest.raises(ManagementError):await client.battery_request(ctx,BatteryRequest(scope,'list'),guard)
    assert len(calls)==1
    state['valid']=True;monkeypatch.setattr(management_client,'_OPERATION_SECONDS',0.01)
    async def stalled(*args):await asyncio.Event().wait()
    monkeypatch.setattr(client,'_execute_query_direct',stalled)
    with pytest.raises(ManagementError):await client.battery_request(ctx,BatteryRequest(scope,'list'),guard)


def test_repository_is_the_same_paced_client_per_composition_root(tmp_path):
    root=build_my_verisure_composition_root(project_root=tmp_path/'first')
    assert root.get(BatteryRepository) is root.get(ManagementRepository)
    other=build_my_verisure_composition_root(project_root=tmp_path/'second')
    assert root.get(BatteryRepository) is not other.get(BatteryRepository)
