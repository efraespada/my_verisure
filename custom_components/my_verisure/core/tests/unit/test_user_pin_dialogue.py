"""PIN completion never claims secret-value verification or replays an accepted write."""

import asyncio
from dataclasses import replace
from unittest.mock import AsyncMock

import pytest

from custom_components.my_verisure.core.application.management import ManagementError
from custom_components.my_verisure.core.application.protected_user_pin import (
    PinProtocol, PinUserCollection, UserPinRequest, UserPinStatusLease, UserPinVerification, UserPinVerificationRequired,
)
from custom_components.my_verisure.core.application.user_pin import PinStatus, UserPinDispatch
from custom_components.my_verisure.core.application.user_pin_dialogue import UserPinDialogue
from custom_components.my_verisure.core.tests.unit.test_protected_user_pin import context, edit, original, scope


def collection(protocol, **changes):
    user = original(protocol)
    if protocol is PinProtocol.DEFAULT:
        value = user.values(); value.update(changes)
        user = type(user).parse(value)
    else:
        user = replace(user, **changes)
    return PinUserCollection(protocol, (user,))


def challenge(packet):
    return UserPinVerificationRequired(UserPinVerification.open(packet, {
        "auth-type": "otp", "auth-code": "10001", "auth-otp-hash": "synthetic-hash",
        "auth-phones": [{"id": 7, "phone": "******01"}],
    }, now=20))


@pytest.fixture(params=list(PinProtocol))
def harness(request):
    protocol = request.param
    owned = scope(protocol)
    replies, calls, clock, valid = [], [], [20.0], [True]
    before = AsyncMock()
    async def sleep(delay):
        clock[0] += delay
    class Port:
        async def reply(self, packet):
            value = replies.pop(0)
            if callable(value): value = value(packet)
            if isinstance(value, BaseException): raise value
            return value
        async def user_pin_request(self, ctx, packet, guard):
            guard(); calls.append(("request", packet.phase, packet.counter))
            return await self.reply(packet)
        async def user_pin_send_sms(self, ctx, packet, proof, choice, guard):
            guard(); calls.append(("send", packet.phase, packet.counter))
            proof.start_send(packet, choice, now=clock[0]); proof.mark_sent(packet, now=clock[0])
        async def user_pin_verify(self, ctx, packet, proof, code, guard):
            guard(); calls.append(("verify", packet.phase, packet.counter))
            proof.start_confirmation(packet, code, now=clock[0])
            return await self.reply(packet)
    port = Port()
    d = UserPinDialogue(owned, "change", clock=lambda: clock[0], sleep=sleep)
    async def run(command, value=None):
        def guard():
            d.require_live()
            if not valid[0]: raise ManagementError("Scope unavailable")
            owned.require(context(), "synthetic-session", protocol, now=clock[0], generation=0)
        await d.execute(command, context(), port, guard, before, value)
    intent = {"user": original(protocol).target.user_id if protocol is PinProtocol.DEFAULT
              else original(protocol).user_id, "pin": "0427"}
    return d, replies, calls, run, before, clock, valid, port, intent, protocol


async def test_immediate_confirmation_preserves_metadata_without_claiming_secret_readback(harness):
    d, replies, calls, run, before, *rest = harness; intent, protocol = rest[-2:]
    replies.extend([collection(protocol), collection(protocol), UserPinDispatch(None, True), collection(protocol)])
    await run("read"); await run("change", intent)
    assert d.state == "operation_confirmed" and d.accepted and d.operation_completed and d.preservation_checked
    assert d.collection is d.edit is d.pending is d.verification is None
    assert [phase for _, phase, _ in calls] == ["read", "preflight", "write", "readback"]
    before.assert_awaited_once()
    assert "0427" not in repr(d) and d.status_attempts == 0
    with pytest.raises(ManagementError): await run("change", intent)


async def test_reference_status_precedes_readback_and_never_resubmits_write(harness):
    d, replies, calls, run, _, _, _, _, intent, protocol = harness
    replies.extend([collection(protocol), collection(protocol), UserPinDispatch("synthetic-ref", False),
                    PinStatus.WAITING, PinStatus.COMPLETED, collection(protocol)])
    await run("read"); await run("change", intent)
    assert d.state == "operation_confirmed" and d.status_attempts == 2
    assert calls[-3:] == [("request", "status", 1), ("request", "status", 2), ("request", "readback", 0)]


