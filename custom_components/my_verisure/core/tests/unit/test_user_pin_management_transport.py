"""Private credential scopes must match the actual transport context and session."""

import asyncio
from copy import deepcopy
from dataclasses import replace
import json
import re
from time import monotonic
from unittest.mock import Mock

import pytest

from custom_components.my_verisure.core.api import management_client
from custom_components.my_verisure.core.api.management_client import ManagementClient
from custom_components.my_verisure.core.application.exceptions import MyVerisureAuthenticationError
from custom_components.my_verisure.core.application.management import ManagementContext, ManagementError, ManagementRepository
from custom_components.my_verisure.core.application.protected_codewords import (
    CodewordEdit, CodewordRequest, CodewordsScope, CodewordsSnapshot,
)
from custom_components.my_verisure.core.application.protected_codewords_port import CodewordsRepository
from custom_components.my_verisure.core.application.protected_user_pin import (
    PinProtocol, PinUserCollection, UserPinScope, UserPinRequest, UserPinVerification,
)
from custom_components.my_verisure.core.application.protected_user_pin_port import UserPinRepository
from custom_components.my_verisure.core.dependency_injection.composition_root import build_my_verisure_composition_root
from custom_components.my_verisure.core.tests.unit.test_protected_user_pin_client import packet, reply


@pytest.fixture
def private_wire(monkeypatch):
    calls, replies, state = [], [], {"valid": True}
    context = ManagementContext("synthetic-installation", "SDVECU", "synthetic-caps", {})
    manager = Mock(hash_token="synthetic-session", get_current_session_data=Mock(return_value={"user": "synthetic-owner"}))
    client = ManagementClient(manager)
    monkeypatch.setattr(management_client, "_POLL_SECONDS", 0)
    scope = UserPinScope.open(context, "synthetic-session", PinProtocol.DEFAULT, now=monotonic(), generation=0)
    request = UserPinRequest(scope, "read")
    def guard():
        if not state["valid"]:
            raise ManagementError("Unavailable")
        scope.require(context, manager.hash_token, PinProtocol.DEFAULT, now=monotonic(), generation=0)
    async def execute(document, variables, headers):
        root = re.match(r"(?:query|mutation) (\w+)\(", document)[1]
        calls.append((root, deepcopy(variables), deepcopy(headers)))
        result = replies.pop(0)
        if callable(result):
            result = result()
        if isinstance(result, BaseException):
            raise result
        return {"data": {root: result}}
    monkeypatch.setattr(client, "_execute_query_direct", execute)
    return client, context, request, guard, calls, replies, manager, state


async def test_pin_private_port_uses_existing_headers_and_one_fixed_roster_query(private_wire):
    client, context, request, guard, calls, replies, _, _ = private_wire
    replies.append(reply(packet(PinProtocol.DEFAULT))["data"]["xSUsers"])
    result = await client.user_pin_request(context, request, guard)
    assert isinstance(result, PinUserCollection) and len(calls) == 1
    assert calls[0][:2] == ("xSUsers", {"numinst": context.installation_id, "panel": context.panel})
    assert calls[0][2]["panel"] == context.panel and calls[0][2]["x-capabilities"] == context.capabilities


@pytest.mark.parametrize("changes", [{"installation_id": "other"}, {"panel": "SDVECU-W"}, {"capabilities": "other"}])
async def test_a_valid_scope_cannot_be_miswired_to_another_transport_context(private_wire, changes):
    client, context, request, _, calls, _, _, _ = private_wire
    with pytest.raises(ManagementError):
        await client.user_pin_request(replace(context, **changes), request, lambda: None)
    assert calls == []


async def test_codeword_transport_rejects_another_installation_even_without_a_callback_guard(private_wire):
    client, _, _, _, calls, replies, _, _ = private_wire
    context = ManagementContext("synthetic-installation", "SDVFAST", "caps", {"404": {}})
    scope = CodewordsScope.open(context, "synthetic-session", now=monotonic(), generation=0)
    original = CodewordsSnapshot.parse({"securitas": "ALPHA", "customer": "BRAVO", "coercion": "CHARLIE", "wordsKO": ""})
    request = CodewordRequest(scope, "write", CodewordEdit.prepare(original, "customer", "DELTA"), original)
    replies.append({"res": "OK"})
    with pytest.raises(ManagementError):
        await client.codeword_request(replace(context, installation_id="other"), request, lambda: None)
    assert calls == []


async def test_acknowledged_sms_then_code_use_the_same_private_roster_packet(private_wire):
    client, context, request, guard, calls, replies, _, _ = private_wire
    proof = UserPinVerification.open(request, {"auth-type": "otp", "auth-code": "10001",
        "auth-otp-hash": "synthetic-hash", "auth-phones": [{"id": 7, "phone": "******01"}]}, now=monotonic())
    replies.extend([{"res": "OK"}, reply(packet(PinProtocol.DEFAULT))["data"]["xSUsers"]])
    await client.user_pin_send_sms(context, request, proof, "0", guard)
    result = await client.user_pin_verify(context, request, proof, "012345", guard)
    assert isinstance(result, PinUserCollection) and len(calls) == 2
    assert calls[0][:2] == ("xSSendOtp", {"recordId": 7, "otpHash": "synthetic-hash"})
    assert json.loads(calls[1][2]["Security"])["token"] == "012345"


@pytest.mark.parametrize("when", ["before", "after_pacing", "after_reply"])
async def test_current_authority_is_rechecked_at_the_actual_private_transport(private_wire, monkeypatch, when):
    client, context, request, guard, calls, replies, _, state = private_wire
    if when == "before":
        state["valid"] = False
    elif when == "after_pacing":
        client._next_management_request = monotonic() + 1
        async def pause(_):
            state["valid"] = False
        monkeypatch.setattr(management_client.asyncio, "sleep", pause)
    else:
        def result():
            state["valid"] = False
            return reply(packet(PinProtocol.DEFAULT))["data"]["xSUsers"]
        replies.append(result)
    with pytest.raises(ManagementError):
        await client.user_pin_request(context, request, guard)
    assert len(calls) == (1 if when == "after_reply" else 0)


async def test_missing_changed_session_and_real_timeout_do_not_replay_a_request(private_wire, monkeypatch):
    client, context, request, guard, calls, _, manager, _ = private_wire
    manager.hash_token = None
    with pytest.raises(MyVerisureAuthenticationError):
        await client.user_pin_request(context, request, lambda: None)
    manager.hash_token = "other"
    with pytest.raises(ManagementError):
        await client.user_pin_request(context, request, lambda: None)
    assert calls == []
    manager.hash_token = "synthetic-session"
    monkeypatch.setattr(management_client, "_OPERATION_SECONDS", 0.01)
    count = []
    async def stalled(*args):
        count.append(True)
        await asyncio.Event().wait()
    monkeypatch.setattr(client, "_execute_query_direct", stalled)
    with pytest.raises(ManagementError):
        await client.user_pin_request(context, request, guard)
    assert count == [True]


def test_all_private_ports_share_the_entry_pacing_instance_and_isolate_other_entries(tmp_path):
    first = build_my_verisure_composition_root(project_root=tmp_path / "first")
    second = build_my_verisure_composition_root(project_root=tmp_path / "second")
    assert first.get(UserPinRepository) is first.get(CodewordsRepository) is first.get(ManagementRepository)
    assert first.get(UserPinRepository) is not second.get(UserPinRepository)
