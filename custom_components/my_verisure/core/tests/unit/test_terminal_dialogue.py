"""One read, explicit SMS and private cancellation; no terminal trust mutation."""

import asyncio
from unittest.mock import AsyncMock,Mock

import pytest

from custom_components.my_verisure.core.application.management import ManagementError
from custom_components.my_verisure.core.application.terminal_dialogue import TerminalDialogue
from custom_components.my_verisure.core.application.trusted_terminals import TerminalAuthority,TerminalRequest,TerminalVerification,TerminalVerificationRequired
from .test_trusted_terminals import context,roster,row
from .test_trusted_terminals_client import blocked


def setup():
    dialogue=TerminalDialogue(TerminalAuthority().open(context(),'session',now=10))
    repository=Mock();repository.terminal_request=AsyncMock(return_value=roster(row()))
    repository.terminal_send_sms=AsyncMock();repository.terminal_verify=AsyncMock(return_value=roster())
    return dialogue,repository,Mock()


async def test_read_is_single_explicit_query_and_close_erases_private_roster():
    d,r,g=setup();await d.execute('read',context(),r,g)
    assert d.state=='view' and d.roster.devices[0].details()['alias']=='<b>literal</b>'
    r.terminal_request.assert_awaited_once();assert d.pending is None
    d.close();d.close();assert d.roster is None and d.state=='closed'
    with pytest.raises(ManagementError):await d.execute('read',context(),r,g)
    with pytest.raises(ManagementError):TerminalDialogue(None)


async def challenged():
    d,r,g=setup()
    async def blocked_read(ctx,packet,guard):
        raise TerminalVerificationRequired(TerminalVerification.open(packet,blocked(packet)['errors'][0]['data'],now=20))
    r.terminal_request.side_effect=blocked_read;await d.execute('read',context(),r,g)
    return d,r,g


async def test_phone_ack_code_same_packet_and_no_extra_read():
    d,r,g=await challenged();packet=d.pending;proof=d.verification
    assert d.state=='phone'
    async def send(ctx,request,verification,choice,guard):
        assert request is packet and verification is proof
        verification.start_send(request,choice,now=20);verification.mark_sent(request,now=20)
    r.terminal_send_sms.side_effect=send
    await d.execute('send',context(),r,g,'0');assert d.state=='code'
    await d.execute('verify',context(),r,g,'001234')
    assert d.state=='view' and d.roster.devices==() and d.verification is None and proof._request is None
    assert r.terminal_verify.await_args.args[1] is packet and r.terminal_request.await_count==1


@pytest.mark.parametrize('bad',[None,'99',{},False])
async def test_wrong_choice_does_not_send_or_drop_current_challenge(bad):
    d,r,g=await challenged()
    with pytest.raises(ManagementError):await d.execute('send',context(),r,g,bad)
    assert d.state=='phone';r.terminal_send_sms.assert_not_awaited()


async def test_missing_ack_cannot_open_code_and_erases_challenge():
    d,r,g=await challenged();proof=d.verification
    with pytest.raises(ManagementError):await d.execute('send',context(),r,g,'0')
    assert d.state=='closed' and proof._request is None


@pytest.mark.parametrize('command,value',[('read',None),('verify','001234'),('send',None),('change',{})])
async def test_invalid_phase_never_fetches_or_sends_again(command,value):
    d,r,g=await challenged();r.terminal_request.reset_mock()
    with pytest.raises(ManagementError):await d.execute(command,context(),r,g,value)
    r.terminal_request.assert_not_awaited();r.terminal_verify.assert_not_awaited()


@pytest.mark.parametrize('error',[ValueError('PRIVATE'),asyncio.CancelledError()])
async def test_failure_and_cancellation_release_busy_and_private_references(error):
    d,r,g=setup();r.terminal_request.side_effect=error
    with pytest.raises(type(error)):await d.execute('read',context(),r,g)
    assert d.state=='closed' and d.pending is d.roster is d.verification is None and not d.busy


async def test_busy_reentrant_and_late_result_cannot_reopen_closed_roster():
    d,r,g=setup();gate=asyncio.Event();started=asyncio.Event()
    async def delayed(*args):started.set();await gate.wait();return roster(row())
    r.terminal_request.side_effect=delayed
    task=asyncio.create_task(d.execute('read',context(),r,g));await started.wait()
    with pytest.raises(ManagementError):await d.execute('read',context(),r,g)
    d.close();gate.set()
    with pytest.raises(ManagementError):await task
    assert d.roster is None and d.state=='closed'


async def test_foreign_or_late_challenge_is_closed_instead_of_adopted():
    for late in [False,True]:
        d,r,g=setup();foreign=TerminalRequest(d.scope)
        proof=TerminalVerification.open(foreign,blocked(foreign)['errors'][0]['data'],now=20)
        async def failure(*args):
            if late:g.side_effect=ManagementError('expired')
            raise TerminalVerificationRequired(proof)
        r.terminal_request.side_effect=failure
        with pytest.raises(ManagementError):await d.execute('read',context(),r,g)
        assert proof._request is None and d.verification is None and d.state=='closed'


async def test_bad_result_is_not_a_private_roster():
    d,r,g=setup();r.terminal_request.return_value={}
    with pytest.raises(ManagementError):await d.execute('read',context(),r,g)
    assert d.state=='closed'
