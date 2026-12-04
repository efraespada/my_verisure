"""Private PIN transport uses fixed documents and never retries a protected write."""

import asyncio
from copy import deepcopy
import json
from unittest.mock import Mock

import pytest

from custom_components.my_verisure.core.api import management_queries as q
from custom_components.my_verisure.core.api.protected_codewords_client import ProtectedCodewordsClient
from custom_components.my_verisure.core.api.protected_user_pin_client import ProtectedUserPinClient
from custom_components.my_verisure.core.application.exceptions import (
    MyVerisureAuthenticationError, MyVerisureServiceBlockedError,
)
from custom_components.my_verisure.core.application.management import ManagementError
from custom_components.my_verisure.core.application.protected_user_pin import (
    PinProtocol, PinUserCollection, UserPinRequest, UserPinStatusLease,
    UserPinVerification, UserPinVerificationRequired,
)
from custom_components.my_verisure.core.application.user_pin import PinStatus, UserPinDispatch
from custom_components.my_verisure.core.tests.unit.test_protected_user_pin import RAW, scope, edit, original


def packet(protocol, phase="read"):
    owned = scope(protocol)
    if phase == "read":
        return UserPinRequest(owned, phase)
    intent = edit(protocol)
    if phase == "status":
        write = UserPinRequest(owned, "write", intent, original(protocol))
        return UserPinRequest(owned, phase, intent, status=UserPinStatusLease(
            write, UserPinDispatch("synthetic-status", False)), counter=2)
    return UserPinRequest(owned, phase, intent, original(protocol) if phase == "write" else None)


def reply(request):
    if request.phase == "write":
        body = {"res": "OK", "msg": None, "referenceId": "synthetic-status"}
    elif request.phase == "status":
        body = {"res": "WAIT", "msg": None}
    elif request.scope.protocol is PinProtocol.DEFAULT:
        body = [deepcopy(RAW)]
    else:
        body = [{key: value if key not in ("tag", "keyFob", "ngsTag", "ngsSticker") or value is None
                 else {"lixCu": value["lixCu"]} for key, value in RAW.items() if key in {
                     "idUser", "role", "alias", "hasPin", "appAccess", "tag", "keyFob", "ngsTag", "ngsSticker"}}]
    return {"data": {request.root: body}}


def blocked(request, **changes):
    metadata = {"auth-type": "otp", "auth-code": "10001", "auth-otp-hash": "synthetic-hash",
                "auth-phones": [{"id": 7, "phone": "******01"}], **changes}
    return {"data": {request.root: None}, "errors": [{"name": "SecurityError", "message": "Unauthorized",
            "path": [request.root], "data": metadata}]}


@pytest.fixture
def transport():
    calls, replies, clock = [], [], [20.0]
    guard = Mock()
    async def wire(query, values, *, security, deadline, guard):
        guard()
        calls.append((query, deepcopy(values), security, deadline))
        result = replies.pop(0)
        if isinstance(result, BaseException):
            raise result
        return result
    return ProtectedUserPinClient(wire, lambda: clock[0]), calls, replies, guard, clock, wire


@pytest.mark.parametrize("protocol", list(PinProtocol))
@pytest.mark.parametrize("phase", ["read", "preflight", "write", "status", "readback"])
async def test_fixed_packets_do_one_request_without_invented_confirmation(transport, protocol, phase):
    client, calls, replies, guard, _, _ = transport
    request = packet(protocol, phase)
    replies.append(reply(request))
    result = await client.request(request, guard)
    assert len(calls) == 1 and calls[0][1:] == (request.variables, None, 310)
    assert calls[0][0].root == request.root and guard.call_count >= 2
    if phase == "write":
        assert isinstance(result, UserPinDispatch) and not result.operation_completed
        assert calls[0][0].mutation
    elif phase == "status":
        assert result is PinStatus.WAITING
        assert ("counter: Int!" in calls[0][0].declarations) is (protocol is PinProtocol.DEFAULT)
    else:
        assert isinstance(result, PinUserCollection)
        assert "codeDuress" not in calls[0][0].fields and "password" not in calls[0][0].fields
        assert not calls[0][0].mutation
        if protocol is PinProtocol.DEVICES:
            assert "email" not in calls[0][0].fields and "phone" not in calls[0][0].fields


@pytest.mark.parametrize("protocol", list(PinProtocol))
@pytest.mark.parametrize("phase", ["read", "preflight", "write", "status", "readback"])
async def test_each_blocked_phase_owns_one_send_and_one_original_replay(transport, protocol, phase):
    client, calls, replies, guard, _, _ = transport
    request = packet(protocol, phase)
    replies.append(blocked(request))
    with pytest.raises(UserPinVerificationRequired) as required:
        await client.request(request, guard)
    verification = required.value.verification
    assert verification.choices == {"0": "••••01"} and len(calls) == 1
    replies.append({"data": {"xSSendOtp": {"res": "OK"}}})
    await client.send_sms(request, verification, "0", guard)
    assert verification.sms_acknowledged
    assert calls[-1][:3] == (q.SEND_KEY_RENAME_SMS, {"recordId": 7, "otpHash": "synthetic-hash"}, None)
    replies.append(reply(request))
    await client.verify(request, verification, "012345", guard)
    assert len(calls) == 3 and calls[-1][0] == calls[0][0] and calls[-1][1] == calls[0][1]
    assert json.loads(calls[-1][2]) == {"type": "otp", "token": "012345", "otpHash": "synthetic-hash"}
    with pytest.raises(ManagementError):
        await client.verify(request, verification, "012345", guard)
    assert len(calls) == 3 and verification._request is None


