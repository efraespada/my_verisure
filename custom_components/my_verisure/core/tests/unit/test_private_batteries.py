"""Private battery observations never authorize a physical procedure."""

from dataclasses import replace

import pytest

from custom_components.my_verisure.core.application.management import ManagementContext, ManagementError
from custom_components.my_verisure.core.application.protected_batteries import (
    BatteryAuthority, BatteryDelivery, BatteryEvent, BatteryHistory, BatteryRequest,
    BatteryRoster, BatterySnapshot, batteries_available,
)


def context():
    return ManagementContext('synthetic-installation', 'SDVFAST', 'synthetic-capability', {'66': {}})


def test_fixed_read_contract_excludes_foreign_or_ineligible_cases():
    scope = BatteryAuthority().open(context(), 'synthetic-session', now=1)
    roster = BatteryRoster.parse(scope, {'res': 'OK', 'DIYList': [
        {'idMant': 'synthetic-case', 'state': 1, 'remainingDays': 0, 'alias': '<literal>'},
    ], 'noDigitalDIYList': []})
    selected = roster.tasks[0]
    assert selected.details() == {'alias': '<literal>', 'state': 1, 'remainingDays': 0}
    assert roster.non_digital_count == 0
    assert roster.eligible(selected)
    assert BatteryRequest(scope, 'delivery', selected).variables == {'maintenanceId': 'synthetic-case'}
    with pytest.raises(ManagementError):
        BatteryRequest(scope, 'order', selected)


def test_duplicate_identity_remains_readable_but_has_no_shipment_authority():
    scope = BatteryAuthority().open(context(), 'synthetic-session', now=1)
    roster = BatteryRoster.parse(scope, {'res': 'OK', 'DIYList': [
        {'idMant': 'synthetic-case', 'state': 1}, {'idMant': 'synthetic-case', 'state': 1},
    ]})
    assert len(roster.tasks) == 2
    assert not roster.eligible(roster.tasks[0])
    assert roster.find('synthetic-case') is None


def test_tracking_requires_returned_identity_and_ignores_private_fields():
    scope = BatteryAuthority().open(context(), 'synthetic-session', now=1)
    row = BatteryRoster.parse(scope, {'res': 'OK', 'DIYList': [{'idMant': 'synthetic-case', 'state': 1}]}).tasks[0]
    packet = BatteryRequest(scope, 'delivery', row)
    with pytest.raises(ManagementError):
        BatteryDelivery.parse(packet, {'res': 'OK', 'maintenanceId': 'foreign-case'})
    assert BatteryDelivery.parse(packet, {
        'res': 'OK', 'maintenanceId': 'synthetic-case', 'courierCompany': None,
        'address': 'not projected', 'trackingToken': 'not projected',
    }).details() == {'courierCompany': None}


def scope():
    return BatteryAuthority().open(context(), 'synthetic-session', now=1)


def snapshot(s, **values):
    return BatterySnapshot.parse(s, {'idMant': 'synthetic-case', 'state': 1, **values})


@pytest.mark.parametrize('state', [-1, 0, 1, 2, 3, 4, 5, 6, 8, 7, None, False, True, 1.0, '1'])
def test_every_official_state_and_unknown_types_keep_read_and_tracking_distinct(state):
    s = scope()
    row = snapshot(s, state=state)
    assert row.details()['state'] is state
    expected_names = {-1:'PRE_DIY',0:'PROCESSING',1:'SENT',2:'TIMEOUT',3:'RECEIVED',4:'MAINTENANCE_ENDED',5:'REMOTE_ASSISTANCE_REQUIRED',6:'ASSISTANCE_SCHEDULED',8:'PENDING_VALIDATION'}
    assert row.state_name == (expected_names.get(state) if type(state) is int else None)
    assert row.trackable is (type(state) is int and state in (1, 2, 3))
    if not row.trackable:
        with pytest.raises(ManagementError):
            BatteryRequest(s, 'delivery', row)


@pytest.mark.parametrize('ctx', [None, {}, replace(context(), installation_id=''), replace(context(), panel='UNKNOWN'),
                                 replace(context(), capabilities=''), replace(context(), services={}),
                                 replace(context(), installation_id=' '), replace(context(), services=None)])
