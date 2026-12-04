"""Private terminal native/REST flows, invented metadata and acknowledged SMS."""

# flake8: noqa: F811

import asyncio
from copy import deepcopy
from unittest.mock import Mock, AsyncMock

from homeassistant.components.config import config_entries as config_entry_api
from homeassistant.config_entries import ConfigEntryState
from homeassistant.setup import async_setup_component
import pytest

from custom_components.my_verisure.terminals_config_flow import TerminalsConfigFlow
from custom_components.my_verisure.core.application.management import ManagementError
from custom_components.my_verisure.core.application.exceptions import MyVerisureServiceBlockedError
from custom_components.my_verisure.core.application.trusted_terminals import TerminalVerification,TerminalVerificationRequired,TerminalRoster,TerminalInterventionRequired
from custom_components.my_verisure.core.tests.unit.test_trusted_terminals import roster,row
from custom_components.my_verisure.core.tests.unit.test_trusted_terminals_client import blocked
from custom_components.my_verisure.tests.test_terminal_admission import prepare,grant
from custom_components.my_verisure.tests.test_management_services import installation  # noqa:F401
from custom_components.my_verisure.core.const import DOMAIN


@pytest.fixture
def forms(hass,installation):
    _,_,c,client=installation;prepare(c,client);helpers=[]
    def create():
        helper=TerminalsConfigFlow(hass,c,lambda **kw:{'type':'form',**kw},lambda **kw:{'type':'abort',**kw},Mock());helpers.append(helper);return helper
    yield create,c,client
    for helper in helpers:helper.close()


async def test_private_selection_uses_local_index_and_literal_unknown_metadata(forms):
    create,c,client=forms;helper=create()
    client.terminal_request.return_value=roster(row(),row(uuid='other'))
    result=await helper.async_step(c,'read',None)
    assert result['step_id']=='terminals_select'
    selector=next(iter(result['data_schema'].schema.values()))
    assert [v['value'] for v in selector.config['options']]==['0','1']
    assert selector.config['options'][0]['label']!=selector.config['options'][1]['label']
    result=await helper.async_step(c,'select',{'terminal_ref':'0'})
    assert result['step_id']=='terminals_view'
    assert result['description_placeholders']['biometric']=='false' and result['description_placeholders']['timeStampLastAccess']=='0'
    assert result['description_placeholders']['brand']=='null' and 'uuid' not in result['description_placeholders']
    assert 'invented-device' not in repr(result)
    assert (await helper.async_step(c,'view',{}))['reason']=='terminals_closed'


@pytest.mark.parametrize('bad',[{}, {'terminal_ref':'00'}, {'terminal_ref':'invented-device'},{'terminal_ref':'9'},{'terminal_ref':'0','extra':True}])
async def test_bad_selection_stays_on_private_select_without_another_query(forms,bad):
    create,c,client=forms;helper=create();await helper.async_step(c,'read',None)
    result=await helper.async_step(c,'select',bad)
    assert result['errors']=={'base':'terminals_input_invalid'} and client.terminal_request.await_count==1


@pytest.mark.parametrize('value,reason',[(roster(),'terminals_empty'),(TerminalRoster(None),'terminals_unknown'),(roster(row()),None)])
async def test_empty_and_regular_rosters_remain_distinct(forms,value,reason):
    create,c,client=forms;helper=create();client.terminal_request.return_value=value
    result=await helper.async_step(c,'read',None)
    assert result.get('reason')==reason


@pytest.mark.parametrize('event',['expiry','unload','scope','cancel','cancel_after_unload'])
async def test_every_lifetime_exit_erases_roster_selection_and_registered_authority(forms,hass,event):
    create,c,_=forms;helper=create();await helper.async_step(c,'read',None)
    d=helper._dialogue;await helper.async_step(c,'select',{'terminal_ref':'0'})
    if event=='expiry':helper._expire()
    elif event=='cancel':helper.close()
    elif event in ('unload','cancel_after_unload'):
        c.config_entry._async_set_state(hass,ConfigEntryState.UNLOAD_IN_PROGRESS,None)
        if event=='cancel_after_unload':helper.close()
        await hass.async_block_till_done()
    else:c.get_session_hash.return_value='other';c.async_set_updated_data(c.data);await hass.async_block_till_done()
    assert helper._selected is helper._dialogue is None and d.roster is None
    assert helper._timer is helper._unsubscribe is helper._unsubscribe_update is None
    with pytest.raises(ManagementError):c.require_terminal_scope(d.scope)
    helper.close()


