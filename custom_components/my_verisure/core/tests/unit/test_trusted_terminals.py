"""Private terminal data and authority use invented identities and raw metadata."""

from dataclasses import replace

import pytest

from custom_components.my_verisure.core.application.management import ManagementContext, ManagementError
from custom_components.my_verisure.core.application.trusted_terminals import (
    TerminalAuthority, TerminalRequest, TerminalRoster, TerminalScope,
    TerminalVerification, terminals_available,
)


def context(**changes):
    return replace(ManagementContext('invented-installation', 'SDVFAST', 'caps', {'93': {}}), **changes)


def row(**changes):
    return {'uuid': 'invented-device', 'alias': '<b>literal</b>', 'name': '', 'brand': None,
            'OSVersion': 'invented-os', 'status': 'UNRECOGNIZED', 'biometric': False,
            'timeStampLastAccess': 0, 'authorizationDate': None, 'expirationDate': 'unparsed', **changes}


def roster(*rows):
    return TerminalRoster.parse({'res': 'OK', 'devices': list(rows)})


def test_read_keeps_unknown_empty_false_zero_and_does_not_infer_trust_or_current_device():
    value = roster(row(), row(uuid='other', alias='<b>literal</b>', biometric=None))
    assert value.devices is not None and len(value.devices) == 2
    detail = value.devices[0].details()
    assert detail == {k:v for k,v in row().items() if k != 'uuid'}
    assert 'uuid' not in detail and detail['biometric'] is False and detail['timeStampLastAccess'] == 0
    assert 'invented-device' not in repr(value) and 'literal' not in repr(value)
    assert roster().devices == ()
    assert TerminalRoster.parse({'res':'OK','devices':None}).devices is None
    assert roster(row(status=True, biometric=0, authorizationDate=1.5)).devices[0].details()['authorizationDate'] == 1.5


@pytest.mark.parametrize('bad', [None, [], {}, {'res':'KO','devices':[]}, {'res':'OK'}, {'res':'OK','devices':{}}, {'res':'OK','devices':[None]}, {'res':'OK','devices':[{}]}])
def test_bad_collection_never_becomes_an_empty_authorized_list(bad):
    with pytest.raises(ManagementError, match='unavailable'): TerminalRoster.parse(bad)


@pytest.mark.parametrize('field,value', [('uuid',None),('uuid',''),('uuid','x'*129),('alias','x'*129),('brand',7),('name','\n'),('status',{}),('biometric',[]),('expirationDate',True),('authorizationDate',float('nan')),('timeStampLastAccess',2**53+1),('timeStampLastAccess',10**1000)])
def test_bad_row_field_is_private_and_bounded(field,value):
    with pytest.raises(ManagementError, match='unavailable'):roster(row(**{field:value}))


def test_duplicate_ids_missing_fields_and_oversize_payload_fail_without_partial_roster():
    for value in [row(), row()]: assert value['uuid']
    with pytest.raises(ManagementError):roster(row(),row())
    bad=row();del bad['name']
    with pytest.raises(ManagementError):roster(bad)
    with pytest.raises(ManagementError):roster(*(row(uuid=str(i)) for i in range(257)))
    with pytest.raises(ManagementError):TerminalRoster.parse({'res':'OK','devices':[],'unrequested':'x'*(2**20)})
    with pytest.raises(ManagementError):TerminalRoster.parse({'res':'OK','devices':[], 'unrequested': object()})


@pytest.mark.parametrize('bad', [None,{},context(services={}),context(installation_id=''),context(panel='UNKNOWN'),context(capabilities=''),context(capabilities='x'*16385),context(installation_id='x'*129)])
def test_only_positive_typed_supported_context_is_eligible(bad):
    assert not terminals_available(bad)
    with pytest.raises(ManagementError):TerminalAuthority().open(bad,'session',now=10)


def test_scope_registration_expiry_precision_and_context_binding():
    authority=TerminalAuthority();scope=authority.open(context(),'session',now=212.0007)
    assert isinstance(scope,TerminalScope) and 'session' not in repr(scope)
    authority.require(scope,context(),'session',now=scope.deadline-0.01)
    scope.require_context(context(),'session')
    for ctx,session,now in [(context(panel='SDVECU'),'session',213),(context(),'other',213),(context(),'session',scope.deadline),(context(),'session',211)]:
        with pytest.raises(ManagementError):authority.require(scope,ctx,session,now=now)
    with pytest.raises(ManagementError):scope.require_context(context(),'other')
    with pytest.raises(ManagementError):authority.require(replace(scope),context(),'session',now=213)
    with pytest.raises(ManagementError):TerminalAuthority().require(scope,context(),'session',now=213)
    authority.release(scope);authority.release(scope)
    with pytest.raises(ManagementError):authority.require(scope,context(),'session',now=213)


@pytest.mark.parametrize('bad',[False,None,float('inf'),-1,10**16])
def test_bad_clock_is_not_a_lease(bad):
    with pytest.raises(ManagementError):TerminalAuthority().open(context(),'session',now=bad)


@pytest.mark.parametrize('session',[None,False,'','x'*16385,'\n'])
def test_session_must_be_a_bounded_private_binding(session):
    with pytest.raises(ManagementError):TerminalAuthority().open(context(),session,now=10)


def test_scope_budget_and_pruning_do_not_retain_old_forms():
    authority=TerminalAuthority()
    scopes=[authority.open(context(),'session',now=10) for _ in range(64)]
    with pytest.raises(ManagementError):authority.open(context(),'session',now=10)
    authority.release(scopes[0]);authority.open(context(),'session',now=11)
    scope=authority.open(context(),'session',now=312)
    authority.require(scope,context(),'session',now=313)
    with pytest.raises(ManagementError):authority.require(None,context(),'session',now=313)


def test_terminal_request_is_read_only_and_sms_cannot_borrow_a_replaced_packet():
    scope=TerminalAuthority().open(context(),'session',now=10)
    packet=TerminalRequest(scope)
    assert packet.root=='xSGetTrustedDevices' and packet.variables=={}
    with pytest.raises(ManagementError):TerminalRequest(None)
    verification=TerminalVerification.open(packet,{'auth-type':'OTP','auth-code':'10001','auth-otp-hash':'invented-hash','auth-phones':[{'id':7,'phone':'******12'}]},now=20)
    assert verification.choices=={'0':'••••12'}
    with pytest.raises(ManagementError):verification.start_confirmation(packet,'001234',now=20)
    with pytest.raises(ManagementError):verification.start_send(TerminalRequest(scope),'0',now=20)
    verification.start_send(packet,'0',now=20);verification.mark_sent(packet,now=21)
    assert verification.sms_acknowledged
    assert '001234' in verification.start_confirmation(packet,'001234',now=22)
    assert verification._request is None
