"""Private terminal HA admission uses invented sessions and no household reads."""

# flake8: noqa: F811

from copy import deepcopy
from unittest.mock import AsyncMock

import pytest

from custom_components.my_verisure.core.application.exceptions import MyVerisureError
from custom_components.my_verisure.core.application.management import ManagementError
from custom_components.my_verisure.core.application.terminal_dialogue import TerminalDialogue
from custom_components.my_verisure.core.application.trusted_terminals import TerminalVerification, TerminalVerificationRequired
from custom_components.my_verisure.core.tests.unit.test_trusted_terminals import roster,row
from custom_components.my_verisure.core.tests.unit.test_trusted_terminals_client import blocked
from custom_components.my_verisure.management_websocket import management_catalog
from custom_components.my_verisure.tests.test_management_services import installation  # noqa:F401


def grant(coordinator):
    coordinator.data['detailed_installation']['installation']['services'].append({'id_service':'93','active':True,'visible':True})


def prepare(coordinator,client):
    grant(coordinator)
    client.terminal_request=AsyncMock(return_value=roster(row()))
    client.terminal_send_sms=AsyncMock();client.terminal_verify=AsyncMock(return_value=roster())
    return TerminalDialogue(coordinator.open_terminal_scope())


async def test_scope_and_catalog_are_local_then_one_serialized_private_read(hass,installation):
    entry,_,c,client=installation;d=prepare(c,client)
    assert 'terminals' in management_catalog(hass,entry.entry_id)['selected']['private_actions']
    before=deepcopy(c.data),dict(entry.options)
    client.terminal_request.assert_not_awaited()
    async def read(context,packet,guard):
        assert c._get_operation_state().lock.locked();guard();return roster(row())
    client.terminal_request.side_effect=read
    await c.async_terminal_dialogue(d,'read')
    assert d.state=='view' and (c.data,dict(entry.options))==before
    c.async_login.assert_awaited_once();assert not c._get_operation_state().lock.locked()
    assert 'invented-device' not in str(management_catalog(hass,entry.entry_id))
    c.release_terminal_scope(d.scope);c.release_terminal_scope(d.scope)
    with pytest.raises(ManagementError):c.require_terminal_scope(d.scope)


@pytest.mark.parametrize('loss',['disabled','stale','service','role','session','runtime','login'])
async def test_revoked_scope_or_login_never_queries_or_retains_a_roster(hass,installation,loss):
    entry,_,c,client=installation;d=prepare(c,client)
    if loss=='disabled':hass.config_entries.async_update_entry(entry,options={})
    elif loss=='stale':c.last_update_success=False
    elif loss=='service':c.data['detailed_installation']['installation']['services']=[]
    elif loss=='role':c.data['detailed_installation']['installation']['role']='ADMIN'
    elif loss=='session':c.get_session_hash.return_value='other'
    elif loss=='runtime':entry.runtime_data=None
    else:c.async_login.return_value=False
    with pytest.raises(MyVerisureError):await c.async_terminal_dialogue(d,'read')
    assert d.state=='closed';client.terminal_request.assert_not_awaited()


async def test_busy_or_invalid_dialogue_does_not_disrupt_an_existing_form(hass,installation):
    _,_,c,client=installation;d=prepare(c,client)
    with pytest.raises(ManagementError):await c.async_terminal_dialogue(None,'read')
    async with c._get_operation_state().lock:
        with pytest.raises(ManagementError):await c.async_terminal_dialogue(d,'read')
    assert d.state=='new'
    await c.async_terminal_dialogue(d,'read');assert d.state=='view'


async def test_sms_human_wait_releases_lock_then_same_packet_resumes(hass,installation):
    _,_,c,client=installation;d=prepare(c,client)
    async def read(context,packet,guard):
        raise TerminalVerificationRequired(TerminalVerification.open(packet,blocked(packet)['errors'][0]['data'],now=hass.loop.time()))
    client.terminal_request.side_effect=read
    await c.async_terminal_dialogue(d,'read');packet=d.pending
    assert d.state=='phone' and not c._get_operation_state().lock.locked()
    async def send(context,request,proof,choice,guard):
        guard();assert request is packet
        proof.start_send(request,choice,now=hass.loop.time());proof.mark_sent(request,now=hass.loop.time())
    client.terminal_send_sms.side_effect=send
    await c.async_terminal_dialogue(d,'send','0');assert d.state=='code'
    await c.async_terminal_dialogue(d,'verify','001234')
    assert d.state=='view' and client.terminal_verify.await_args.args[1] is packet
    assert c.async_login.await_count==3