@pytest.mark.parametrize("phase", ["read", "preflight", "write", "status", "readback"])
async def test_each_sms_phase_replays_only_its_original_packet(harness, phase):
    d, replies, calls, run, _, clock, _, _, intent, protocol = harness
    if phase == "read":
        replies.append(challenge); await run("read")
    else:
        replies.append(collection(protocol)); await run("read")
        replies.extend({"preflight": [challenge], "write": [collection(protocol), challenge],
            "status": [collection(protocol), UserPinDispatch("synthetic-ref", False), challenge],
            "readback": [collection(protocol), UserPinDispatch(None, True), challenge]}[phase])
        await run("change", intent)
    assert d.state == "phone" and d.pending.phase == phase
    await run("send", "0"); assert d.state == "code"
    clock[0] += 90  # Human wait is outside active status budget, inside scope lifetime.
    if phase == "read": replies.append(collection(protocol))
    elif phase == "preflight": replies.extend([collection(protocol), UserPinDispatch(None, True), collection(protocol)])
    elif phase == "write": replies.extend([collection(protocol), UserPinDispatch(None, True), collection(protocol)])
    elif phase == "status": replies.extend([PinStatus.COMPLETED, collection(protocol)])
    else: replies.append(collection(protocol))
    await run("verify", "012345")
    assert d.state == ("view" if phase == "read" else "operation_confirmed")
    assert sum(op in ("request", "verify") and p == "write" for op, p, _ in calls) <= 2
    if phase == "status":
        assert d.status_attempts == 2 and calls[-2] == ("verify", "status", 1)


async def test_local_cap_counts_every_status_wire_attempt_and_never_sends_sms_for_attempt_25(harness):
    d, replies, calls, run, _, _, _, _, intent, protocol = harness
    replies.extend([collection(protocol), collection(protocol), UserPinDispatch("synthetic-ref", False)])
    replies.extend([PinStatus.WAITING] * 23 + [challenge])
    await run("read")
    with pytest.raises(ManagementError): await run("change", intent)
    assert d.accepted and not d.operation_completed and d.state == "unconfirmed"
    assert d.status_attempts == 24 and not any(op == "send" for op, _, _ in calls)
    assert d.verification is None and d.pending is None


async def test_status_timeout_includes_transport_but_does_not_repeat_the_write(harness):
    d, replies, calls, run, _, clock, _, _, intent, protocol = harness
    def too_late(packet):
        clock[0] += 65
        return PinStatus.COMPLETED
    replies.extend([collection(protocol), collection(protocol), UserPinDispatch("synthetic-ref", False), too_late])
    await run("read")
    with pytest.raises(ManagementError): await run("change", intent)
    assert d.state == "unconfirmed" and d.accepted and not d.operation_completed
    assert calls[-1] == ("request", "status", 1)


async def test_nested_preflight_discards_entered_write_code_and_retains_exact_proof(harness):
    d, replies, calls, run, _, _, _, _, intent, protocol = harness
    replies.extend([collection(protocol), collection(protocol), challenge]); await run("read"); await run("change", intent)
    await run("send", "0"); old = d.verification
    replies.append(challenge); await run("verify", "012345")
    assert d.state == "phone" and d.pending.phase == "preflight" and d.verification is not old
    assert not any(op == "verify" for op, _, _ in calls)
    await run("send", "0"); replies.append(collection(protocol)); await run("verify", "123456")
    assert d.previous_write_sms and d.verification is old
    replies.extend([UserPinDispatch(None, True), collection(protocol)])
    await run("verify", "012345")
    assert d.state == "operation_confirmed" and old._request is None


async def test_cancellation_releases_all_private_state(harness):
    d, replies, _, run, _, _, _, _, intent, protocol = harness
    replies.extend([collection(protocol), collection(protocol), asyncio.CancelledError()]); await run("read")
    with pytest.raises(asyncio.CancelledError): await run("change", intent)
    assert d.state == "unconfirmed" and not d.busy and d.edit is d.collection is None


