"""Private native and HTTP REST battery views with invented provider state."""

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

from custom_components.my_verisure.batteries_config_flow import BatteriesConfigFlow
from custom_components.my_verisure.coordinator import MyVerisureDataUpdateCoordinator
from custom_components.my_verisure.core.api.management_client import ManagementClient
from custom_components.my_verisure.core.application.exceptions import MyVerisureServiceBlockedError
from custom_components.my_verisure.core.application.management import ManagementError
from custom_components.my_verisure.core.application.protected_batteries import BatteryInterventionRequired, BatteryRoster, BatteryVerification, BatteryVerificationRequired
from custom_components.my_verisure.core.const import DOMAIN
from custom_components.my_verisure.tests.test_battery_admission import prepare
from custom_components.my_verisure.tests.test_management_services import installation  # noqa:F401


@pytest.fixture
def forms(hass,installation):
    _,_,c,client=installation;unused=prepare(c,client);c.release_battery_scope(unused.scope);unused.close();created=[]
    def create():
        flow=BatteriesConfigFlow(hass,c,lambda **kw:{'type':'form',**kw},lambda **kw:{'type':'abort',**kw},Mock());created.append(flow);return flow
    yield create,c,client
    for flow in created:flow.close()


async def selected(forms):
    create,c,_=forms;flow=create();form=await flow.async_step(c,'read',None)
    assert form['step_id']=='batteries_overview'
    form=await flow.async_step(c,'overview',{'battery_action':'select'});assert form['step_id']=='batteries_select'
    form=await flow.async_step(c,'select',{'task_ref':'0'});assert form['step_id']=='batteries_view'
    return flow


@pytest.mark.parametrize('kind',['delivery','history'])
async def test_native_selection_is_local_then_tracking_uses_fresh_source(forms,kind):
    _,c,client=forms;flow=await selected(forms)
    assert client.battery_request.await_count==1 and c.async_login.await_count==1
    form=await flow.async_step(c,'view',{'battery_action':kind})
    assert form['step_id']=='batteries_'+kind and client.battery_request.await_count==3
    assert 'synthetic-case' not in repr(form) and 'trackingUrl' not in repr(form)
    form=await flow.async_step(c,kind,{'battery_action':'back'})
    assert form['step_id']=='batteries_overview' and c.async_login.await_count==2
    result=await flow.async_step(c,'overview',{'battery_action':'close'})
    assert result['reason']=='batteries_closed' and flow._dialogue is None


@pytest.mark.parametrize('bad',[{}, {'task_ref':'00'}, {'task_ref':'synthetic-case'}, {'task_ref':'9'}, {'task_ref':'0','extra':True}, []])
async def test_bad_selection_is_local_and_preserves_current_view(forms,bad):
    create,c,client=forms;flow=create();await flow.async_step(c,'read',None);await flow.async_step(c,'overview',{'battery_action':'select'})
    form=await flow.async_step(c,'select',bad)
    assert form['errors']=={'base':'batteries_input_invalid'} and client.battery_request.await_count==1


@pytest.mark.parametrize('tasks,count',[(None,None),((),0),((),2)])
async def test_unavailable_empty_and_non_digital_only_are_distinct(forms,tasks,count):
    create,c,client=forms
    async def reply(ctx,packet,guard):return BatteryRoster(packet.scope,tasks,count)
    client.battery_request.side_effect=reply;flow=create();form=await flow.async_step(c,'read',None)
    assert form['step_id']=='batteries_overview'
    assert ('null' in form['description_placeholders']['summary']) is (tasks is None)
    assert next(iter(form['data_schema'].schema.values())).config['options']==['refresh','close']
    assert (await flow.async_step(c,'overview',{'battery_action':'select'}))['errors']['base']=='batteries_input_invalid'
    assert (await flow.async_step(c,'overview',{'battery_action':'refresh'}))['step_id']=='batteries_overview'
    assert client.battery_request.await_count==2


@pytest.mark.parametrize('rows',[[{'idMant':'synthetic-case','state':0}],
                                [{'idMant':'synthetic-case','state':1},{'idMant':'synthetic-case','state':1}]])
async def test_readable_but_ineligible_or_duplicate_cases_have_no_tracking_choice(forms,rows):
    _,c,client=forms
    async def reply(ctx,packet,guard):return BatteryRoster.parse(packet.scope,{'res':'OK','DIYList':rows})
    client.battery_request.side_effect=reply;flow=await selected(forms);form=await flow.async_step(c,'view',None)
    assert next(iter(form['data_schema'].schema.values())).config['options']==['back','close']
    assert (await flow.async_step(c,'view',{'battery_action':'delivery'}))['errors']['base']=='batteries_input_invalid'
    assert client.battery_request.await_count==1


