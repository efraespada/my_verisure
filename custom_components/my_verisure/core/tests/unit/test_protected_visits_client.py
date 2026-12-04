"""Fixed visit packets and phase-owned ordinary OTP; no provider connection."""

import asyncio
from copy import deepcopy
import json
from unittest.mock import Mock

import pytest

from custom_components.my_verisure.core.api import management_queries as q
from custom_components.my_verisure.core.api.protected_visits_client import ProtectedVisitsClient
from custom_components.my_verisure.core.application.exceptions import (
    MyVerisureAuthenticationError, MyVerisureServiceBlockedError,
)
from custom_components.my_verisure.core.application.management import ManagementError
from custom_components.my_verisure.core.application.protected_visits import (
    VisitCapacity, VisitInterventionRequired, VisitRequest, VisitRoster,
    VisitVerification, VisitVerificationRequired, VisitWriteAccepted,
)
from .test_private_visits import packet, raw


PHASES = ("read", "capacity", "preflight", "preflight_slots", "write", "readback")


def body(request):
    if request.phase == "write":
        return {"res": "OK"}
    if request.phase in ("capacity", "preflight_slots"):
        return {"res": "OK", "maintenance": {"highPrio": [{"date": "2027-01-09", "slot": "9-13"}], "lowPrio": []}}
    return {"res": "OK", "maintenances": [raw()]}


def response(request):
    return {"data": {request.root: body(request)}}


def challenge(request, **changes):
    return {"data": {request.root: None}, "errors": [{"name": "SecurityError", "path": [request.root], "data": {
        "auth-type": "otp", "auth-code": "10001", "auth-otp-hash": "invented-hash",
        "auth-phones": [{"id": 7, "phone": "******01"}], **changes,
    }}]}


@pytest.fixture
def wire():
    calls, replies, now = [], [], [20.0]
    guard = Mock()
    async def send(query, values, *, security, deadline, guard):
        guard()
        calls.append((query, deepcopy(values), security, deadline))
        value = replies.pop(0)
        if callable(value):
            value = value()
        if isinstance(value, BaseException):
            raise value
        return value
    return ProtectedVisitsClient(send, lambda: now[0]), calls, replies, guard, now


@pytest.mark.parametrize("phase", PHASES)
async def test_fixed_packet_does_one_request_and_never_promotes_ack_to_confirmation(wire, phase):
    client, calls, replies, guard, _ = wire
    request = packet(phase)
    replies.append(response(request))
    result = await client.request(request, guard)
    expected = VisitWriteAccepted if phase == "write" else VisitCapacity if phase in ("capacity", "preflight_slots") else VisitRoster
    assert isinstance(result, expected) and result.scope is request.scope
    assert calls == [(getattr(q, {"read": "MAINTENANCE", "capacity": "MAINTENANCE_SLOTS", "preflight": "MAINTENANCE", "preflight_slots": "MAINTENANCE_SLOTS", "write": "SCHEDULE_MAINTENANCE", "readback": "MAINTENANCE"}[phase]), request.variables, None, 320)]
    assert guard.call_count >= 2
    assert all(field not in calls[0][0].fields for field in ("technicianUrl", "address", "creationDate"))
    assert calls[0][0].mutation is (phase == "write")


async def test_cancel_uses_separate_exact_document(wire):
    client, calls, replies, guard, _ = wire
    request = packet("write", cancel=True)
    replies.append(response(request))
    await client.request(request, guard)
    assert calls[0][:2] == (q.CANCEL_MAINTENANCE, {"maintenanceId": "invented-visit", "reason": "dontWant"})


@pytest.mark.parametrize("phase", PHASES)
async def test_each_phase_owns_one_acknowledged_send_and_one_original_replay(wire, phase):
    client, calls, replies, guard, _ = wire
    request = packet(phase)
    replies.append(challenge(request))
    with pytest.raises(VisitVerificationRequired) as required:
        await client.request(request, guard)
    proof = required.value.verification
    assert proof.choices == {"0": "••••01"} and not proof.sms_acknowledged
    with pytest.raises(ManagementError):
        await client.verify(request, proof, "012345", guard)
    assert len(calls) == 1
    replies.append({"data": {"xSSendOtp": {"res": "OK"}}})
    await client.send_sms(request, proof, "0", guard)
    assert proof.sms_acknowledged
    assert calls[-1][:3] == (q.SEND_KEY_RENAME_SMS, {"recordId": 7, "otpHash": "invented-hash"}, None)
    replies.append(response(request))
    await client.verify(request, proof, "012345", guard)
    assert calls[0][0:2] == calls[-1][0:2]
    assert json.loads(calls[-1][2]) == {"type": "otp", "token": "012345", "otpHash": "invented-hash"}
    with pytest.raises(ManagementError):
        await client.verify(request, proof, "012345", guard)
    assert len(calls) == 3 and proof._request is None