def test_invalid_scope_and_mode_cannot_open_a_dialogue():
    for owned, mode in [(None, "read"), (scope(PinProtocol.DEFAULT), None), (scope(PinProtocol.DEFAULT), "write")]:
        with pytest.raises(ManagementError): UserPinDialogue(owned, mode)


async def test_invalid_steps_are_recoverable_without_provider_calls(harness):
    d, replies, calls, run, _, _, _, _, intent, protocol = harness
    with pytest.raises(ManagementError): await run("verify", "012345")
    d.busy = True
    with pytest.raises(ManagementError): await run("read")
    d.busy = False
    replies.append(collection(protocol)); await run("read")
    for invalid in [None, {}, {**intent, "extra": True}, {**intent, "pin": "0000"}, {**intent, "user": "unknown"}]:
        with pytest.raises(ManagementError): await run("change", invalid)
    assert len(calls) == 1 and d.state == "view"
    d.mode = "read"
    with pytest.raises(ManagementError): await run("change", intent)
    d.mode = "change"; d.collection = None
    with pytest.raises(ManagementError): await run("change", intent)


@pytest.mark.parametrize("phase", ["read", "preflight", "write", "status", "readback"])
async def test_malformed_phase_result_closes_without_replay(harness, phase):
    d, replies, calls, run, _, _, _, _, intent, protocol = harness
    if phase == "read":
        replies.append(None)
        with pytest.raises(ManagementError): await run("read")
    else:
        replies.append(collection(protocol)); await run("read")
        replies.extend({"preflight": [collection(protocol, alias="changed")],
            "write": [collection(protocol), None],
            "status": [collection(protocol), UserPinDispatch("synthetic-ref", False), PinStatus.FAILED],
            "readback": [collection(protocol), UserPinDispatch(None, True), collection(protocol, alias="changed")]}[phase])
        with pytest.raises(ManagementError): await run("change", intent)
    assert d.state == "unconfirmed" and d.pending is d.edit is d.collection is None
    assert d.reason == ("conflict" if phase == "preflight" else "readback_unconfirmed" if phase == "readback" else "operation_unconfirmed")
    assert sum(p == "write" for _, p, _ in calls) <= 1


async def test_foreign_protocol_and_missing_target_cannot_complete_readback(harness):
    d, replies, _, run, _, _, _, _, _, protocol = harness
    other = PinProtocol.DEVICES if protocol is PinProtocol.DEFAULT else PinProtocol.DEFAULT
    replies.append(collection(other))
    with pytest.raises(ManagementError): await run("read")
    assert d.state == "unconfirmed"


async def test_invalid_phone_and_code_keep_current_sms_step_but_missing_ack_closes(harness):
    d, replies, calls, run, _, _, _, port, _, _ = harness
    replies.append(challenge); await run("read")
    for choice in [None, "unknown"]:
        with pytest.raises(ManagementError): await run("send", choice)
    assert d.state == "phone" and len(calls) == 1
    port.user_pin_send_sms = AsyncMock()
    with pytest.raises(ManagementError): await run("send", "0")
    assert d.state == "unconfirmed" and d.verification is None


async def test_invalid_code_is_recoverable_and_rechallenge_does_not_send_another_sms(harness):
    d, replies, calls, run, *_ = harness
    replies.append(challenge); await run("read"); await run("send", "0")
    for code in [None, "123", "１２３４５６"]:
        with pytest.raises(ManagementError): await run("verify", code)
    replies.append(challenge)
    with pytest.raises(ManagementError): await run("verify", "012345")
    assert d.state == "unconfirmed" and sum(op == "send" for op, _, _ in calls) == 1


@pytest.mark.parametrize("reply_kind", ["conflict", "invalid", "nested_close"])
async def test_resumed_write_rechecks_baseline_and_closes_every_held_challenge(harness, reply_kind):
    d, replies, calls, run, _, _, _, _, intent, protocol = harness
    replies.extend([collection(protocol), collection(protocol), challenge]); await run("read"); await run("change", intent)
    await run("send", "0"); old = d.verification
    if reply_kind == "nested_close":
        replies.append(challenge); await run("verify", "012345")
        current = d.verification; d.close()
        assert old._request is current._request is None and d.state == "closed"
    else:
        replies.append(None if reply_kind == "invalid" else collection(protocol, alias="changed"))
        with pytest.raises(ManagementError): await run("verify", "012345")
        assert d.state == "unconfirmed" and old._request is None
    assert not any(op == "verify" and phase == "write" for op, phase, _ in calls)