@pytest.mark.parametrize("metadata", [{"auth-type": "OTP-DEVICE"}, {"auth-type": "OTP-BIOMET"},
    {"auth-code": "10003"}, {"auth-otp-hash": None}, {"auth-phones": []}])
async def test_unsupported_proof_does_not_send_sms_or_borrow_another_operation(transport, metadata):
    client, calls, replies, guard, _, _ = transport
    request = packet(PinProtocol.DEFAULT)
    replies.append(blocked(request, **metadata))
    with pytest.raises(ManagementError):
        await client.request(request, guard)
    assert len(calls) == 1


@pytest.mark.parametrize("payload", [None, [], {}, {"data": {}}, {"data": {"other": []}},
    {"data": {"xSUsers": [], "other": []}}, {"errors": []},
    {"data": {"xSUsers": []}, "errors": []}, {"data": {"xSUsers": {}}}])
async def test_malformed_read_never_becomes_an_empty_confirmed_roster(transport, payload):
    client, calls, replies, guard, _, _ = transport
    replies.append(payload)
    with pytest.raises(ManagementError):
        await client.request(packet(PinProtocol.DEFAULT), guard)
    assert len(calls) == 1


@pytest.mark.parametrize("payload", [None, {"res": "WAIT"}, {"res": "ERROR"}])
async def test_failed_or_unacknowledged_send_closes_the_challenge(transport, payload):
    client, calls, replies, guard, _, _ = transport
    request = packet(PinProtocol.DEFAULT)
    verification = UserPinVerification.open(request, blocked(request)["errors"][0]["data"], now=20)
    replies.append({"data": {"xSSendOtp": payload}})
    with pytest.raises(ManagementError):
        await client.send_sms(request, verification, "0", guard)
    assert not verification.sms_acknowledged and verification._request is None and len(calls) == 1


async def test_provider_rechallenge_after_code_never_replays_or_requests_another_sms(transport):
    client, calls, replies, guard, _, _ = transport
    request = packet(PinProtocol.DEFAULT, "write")
    verification = UserPinVerification.open(request, blocked(request)["errors"][0]["data"], now=20)
    replies.append({"data": {"xSSendOtp": {"res": "OK"}}})
    await client.send_sms(request, verification, "0", guard)
    replies.append(blocked(request))
    with pytest.raises(ManagementError):
        await client.verify(request, verification, "012345", guard)
    assert len(calls) == 2 and verification._request is None


@pytest.mark.parametrize("failure", [MyVerisureAuthenticationError("private"),
    MyVerisureServiceBlockedError("private"), asyncio.CancelledError(), TimeoutError("private"), ValueError("private")])
async def test_session_pause_cancel_and_transport_failure_have_no_automatic_followup(transport, failure):
    client, calls, replies, guard, _, _ = transport
    request = packet(PinProtocol.DEFAULT)
    replies.append(failure)
    expected = type(failure) if isinstance(failure, (MyVerisureAuthenticationError, MyVerisureServiceBlockedError, asyncio.CancelledError)) else ManagementError
    with pytest.raises(expected) as result:
        await client.request(request, guard)
    if expected is ManagementError:
        assert "private" not in str(result.value).replace("The private", "")
    assert len(calls) == 1


async def test_current_authority_is_checked_before_transport_and_before_delivery(transport):
    client, calls, replies, guard, clock, wire = transport
    request = packet(PinProtocol.DEFAULT)
    guard.side_effect = ManagementError("revoked")
    with pytest.raises(ManagementError):
        await client.request(request, guard)
    assert calls == []
    guard.side_effect = None
    replies.append(reply(request))
    async def late(*args, **kwargs):
        result = await wire(*args, **kwargs)
        clock[0] = 310
        return result
    client._wire = late
    with pytest.raises(ManagementError):
        await client.request(request, guard)
    assert len(calls) == 1


async def test_nominal_operation_families_fail_before_a_foreign_wire_call(transport):
    from custom_components.my_verisure.core.tests.unit.test_protected_codewords_client import request as word_packet, blocked as word_blocked
    from custom_components.my_verisure.core.application.protected_codewords import CodewordVerification
    client, calls, _, guard, _, wire = transport
    pin = packet(PinProtocol.DEFAULT)
    word = word_packet()
    for wrong in [None, word]:
        with pytest.raises(ManagementError):
            await client.request(wrong, guard)
    words = ProtectedCodewordsClient(wire, lambda: 20)
    with pytest.raises(ManagementError):
        await words.request(pin, guard)
    pin_proof = UserPinVerification.open(pin, blocked(pin)["errors"][0]["data"], now=20)
    with pytest.raises(ManagementError):
        await words.send_sms(pin, pin_proof, "0", guard)
    word_proof = CodewordVerification.open(word, word_blocked(word)["errors"][0]["data"], now=20)
    with pytest.raises(ManagementError):
        await client.send_sms(pin, word_proof, "0", guard)
    word_proof = CodewordVerification.open(word, word_blocked(word)["errors"][0]["data"], now=20)
    with pytest.raises(ManagementError):
        await client.send_sms(word, word_proof, "0", guard)
    assert calls == []


async def test_a_result_after_role_loss_is_not_delivered(transport):
    client, calls, replies, _, _, wire = transport
    allowed = [True]
    def guard():
        if not allowed[0]:
            raise ManagementError("revoked")
    request = packet(PinProtocol.DEFAULT)
    replies.append(reply(request))
    async def late(*args, **kwargs):
        result = await wire(*args, **kwargs)
        allowed[0] = False
        return result
    client._wire = late
    with pytest.raises(ManagementError):
        await client.request(request, guard)
    assert len(calls) == 1