async def open_read(hass,entry):
    menu=await hass.config_entries.flow.async_init(DOMAIN,context={'source':'reconfigure','entry_id':entry.entry_id})
    assert 'terminals' in menu['menu_options']
    menu=await hass.config_entries.flow.async_configure(menu['flow_id'],{'next_step_id':'terminals'})
    assert menu['menu_options']==['terminals_read']
    return await hass.config_entries.flow.async_configure(menu['flow_id'],{'next_step_id':'terminals_read'})


async def test_actual_native_flow_closes_its_private_helper(hass,installation,enable_custom_integrations):
    entry,_,c,client=installation;prepare(c,client)
    form=await open_read(hass,entry)
    form=await hass.config_entries.flow.async_configure(form['flow_id'],{'terminal_ref':'0'})
    assert form['step_id']=='terminals_view'
    result=await hass.config_entries.flow.async_configure(form['flow_id'],{})
    assert result['reason']=='terminals_closed'


async def test_rest_sms_ack_private_code_and_no_public_state(hass,hass_client,installation,enable_custom_integrations,caplog):
    entry,_,c,client=installation;prepare(c,client)
    async def challenged(context,packet,guard):
        raise TerminalVerificationRequired(TerminalVerification.open(packet,blocked(packet)['errors'][0]['data'],now=hass.loop.time()))
    client.terminal_request.side_effect=challenged
    async def send(context,packet,proof,choice,guard):
        proof.start_send(packet,choice,now=hass.loop.time());proof.mark_sent(packet,now=hass.loop.time())
    client.terminal_send_sms.side_effect=send;client.terminal_verify.return_value=roster(row())
    before=deepcopy(c.data),dict(entry.data),dict(entry.options)
    events=[];unsubscribe=hass.bus.async_listen('call_service',lambda event:events.append(event.data))
    assert await async_setup_component(hass,'config',{})
    config_entry_api.async_setup(hass);http=await hass_client();base='/api/config/config_entries/flow'
    result=await (await http.post(base,json={'handler':DOMAIN,'entry_id':entry.entry_id})).json();url=base+'/'+result['flow_id']
    await http.post(url,json={'next_step_id':'terminals'})
    result=await (await http.post(url,json={'next_step_id':'terminals_read'})).json()
    assert result['step_id']=='terminals_read_phone' and 'otp_code' not in str(result)
    result=await (await http.post(url,json={'phone_id':'0'})).json()
    assert result['step_id']=='terminals_read_verify' and result['data_schema'][0]['selector']['text']['type']=='password'
    result=await (await http.post(url,json={'otp_code':'001234'})).json()
    assert result['step_id']=='terminals_select'
    result=await (await http.post(url,json={'terminal_ref':'0'})).json()
    assert result['step_id']=='terminals_view' and 'invented-device' not in str(result)
    assert (await http.delete(url)).status==200
    assert (c.data,dict(entry.data),dict(entry.options))==before
    unsubscribe();assert events==[]
    from custom_components.my_verisure.diagnostics import async_get_config_entry_diagnostics
    diagnostics=await async_get_config_entry_diagnostics(hass,entry)
    public=str([s.as_dict() for s in hass.states.async_all()])+str(before)+str(diagnostics)+caplog.text
    for private in ['invented-device','<b>literal</b>','invented-hash']:assert private not in public


async def test_rest_nonadministrator_is_denied_before_private_query(hass,hass_client,hass_read_only_access_token,installation,enable_custom_integrations):
    entry,_,c,client=installation;prepare(c,client)
    assert await async_setup_component(hass,'config',{}) and await async_setup_component(hass,'api',{})
    config_entry_api.async_setup(hass);http=await hass_client(hass_read_only_access_token)
    assert (await http.get('/api/')).status==200
    assert (await http.post('/api/config/config_entries/flow',json={'handler':DOMAIN,'entry_id':entry.entry_id})).status==401
    client.terminal_request.assert_not_awaited()