async def test_late_scope_loss_closes_newly_received_challenge(harness):
    d, replies, _, run, _, _, valid, _, _, _ = harness
    proofs = []
    def revoked(packet):
        error = challenge(packet); proofs.append(error.verification); valid[0] = False
        return error
    replies.append(revoked)
    with pytest.raises(ManagementError): await run("read")
    assert proofs[0]._request is None and d.state == "unconfirmed"


async def test_close_while_transport_is_pending_discards_result(harness):
    d, replies, _, run, _, _, _, _, _, protocol = harness
    def closed(packet):
        d.close(); return collection(protocol)
    replies.append(closed)
    with pytest.raises(ManagementError): await run("read")
    assert d.state == "closed" and d.collection is None


async def test_status_sms_replay_counts_as_attempt_24_with_identical_legacy_counter(harness):
    d, replies, calls, run, _, _, _, _, intent, protocol = harness
    replies.extend([collection(protocol), collection(protocol), UserPinDispatch("synthetic-ref", False)])
    replies.extend([PinStatus.WAITING] * 22 + [challenge])
    await run("read"); await run("change", intent)
    assert d.status_attempts == 23 and d.pending.counter == 23
    await run("send", "0"); replies.extend([PinStatus.COMPLETED, collection(protocol)])
    await run("verify", "012345")
    assert d.status_attempts == 24 and d.state == "operation_confirmed"
    assert calls[-2] == ("verify", "status", 23)


@pytest.mark.parametrize("clock_error", ["backwards", "timeout", "exhausted"])
async def test_status_budget_rejects_late_or_backward_clock_without_dispatching_more_work(harness, clock_error):
    d, _, calls, _, _, clock, _, _, _, protocol = harness
    work = AsyncMock(return_value=PinStatus.COMPLETED)
    if clock_error == "backwards":
        async def backwards(): clock[0] -= 1; return None
        work.side_effect = backwards
    elif clock_error == "timeout":
        d._status_remaining = 0.001
        async def blocked(): await asyncio.Event().wait()
        work.side_effect = blocked
    else: d._status_remaining = 0
    with pytest.raises((ManagementError, TimeoutError)): await d._budgeted(work, lambda: None)
    if clock_error == "exhausted": work.assert_not_awaited()
    assert calls == []


async def test_identity_and_bound_guards_reject_forged_continuations_before_work(harness):
    d, _, _, _, _, _, _, _, _, protocol = harness
    packet = UserPinRequest(d.scope, "read")
    with pytest.raises(ManagementError): d._accept(packet, collection(protocol))
    error = challenge(packet)
    with pytest.raises(ManagementError): d._challenge(error, lambda: None)
    assert error.verification._request is None
    intent = edit(protocol)
    d.edit = intent
    readback = UserPinRequest(d.scope, "readback", intent)
    d.pending = readback
    with pytest.raises(ManagementError): d._accept(readback, collection(protocol))
    d.status_attempts = 24
    status_packet = UserPinRequest(d.scope, "write", intent, original(protocol))
    poll = UserPinRequest(d.scope, "status", intent,
        status=UserPinStatusLease(status_packet, UserPinDispatch("synthetic-ref", False)), counter=24)
    work = AsyncMock()
    with pytest.raises(ManagementError): await d._request(poll, work, lambda: None)
    work.assert_not_awaited()


async def test_last_status_wait_stops_before_another_delay_or_transport(harness):
    d, replies, calls, run, _, clock, _, _, intent, protocol = harness
    replies.extend([collection(protocol), collection(protocol), UserPinDispatch("synthetic-ref", False)])
    replies.extend([PinStatus.WAITING] * 24)
    await run("read")
    with pytest.raises(ManagementError): await run("change", intent)
    assert d.status_attempts == 24 and clock[0] == 80 and calls[-1] == ("request", "status", 24)
