"""Private battery owner/context admission and per-entry serialized reads."""

# flake8: noqa: F811
from copy import deepcopy
from unittest.mock import AsyncMock

import pytest

from custom_components.my_verisure.core.application.battery_dialogue import BatteryDialogue
from custom_components.my_verisure.core.application.exceptions import MyVerisureError
from custom_components.my_verisure.core.application.management import ManagementError
from custom_components.my_verisure.core.application.protected_batteries import BatteryDelivery, BatteryHistory, BatteryRoster
from custom_components.my_verisure.management_websocket import management_catalog
from custom_components.my_verisure.tests.test_management_services import installation  # noqa:F401


def prepare(coordinator,client):
    coordinator.data['detailed_installation']['installation']['services'].append({'id_service':'66','active':True,'visible':True})
    rows=[{'idMant':'synthetic-case','alias':'<literal>','state':1,'remainingDays':0}]
    async def reply(context,packet,guard):
        assert coordinator._get_operation_state().lock.locked();guard()
        if packet.phase=='delivery':return BatteryDelivery.parse(packet,{'res':'OK','maintenanceId':'synthetic-case','courierCompany':None})
        if packet.phase=='history':return BatteryHistory.parse(packet,{'tracking':[{'date':None,'status':'IN_PREPARATION'}]})
        return BatteryRoster.parse(packet.scope,{'res':'OK','DIYList':deepcopy(rows),'noDigitalDIYList':[]})
    client.battery_request=AsyncMock(side_effect=reply);client.battery_send_sms=AsyncMock();client.battery_verify=AsyncMock(side_effect=reply)
    return BatteryDialogue(coordinator.open_battery_scope(),clock=coordinator.hass.loop.time)


async def test_local_selection_back_and_one_login_per_remote_read_chain(hass,installation):
    entry,_,c,client=installation;d=prepare(c,client);before=deepcopy(c.data),dict(entry.options)
    await c.async_battery_dialogue(d,'read');await c.async_battery_dialogue(d,'select','0')
    assert c.async_login.await_count==1 and client.battery_request.await_count==1
    await c.async_battery_dialogue(d,'delivery')
    assert c.async_login.await_count==2 and client.battery_request.await_count==3
    await c.async_battery_dialogue(d,'back')
    assert c.async_login.await_count==2 and (c.data,dict(entry.options))==before
    assert 'batteries' in management_catalog(hass,entry.entry_id)['selected']['private_actions']


@pytest.mark.parametrize('loss',['disabled','stale','service','role','session','runtime','login'])
async def test_current_owner_grants_session_and_login_loss_prevent_query(hass,installation,loss):
    entry,_,c,client=installation;d=prepare(c,client)
    if loss=='disabled':hass.config_entries.async_update_entry(entry,options={})
    elif loss=='stale':c.last_update_success=False
    elif loss=='service':c.data['detailed_installation']['installation']['services']=[]
    elif loss=='role':c.data['detailed_installation']['installation']['role']='ADMIN'
    elif loss=='session':c.get_session_hash.return_value='other'
    elif loss=='runtime':entry.runtime_data=None
    else:c.async_login.return_value=False
    with pytest.raises(MyVerisureError):await c.async_battery_dialogue(d,'read')
    assert d.state=='closed' and d.collection is None
    client.battery_request.assert_not_awaited()


async def test_shared_entry_lock_rejects_competing_work_and_scope_is_released(hass,installation):
    _,_,c,client=installation;d=prepare(c,client)
    c.release_battery_scope(d.scope)
    c.release_battery_scope(d.scope)
    with pytest.raises(ManagementError):await c.async_battery_dialogue(d,'read')
    with pytest.raises(ManagementError):await c.async_battery_dialogue(None,'read')
    d=BatteryDialogue(c.open_battery_scope(),clock=hass.loop.time)
    async with c._get_operation_state().lock:
        with pytest.raises(ManagementError):await c.async_battery_dialogue(d,'read')
    assert d.state=='new'
    await c.async_battery_dialogue(d,'read')
    assert not c._get_operation_state().lock.locked()