@pytest.mark.parametrize('event',['expiry','unload','scope','cancel','cancel-after-unload'])
async def test_lifetime_exit_erases_snapshots_and_drops_callbacks(forms,hass,event):
    _,c,_=forms;flow=await selected(forms);d=flow._dialogue
    if event=='expiry':flow._expire()
    elif event=='cancel':flow.close()
    elif event in ('unload','cancel-after-unload'):
        c.config_entry._async_set_state(hass,ConfigEntryState.UNLOAD_IN_PROGRESS,None)
        if event=='cancel-after-unload':flow.close()
        await hass.async_block_till_done()
    else:
        c.get_session_hash.return_value='other';c.async_set_updated_data(c.data);await hass.async_block_till_done()
    assert flow._dialogue is None and d.collection is d.selected is d.observation is None
    assert (await flow.async_step(c,'view',None))['reason']=='batteries_expired'


@pytest.mark.parametrize('command,values',[('select',None),('read',{}),('send',None)])
async def test_unopened_steps_cannot_allocate_or_query(forms,command,values):
    create,c,client=forms
    assert (await create().async_step(c,command,values))['reason']=='batteries_expired'
    client.battery_request.assert_not_awaited()


async def test_wrong_command_coordinator_bad_action_and_busy_are_rejected(forms):
    create,c,client=forms;flow=create()
    assert (await flow.async_step(None,'read',None))['reason']=='batteries_expired'
    flow=await selected(forms)
    for bad in ({},{'battery_action':'foreign'},[]):assert (await flow.async_step(c,'view',bad))['errors']['base']=='batteries_input_invalid'
    flow._busy=True
    with pytest.raises(ManagementError):await flow.async_step(c,'view',None)
    flow._busy=False
    assert (await flow.async_step(c,'select',None))['reason']=='batteries_expired'
    assert client.battery_request.await_count==1


@pytest.mark.parametrize('error,reason',[(BatteryInterventionRequired('synthetic'),'batteries_official_app_required'),
                                      (MyVerisureServiceBlockedError('synthetic'),'batteries_paused'),
                                      (RuntimeError('private text'),'batteries_unavailable')])
async def test_provider_errors_are_distinct_without_raw_message(forms,error,reason):
    create,c,client=forms;client.battery_request.side_effect=error
    result=await create().async_step(c,'read',None)
    assert result['reason']==reason and 'private text' not in repr(result)


async def test_cancellation_and_close_during_inflight_read_do_not_publish(forms):
    create,c,client=forms;client.battery_request.side_effect=asyncio.CancelledError();flow=create()
    with pytest.raises(asyncio.CancelledError):await flow.async_step(c,'read',None)
    assert flow._dialogue is None
    async def ended(ctx,packet,guard):flow.close();return BatteryRoster(packet.scope,())
    flow=create();client.battery_request.side_effect=ended
    assert (await flow.async_step(c,'read',None))['reason']=='batteries_expired'


def sms_ports(hass,client,blocks):
    original=client.battery_request.side_effect;verified=[]
    async def query(ctx,packet,guard):
        if blocks.get(packet.phase,0):
            blocks[packet.phase]-=1
            raise BatteryVerificationRequired(BatteryVerification.open(packet,{'auth-type':'OTP','auth-code':'10001','auth-otp-hash':'synthetic-'+packet.phase,'auth-phones':[{'id':7,'phone':'******01'}]},now=hass.loop.time()))
        return await original(ctx,packet,guard)
    async def send(ctx,packet,proof,choice,guard):
        guard();proof.start_send(packet,choice,now=hass.loop.time());proof.mark_sent(packet,now=hass.loop.time())
    async def verify(ctx,packet,proof,code,guard):
        guard();verified.append(packet.phase);proof.start_confirmation(packet,code,now=hass.loop.time());return await original(ctx,packet,guard)
    client.battery_request.side_effect=query;client.battery_send_sms.side_effect=send;client.battery_verify.side_effect=verify
    return verified