def test_positive_context_and_service_are_required(ctx):
    assert not batteries_available(ctx)
    with pytest.raises(ManagementError):
        BatteryAuthority().open(ctx, 'synthetic-session', now=1)


@pytest.mark.parametrize('session', [None, '', ' ', 'x'*16385, 'line\n'])
def test_session_binding_rejects_unusable_material(session):
    with pytest.raises(ManagementError):
        BatteryAuthority().open(context(), session, now=1)


def test_registry_identity_expiry_capacity_release_and_context_changes():
    a = BatteryAuthority()
    s = a.open(context(), 'synthetic-session', now=1)
    a.require(s, context(), 'synthetic-session', now=1)
    for candidate in (None, replace(s)):
        with pytest.raises(ManagementError):
            a.require(candidate, context(), 'synthetic-session', now=1)
    for ctx, session in ((None, 'synthetic-session'), (replace(context(), installation_id='other'), 'synthetic-session'),
                         (replace(context(), services={}), 'synthetic-session'), (context(), 'different')):
        with pytest.raises(ManagementError):
            a.require(s, ctx, session, now=1)
    with pytest.raises(ManagementError):
        a.require(s, context(), 'synthetic-session', now=0)
    a.release(None)
    a.release(replace(s))
    a.require(s, context(), 'synthetic-session', now=300.999)
    a.release(s)
    with pytest.raises(ManagementError):
        a.require(s, context(), 'synthetic-session', now=2)
    pool = [a.open(context(), 'synthetic-session', now=1) for _ in range(64)]
    with pytest.raises(ManagementError):
        a.open(context(), 'synthetic-session', now=1)
    with pytest.raises(ManagementError):
        a.require(pool[0], context(), 'synthetic-session', now=301)
    a.open(context(), 'synthetic-session', now=301)


@pytest.mark.parametrize('fields', [{'binding':None}, {'binding':'invalid'}, {'instance':None}, {'instance':'invalid'},
                                    {'installation_id':''}, {'deadline':302}, {'opened_at':False}])
def test_scope_constructor_cannot_widen_or_remove_binding(fields):
    with pytest.raises(ManagementError):
        replace(scope(), **fields)


@pytest.mark.parametrize('value', [None, [], {'res':'WAIT'}, {'res':'OK','DIYList':{}},
                                  {'res':'OK','DIYList':[{}]*257}, {'res':'OK','DIYList':[None]},
                                  {'res':'OK','noDigitalDIYList':{}}, {'res':'OK','noDigitalDIYList':[{}]*257},
                                  {'res':'OK','noDigitalDIYList':[False]}, {'res':'OK','unexpected':object()},
                                  {'res':'OK','unexpected':'x'*2**20}])
def test_malformed_or_unbounded_rosters_do_not_become_empty(value):
    with pytest.raises(ManagementError):
        BatteryRoster.parse(scope(), value)


def test_missing_null_empty_and_non_digital_only_remain_distinct():
    s = scope()
    for raw in ({'res':'OK'}, {'res':'OK','DIYList':None,'noDigitalDIYList':None}):
        roster = BatteryRoster.parse(s, raw)
        assert roster.tasks is None and roster.non_digital_count is None
        assert roster.find('missing') is None and not roster.eligible(None)
    roster = BatteryRoster.parse(s, {'res':'OK','DIYList':[],'noDigitalDIYList':[{'idMant':'not-retained'}]})
    assert roster.tasks == () and roster.non_digital_count == 1
    row = snapshot(s, idMant=None, alias=None, remainingDays=False)
    assert row.identity is None and not row.trackable
    assert row.details() == {'alias':None,'state':1,'remainingDays':False}


@pytest.mark.parametrize('details', [[], (('unknown','value'),), (('state',1),('state',1)), (('alias',),),
                                    (('alias','x'*257),), (('state',float('inf')),), (('state',2**53),),
                                    (([],1),), (('name',{}),), (('state',1),)*5])
def test_snapshot_constructor_is_bounded_and_whitelisted(details):
    with pytest.raises(ManagementError):
        BatterySnapshot(scope(), 'synthetic-case', details)