@pytest.mark.parametrize('command,values',[('select',None),('read',{}),('send',None)])
async def test_unopened_or_wrong_command_cannot_allocate_a_private_query(forms,command,values):
    create,c,client=forms;result=await create().async_step(c,command,values)
    assert result['reason']=='terminals_expired';client.terminal_request.assert_not_awaited()


async def test_render_closed_missing_scope_and_rerequested_current_page(forms):
    create,c,_=forms
    assert create()._render()['reason']=='terminals_expired'
    helper=create();await helper.async_step(c,'read',None)
    assert (await helper.async_step(c,'select',None))['step_id']=='terminals_select'
    assert (await helper.async_step(c,'select',[]))['errors']['base']=='terminals_input_invalid'
    helper._dialogue.state='closed'
    assert helper._render()['reason']=='terminals_unconfirmed'
    helper=create();await helper.async_step(c,'read',None);c.get_session_hash.return_value='other'
    assert (await helper.async_step(c,'select',{'terminal_ref':'0'}))['reason']=='terminals_expired'


@pytest.mark.parametrize('wrong',['view','send','read','alien'])
async def test_wrong_live_phase_closes_private_scope(forms,wrong):
    create,c,_=forms;helper=create();await helper.async_step(c,'read',None)
    assert (await helper.async_step(c,wrong,{}))['reason']=='terminals_expired'


async def test_closed_or_foreign_helper_cannot_reopen(forms):
    create,c,_=forms;helper=create()
    assert (await helper.async_step(Mock(),'read',None))['reason']=='terminals_expired'
    assert (await helper.async_step(c,'read',None))['reason']=='terminals_expired'


@pytest.mark.parametrize('failure',['error','pause','cancel','late','late_error','native'])
async def test_awaited_failure_and_cancel_do_not_republish_private_results(forms,failure):
    create,c,_=forms;helper=create()
    async def command(*args):
        if failure.startswith('late'):helper.close()
        if failure=='native':raise TerminalInterventionRequired('Continue in the official app')
        if failure=='pause':raise MyVerisureServiceBlockedError('PRIVATE')
        if failure=='cancel':raise asyncio.CancelledError()
        if failure in ('error','late_error'):raise ValueError('PRIVATE')
    c.async_terminal_dialogue=AsyncMock(side_effect=command)
    if failure=='cancel':
        with pytest.raises(asyncio.CancelledError):await helper.async_step(c,'read',None)
    else:
        result=await helper.async_step(c,'read',None)
        assert result['reason']==('terminals_intervention_required' if failure=='native' else 'terminals_paused' if failure=='pause' else 'terminals_expired' if failure.startswith('late') else 'terminals_unconfirmed')
    assert helper._dialogue is None and not helper._busy


async def test_reentrant_read_and_repeated_lifetime_notifications_are_idempotent(forms,hass):
    create,c,client=forms;helper=create();c.async_set_updated_data(c.data)
    gate=asyncio.Event();started=asyncio.Event()
    async def read(*args):started.set();await gate.wait();return roster(row())
    client.terminal_request.side_effect=read
    task=asyncio.create_task(helper.async_step(c,'read',None));await started.wait()
    with pytest.raises(ManagementError):await helper.async_step(c,'read',None)
    # Normal loaded state and repeated current updates do not expire the read.
    c.config_entry._async_set_state(hass,ConfigEntryState.LOADED,None)
    c.async_set_updated_data(c.data)
    c.get_session_hash.return_value='other'
    c.async_set_updated_data(c.data);c.async_set_updated_data(c.data)
    await hass.async_block_till_done(wait_background_tasks=False)
    gate.set();await task
    assert helper._dialogue is None


async def test_phone_and_code_validation_never_sends_or_replays_invalid_values(forms,hass):
    create,c,client=forms;helper=create()
    async def challenge(context,packet,guard):raise TerminalVerificationRequired(TerminalVerification.open(packet,blocked(packet)['errors'][0]['data'],now=hass.loop.time()))
    client.terminal_request.side_effect=challenge
    await helper.async_step(c,'read',None)
    for value in [{},{'phone_id':False},{'phone_id':'9'}]:assert (await helper.async_step(c,'send',value))['errors']['base']=='terminals_input_invalid'
    async def send(ctx,packet,proof,choice,guard):proof.start_send(packet,choice,now=hass.loop.time());proof.mark_sent(packet,now=hass.loop.time())
    client.terminal_send_sms.side_effect=send;await helper.async_step(c,'send',{'phone_id':'0'})
    for value in [{},{'otp_code':False},{'otp_code':'12345'}]:assert (await helper.async_step(c,'verify',value))['errors']['base']=='terminals_input_invalid'
    client.terminal_verify.assert_not_awaited()