async def test_native_codes_have_no_defaults_and_nested_source_proof_requires_two_inputs(forms,hass):
    _,c,client=forms;flow=await selected(forms);verified=sms_ports(hass,client,{'delivery':1,'recheck':1})
    result=await flow.async_step(c,'view',{'battery_action':'delivery'});assert result['step_id']=='batteries_phone'
    assert (await flow.async_step(c,'send',{'phone_id':'9'}))['errors']['base']=='batteries_input_invalid'
    await flow.async_step(c,'send',{'phone_id':'0'})
    assert (await flow.async_step(c,'verify',{'otp_code':'bad'}))['errors']['base']=='batteries_input_invalid'
    result=await flow.async_step(c,'verify',{'otp_code':'012345'});assert result['step_id']=='batteries_phone'
    result=await flow.async_step(c,'send',{'phone_id':'0'});assert result['step_id']=='batteries_nested_verify'
    assert len(result['data_schema'].schema)==2
    assert all(v.config['type']=='password' for v in result['data_schema'].schema.values())
    assert (await flow.async_step(c,'verify',{'otp_code':'654321'}))['errors']['base']=='batteries_input_invalid'
    result=await flow.async_step(c,'verify',{'otp_code':'654321','resource_otp_code':'012345'})
    assert result['step_id']=='batteries_delivery' and verified==['recheck','delivery']


@pytest.mark.parametrize('phase',['list','check','delivery','history','recheck'])
async def test_actual_http_rest_owns_each_sms_phase_and_keeps_state_and_service_events_clean(hass,hass_client,installation,enable_custom_integrations,caplog,phase):
    entry,_,c,client=installation;d=prepare(c,client);c.release_battery_scope(d.scope);d.close()
    blocks={phase:1}
    if phase=='recheck':blocks['delivery']=1
    verified=sms_ports(hass,client,blocks);before=deepcopy(c.data),dict(entry.data),dict(entry.options);events=[]
    unsub=hass.bus.async_listen('call_service',lambda e:events.append(e.data))
    assert await async_setup_component(hass,'config',{});config_entry_api.async_setup(hass);http=await hass_client();base='/api/config/config_entries/flow'
    result=await (await http.post(base,json={'handler':DOMAIN,'entry_id':entry.entry_id})).json();url=base+'/'+result['flow_id']
    async def post(values):
        response=await http.post(url,json=values);assert response.status==200
        return await response.json()
    async def resume():
        nonlocal result
        assert result['step_id']=='batteries_phone' and all(v['name']!='otp_code' for v in result['data_schema'])
        result=await post({'phone_id':'0'});assert all(v['selector']['text']['type']=='password' for v in result['data_schema'])
        values={'otp_code':'012345'}
        if result['step_id']=='batteries_nested_verify':
            assert (await http.post(url,json=values)).status==400
            values['resource_otp_code']='654321'
        result=await post(values)
    for name in ('batteries','batteries_read'):result=await post({'next_step_id':name})
    if phase=='list':await resume()
    result=await post({'battery_action':'select'});result=await post({'task_ref':'0'})
    result=await post({'battery_action':'history' if phase=='history' else 'delivery'})
    if phase!='list':await resume()
    if phase=='recheck':await resume()
    assert result['step_id']==('batteries_history' if phase=='history' else 'batteries_delivery')
    assert (c.data,dict(entry.data),dict(entry.options))==before and not events
    assert '012345' not in caplog.text and 'synthetic-hash' not in caplog.text
    assert verified==(['recheck','delivery'] if phase=='recheck' else [phase])
    await http.delete(url);unsub()


async def test_non_administrator_cannot_open_private_battery_http_flow(hass,hass_client,hass_read_only_access_token,installation,enable_custom_integrations):
    entry,_,c,client=installation;prepare(c,client)
    assert await async_setup_component(hass,'config',{}) and await async_setup_component(hass,'api',{})
    config_entry_api.async_setup(hass);http=await hass_client(hass_read_only_access_token)
    assert (await http.post('/api/config/config_entries/flow',json={'handler':DOMAIN,'entry_id':entry.entry_id})).status==401
    client.battery_request.assert_not_awaited()


async def test_lifetime_callbacks_ignore_loaded_unopened_valid_and_duplicate_expiry(forms,hass,monkeypatch):
    create,c,_=forms;callbacks=[];original=c.config_entry.async_on_state_change
    def subscribe(callback):callbacks.append(callback);return original(callback)
    monkeypatch.setattr(c.config_entry,'async_on_state_change',subscribe)
    flow=create();callbacks[0]();c.async_set_updated_data(c.data)
    assert flow._close_handle is None
    await flow.async_step(c,'read',None);c.async_set_updated_data(c.data)
    assert flow._close_handle is None
    c.get_session_hash.return_value='other'
    c.async_set_updated_data(c.data);handle=flow._close_handle;c.async_set_updated_data(c.data)
    assert flow._close_handle is handle
    callbacks[0]();await hass.async_block_till_done();assert flow._dialogue is None