def test_snapshot_and_roster_cannot_import_foreign_scope_or_untyped_values():
    s = scope()
    with pytest.raises(ManagementError):
        BatterySnapshot(None, None, ())
    with pytest.raises(ManagementError):
        BatterySnapshot(s, 1, ())
    with pytest.raises(ManagementError):
        BatterySnapshot(s, 'invalid id', ())
    for rows in ([snapshot(s)], (None,), (snapshot(scope()),), (snapshot(s),)*257):
        with pytest.raises(ManagementError):
            BatteryRoster(s, rows)
    with pytest.raises(ManagementError):
        BatteryRoster(None, ())
    for count in (True, -1, 257):
        with pytest.raises(ManagementError):
            BatteryRoster(s, (), count)
    for scalar in (False, None, 0, 1.5, 'literal', ''):
        assert snapshot(s, name=scalar).details()['name'] is scalar


@pytest.mark.parametrize('phase,target', [('check','delivery'),('check','history'),('recheck','delivery'),('delivery',None),('history',None)])
def test_nominal_packets_have_only_fixed_scoped_read_variables(phase,target):
    s=scope();row=snapshot(s);packet=BatteryRequest(s,phase,row,target)
    assert packet.root == ('xSDiyGetBatteriesTracking' if phase=='delivery' else 'xSDiyGetBatteriesTrackingDetails' if phase=='history' else 'xSDiyList')
    assert packet.variables == ({'maintenanceId':'synthetic-case'} if phase in ('delivery','history') else {})
    assert BatteryRequest(s,'list').variables == {}


@pytest.mark.parametrize('phase,original,target', [('list',True,None),('list',False,'delivery'),('check',True,None),
                                                 ('delivery',True,'history'),('history',False,None),('order',True,None)])
def test_requests_cannot_widen_phases_or_add_arguments(phase,original,target):
    s=scope()
    with pytest.raises(ManagementError):
        BatteryRequest(s,phase,snapshot(s) if original else None,target)


def test_request_cannot_reuse_another_installations_snapshot():
    s=scope()
    with pytest.raises(ManagementError):
        BatteryRequest(None,'list')
    with pytest.raises(ManagementError):
        BatteryRequest(s,'delivery',snapshot(scope()))


@pytest.mark.parametrize('value', [None, {'res':'WAIT','maintenanceId':'synthetic-case'}, {'res':'OK'},
                                  {'res':'OK','maintenanceId':'synthetic-case','courierCompany':[]},
                                  {'res':'OK','maintenanceId':'synthetic-case','deliveryDeadlineDate':'x'*257}])
def test_delivery_rejects_unconfirmed_unidentified_or_invalid_metadata(value):
    s=scope()
    with pytest.raises(ManagementError):
        BatteryDelivery.parse(BatteryRequest(s,'delivery',snapshot(s)),value)


def test_history_has_no_identity_or_res_in_its_contract_and_ignores_links():
    s=scope();packet=BatteryRequest(s,'history',snapshot(s))
    for rows in (None,[]):
        result=BatteryHistory.parse(packet,{'tracking':rows})
        assert result.events == (None if rows is None else ())
    assert BatteryHistory.parse(packet,{}).events is None
    result=BatteryHistory.parse(packet,{'tracking':[{'date':None,'status':'INCIDENT','incident':'ABSENT','trackingUrl':'not-retained'}]})
    assert result.events[0].details()=={'date':None,'status':'INCIDENT','incident':'ABSENT'}
    with pytest.raises(ManagementError):
        BatteryHistory.parse(BatteryRequest(s,'list'),{})
    with pytest.raises(ManagementError):
        BatteryDelivery.parse(BatteryRequest(s,'list'),{})
    for cls in (BatteryDelivery,BatteryHistory):
        for bad_scope,bad_id in ((None,'case'),(s,None),(s,'bad id')):
            with pytest.raises(ManagementError):
                cls(bad_scope,bad_id,())
    for events in ([BatteryEvent(())], (None,), (BatteryEvent(()),)*257):
        with pytest.raises(ManagementError):
            BatteryHistory(s,'case',events)
    for raw in ({'res':'ERROR'},{'tracking':{}},{'tracking':[{}]*257},{'tracking':[None]},{'tracking':[{'status':{}}]}):
        with pytest.raises(ManagementError):
            BatteryHistory.parse(packet,raw)