async def test_two_entries_keep_native_and_rest_terminal_scopes_independent(hass,hass_client,installation,enable_custom_integrations):
    import logging
    from pytest_homeassistant.common import MockConfigEntry
    from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
    from custom_components.my_verisure.coordinator import MyVerisureDataUpdateCoordinator
    from custom_components.my_verisure.core.api.management_client import ManagementClient
    first,_,owner,client=installation;prepare(owner,client)
    native=await open_read(hass,first)
    owned=hass.config_entries.flow._progress[native['flow_id']]._terminals_flow._dialogue.scope
    second=MockConfigEntry(domain=DOMAIN,state=ConfigEntryState.LOADED,data={'installation_id':'other'},options={'management_enabled':True});second.add_to_hass(hass)
    other=object.__new__(MyVerisureDataUpdateCoordinator)
    DataUpdateCoordinator.__init__(other,hass,logging.getLogger(__name__),name='invented terminals',config_entry=second)
    other.config_entry=second;other.installation_id='other';second.runtime_data=other
    other.async_login=AsyncMock(return_value=True);other.get_session_hash=Mock(return_value='other-session')
    other.data=deepcopy(owner.data);other.data['detailed_installation']['installation']['numinst']='other'
    other.composition_root=Mock();transport=Mock(spec=ManagementClient);other.composition_root.get.return_value=transport
    transport.terminal_request.return_value=roster(row(alias='Other invented alias'))
    assert await async_setup_component(hass,'config',{})
    config_entry_api.async_setup(hass);http=await hass_client();base='/api/config/config_entries/flow'
    menu=await (await http.post(base,json={'handler':DOMAIN,'entry_id':second.entry_id})).json();url=base+'/'+menu['flow_id']
    await http.post(url,json={'next_step_id':'terminals'})
    form=await (await http.post(url,json={'next_step_id':'terminals_read'})).json()
    second_scope=hass.config_entries.flow._progress[form['flow_id']]._terminals_flow._dialogue.scope
    with pytest.raises(ManagementError):owner.require_terminal_scope(second_scope)
    with pytest.raises(ManagementError):other.require_terminal_scope(owned)
    view=await (await http.post(url,json={'terminal_ref':'0'})).json()
    assert 'Other invented alias' in view['description_placeholders']['alias']
    assert transport.terminal_request.await_args.args[0].installation_id=='other'
    assert transport.terminal_request.await_count==client.terminal_request.await_count==1
    assert (await http.delete(url)).status==200;owner.require_terminal_scope(owned)
    assert (await hass.config_entries.flow.async_configure(native['flow_id'],{'terminal_ref':'0'}))['step_id']=='terminals_view'
    assert (await hass.config_entries.flow.async_configure(native['flow_id'],{}))['reason']=='terminals_closed'


async def test_missing_ack_in_actual_rest_aborts_before_code_field(hass,hass_client,installation,enable_custom_integrations):
    entry,_,c,client=installation;prepare(c,client)
    async def required(ctx,packet,guard):raise TerminalVerificationRequired(TerminalVerification.open(packet,blocked(packet)['errors'][0]['data'],now=hass.loop.time()))
    client.terminal_request.side_effect=required
    assert await async_setup_component(hass,'config',{})
    config_entry_api.async_setup(hass);http=await hass_client();base='/api/config/config_entries/flow'
    menu=await (await http.post(base,json={'handler':DOMAIN,'entry_id':entry.entry_id})).json();url=base+'/'+menu['flow_id']
    await http.post(url,json={'next_step_id':'terminals'})
    await http.post(url,json={'next_step_id':'terminals_read'})
    result=await (await http.post(url,json={'phone_id':'0'})).json()
    assert result['type']=='abort' and result['reason']=='terminals_unconfirmed' and 'otp_code' not in str(result)
    client.terminal_verify.assert_not_awaited()