async def test_missing_scope_or_render_without_a_form_cannot_publish_private_data(forms):
    create,c,_=forms;flow=create();assert flow._actions()==[]
    assert flow._render()['reason']=='batteries_expired'
    flow=await selected(forms);c.get_session_hash.return_value='other'
    assert (await flow.async_step(c,'view',None))['reason']=='batteries_expired'


async def test_unacknowledged_code_and_unrecognized_adapter_state_have_no_input(forms,hass):
    create,c,client=forms;sms_ports(hass,client,{'list':1});flow=create();await flow.async_step(c,'read',None)
    flow._dialogue.state='code'
    assert flow._render()['reason']=='batteries_unavailable'
    flow=create();await flow.async_step(c,'read',None);flow._dialogue.state='unexpected'
    assert flow._render()['reason']=='batteries_unavailable'


async def test_expired_after_returning_remote_call_still_cannot_render(forms,monkeypatch):
    create,c,_=forms;flow=create()
    async def close(*args):flow.close()
    monkeypatch.setattr(c,'async_battery_dialogue',close)
    assert (await flow.async_step(c,'read',None))['reason']=='batteries_expired'


async def test_two_entries_keep_native_and_rest_scopes_and_cleanup_independent(hass,hass_client,installation,enable_custom_integrations):
    first,_,owner,client=installation;unused=prepare(owner,client);owner.release_battery_scope(unused.scope);unused.close()
    native=await hass.config_entries.flow.async_init(DOMAIN,context={'source':'reconfigure','entry_id':first.entry_id})
    await hass.config_entries.flow.async_configure(native['flow_id'],{'next_step_id':'batteries'})
    result=await hass.config_entries.flow.async_configure(native['flow_id'],{'next_step_id':'batteries_read'})
    owned=hass.config_entries.flow._progress[result['flow_id']]._batteries_flow._dialogue.scope
    second=MockConfigEntry(domain=DOMAIN,state=ConfigEntryState.LOADED,data={'installation_id':'other'},options={'management_enabled':True});second.add_to_hass(hass)
    other=object.__new__(MyVerisureDataUpdateCoordinator)
    DataUpdateCoordinator.__init__(other,hass,logging.getLogger(__name__),name='other invented batteries',config_entry=second)
    other.config_entry,other.installation_id,second.runtime_data=second,'other',other
    other.async_login=AsyncMock(return_value=True);other.get_session_hash=Mock(return_value='other-session')
    other.data=deepcopy(owner.data);other.data['detailed_installation']['installation']['numinst']='other'
    other.composition_root=Mock();transport=Mock(spec=ManagementClient);other.composition_root.get.return_value=transport
    async def read(context,packet,guard):
        guard();return BatteryRoster.parse(packet.scope,{'res':'OK','DIYList':[{'idMant':'other-private-case','alias':'Other invented case','state':0}]})
    transport.battery_request=AsyncMock(side_effect=read)
    assert await async_setup_component(hass,'config',{});config_entry_api.async_setup(hass);http=await hass_client();base='/api/config/config_entries/flow'
    menu=await (await http.post(base,json={'handler':DOMAIN,'entry_id':second.entry_id})).json();url=base+'/'+menu['flow_id']
    for values in ({'next_step_id':'batteries'},{'next_step_id':'batteries_read'},{'battery_action':'select'},{'task_ref':'0'}):
        result=await (await http.post(url,json=values)).json()
    other_scope=hass.config_entries.flow._progress[result['flow_id']]._batteries_flow._dialogue.scope
    with pytest.raises(ManagementError):owner.require_battery_scope(other_scope)
    with pytest.raises(ManagementError):other.require_battery_scope(owned)
    assert 'Other invented case' in result['description_placeholders']['details'] and 'other-private-case' not in repr(result)
    assert transport.battery_request.await_args.args[0].installation_id=='other'
    assert transport.battery_request.await_count==client.battery_request.await_count==1
    assert (await http.delete(url)).status==200;owner.require_battery_scope(owned)
    assert (await hass.config_entries.flow.async_configure(native['flow_id'],{'battery_action':'select'}))['step_id']=='batteries_select'
    hass.config_entries.flow.async_abort(native['flow_id'])