@pytest.mark.parametrize("kind", ["OTP-DEVICE", "OTP-BIOMET"])
@pytest.mark.parametrize("phase", PHASES)
async def test_native_proof_ends_with_intervention_without_sms_fallback(wire, kind, phase):
    client, calls, replies, guard, _ = wire
    request = packet(phase)
    replies.append(challenge(request, **{"auth-type": kind}))
    with pytest.raises(VisitInterventionRequired):
        await client.request(request, guard)
    assert len(calls) == 1


@pytest.mark.parametrize("changes", [{"auth-type": "unknown"}, {"auth-code": "10003"}, {"auth-otp-hash": None}, {"auth-phones": []}])
async def test_invalid_security_metadata_is_not_a_supported_proof(wire, changes):
    client, calls, replies, guard, _ = wire
    request = packet()
    replies.append(challenge(request, **changes))
    with pytest.raises(ManagementError):
        await client.request(request, guard)
    assert len(calls) == 1


@pytest.mark.parametrize("payload", [None, [], {}, {"data": {}}, {"data": {"other": []}}, {"data": {"xSListAppointment": {}, "other": []}}, {"errors": []}, {"data": {"xSListAppointment": {"res": "OK", "maintenances": []}}, "errors": []}])
async def test_partial_or_malformed_envelopes_never_confirm_empty_inventory(wire, payload):
    client, calls, replies, guard, _ = wire
    replies.append(payload)
    with pytest.raises(ManagementError):
        await client.request(packet(), guard)
    assert len(calls) == 1


@pytest.mark.parametrize("payload", [None, {}, {"res": "WAIT"}, {"res": "ERROR"}])
async def test_unaccepted_mutation_has_no_status_fallback_or_replay(wire, payload):
    client, calls, replies, guard, _ = wire
    request = packet("write")
    replies.append({"data": {request.root: payload}})
    with pytest.raises(ManagementError):
        await client.request(request, guard)
    assert len(calls) == 1 and calls[0][0].mutation


@pytest.mark.parametrize("payload", [None, {"res": "WAIT"}, {"res": "ERROR"}])
async def test_send_without_ack_closes_proof_and_reveals_no_code_state(wire, payload):
    client, calls, replies, guard, _ = wire
    request = packet()
    proof = VisitVerification.open(request, challenge(request)["errors"][0]["data"], now=20)
    replies.append({"data": {"xSSendOtp": payload}})
    with pytest.raises(ManagementError):
        await client.send_sms(request, proof, "0", guard)
    assert not proof.sms_acknowledged and proof._request is None
    assert len(calls) == 1


async def test_code_or_send_for_another_nominal_packet_is_rejected_before_io(wire):
    client, calls, _, guard, _ = wire
    request = packet()
    proof = VisitVerification.open(request, challenge(request)["errors"][0]["data"], now=20)
    with pytest.raises(ManagementError):
        await client.send_sms(VisitRequest(request.scope, "read"), proof, "0", guard)
    assert calls == []
    for operation in (client.send_sms, client.verify):
        with pytest.raises(ManagementError):
            await operation(request, None, "0", guard)
    with pytest.raises(ManagementError):
        await client.request(None, guard)
    assert calls == []


@pytest.mark.parametrize("error", [MyVerisureAuthenticationError("invented"), MyVerisureServiceBlockedError("invented"), asyncio.CancelledError(), RuntimeError("PRIVATE"), TimeoutError("PRIVATE")])
async def test_failures_preserve_auth_cancel_and_cooldown_without_private_messages(wire, error):
    client, calls, replies, guard, _ = wire
    replies.append(error)
    expected = ManagementError if isinstance(error, (RuntimeError, TimeoutError)) else type(error)
    with pytest.raises(expected) as raised:
        await client.request(packet(), guard)
    assert "PRIVATE" not in str(raised.value) and len(calls) == 1


@pytest.mark.parametrize("when", ["before", "after"])
async def test_expiry_and_permission_loss_around_actual_io_reject_results(wire, when):
    client, calls, replies, guard, now = wire
    if when == "before":
        now[0] = 320
    else:
        def finish():
            now[0] = 320
            return response(packet())
        replies.append(finish)
    with pytest.raises(ManagementError):
        await client.request(packet(), guard)
    assert len(calls) == (0 if when == "before" else 1)


async def test_challenge_after_a_code_is_not_an_automatic_resend(wire):
    client, calls, replies, guard, _ = wire
    request = packet("write")
    proof = VisitVerification.open(request, challenge(request)["errors"][0]["data"], now=20)
    replies.append({"data": {"xSSendOtp": {"res": "OK"}}})
    await client.send_sms(request, proof, "0", guard)
    replies.append(challenge(request))
    with pytest.raises(ManagementError):
        await client.verify(request, proof, "012345", guard)
    assert len(calls) == 2 and proof._request is None


async def test_guard_rejects_an_invalid_packet_before_shared_wire(wire):
    client, calls, _, guard, _ = wire
    with pytest.raises(ManagementError):
        await client._call(None, q.MAINTENANCE, {}, guard)
    assert not calls
