"""Exercise the private inbox dialogue through the real management wire.

Generated with ha-integration@aurora-smart-home v1.1.0
https://github.com/tonylofgren/aurora-smart-home
"""

import asyncio
from copy import deepcopy
from dataclasses import replace
import json
import re
from time import monotonic
from unittest.mock import Mock

import pytest

from custom_components.my_verisure.core.api import inbox_read_state_client, management_client, management_queries as q
from custom_components.my_verisure.core.application.exceptions import (
    MyVerisureAuthenticationError, MyVerisureConnectionError, MyVerisureServiceBlockedError,
)
from custom_components.my_verisure.core.application.inbox_read_state import InboxReadRequest, InboxReadScope
from custom_components.my_verisure.core.application.management import ManagementContext, ManagementError
from custom_components.my_verisure.core.application.management_access import ManagementVerificationRequired
from custom_components.my_verisure.core.application.private_history import InboxPage, inbox_page

READ = q.INBOX.root
WRITE = q.SET_INBOX_READ_STATE.root
SMS = q.SEND_KEY_RENAME_SMS.root


def inbox(unread=True):
    return {"res": "OK", "category": "ALARM", "pages": 2, "notifications": [
        {"notificationId": "fixture-item", "creationDate": "2026-12-03 15:10:00",
         "title": "Synthetic", "body": "Example", "unread": unread},
    ]}


def challenge(root=WRITE, auth_type="OTP", code="10001", **overrides):
    metadata = {"auth-type": auth_type, "auth-code": code, "auth-otp-hash": "test-proof",
                "auth-phones": [{"id": 9, "phone": "+34 000 000 018"}], **overrides}
    return {"data": {root: None}, "errors": [{"message": "Unauthorized", "path": [root], "data": metadata}]}


@pytest.fixture
def transport(monkeypatch):
    calls, replies = [], []
    manager = Mock(hash_token="fixture-session", get_current_session_data=Mock(return_value={"user": "fixture-user"}))
    client = management_client.ManagementClient(manager)
    monkeypatch.setattr(management_client, "_POLL_SECONDS", 0)
    context = ManagementContext("fixture-installation", "SDVFAST", "fixture-caps", {"89": {}})
    page = InboxPage("ALARM", 1)

    async def execute(document, variables, headers):
        root = re.match(r"(?:query|mutation) (\w+)\(", document)[1]
        assert headers["numinst"] == context.installation_id and headers["panel"] == context.panel
        assert headers["x-capabilities"] == context.capabilities
        calls.append((root, deepcopy(variables), document, headers.get("Security")))
        reply = replies.pop(0)
        if isinstance(reply, BaseException):
            raise reply
        if callable(reply):
            return await reply()
        return reply if isinstance(reply, dict) and "errors" in reply else {"data": {root: reply}}

    monkeypatch.setattr(client, "_execute_query_direct", execute)

    def request(unread=True, now=None):
        scope = InboxReadScope.open(context, manager.hash_token, now=monotonic() if now is None else now)
        item = inbox_page(inbox(unread), page, context.installation_id)["items"][0]
        return InboxReadRequest.from_review(scope, page, item)

    return client, context, manager, calls, replies, request


@pytest.mark.parametrize("unread", [True, False])
async def test_exact_direction_scoped_preflight_and_fresh_readback(transport, unread):
    client, context, _, calls, replies, request = transport
    replies[:] = [inbox(unread), {"res": "OK"}, inbox(not unread)]
    dialogue = client.inbox_read_state_client(context, request(unread), lambda: None)
    result = await dialogue.submit()
    assert result.page["items"][0]["unread"] is not unread
    assert "fixture-item" not in repr(result.page)
    assert [row[0] for row in calls] == [READ, WRITE, READ]
    assert calls[0][1] == calls[2][1] == {"numinst": context.installation_id, "input": {"category": "ALARM", "page": 1}}
    assert calls[1][1] == {"operation": "READ" if unread else "UNREAD", "notifications": ["fixture-item"]}
    assert calls[1][2] == (
        "mutation xSUpdateNotifications($operation: OperationNotifEnum!, $notifications: [String!]!) "
        "{ xSUpdateNotifications(operation: $operation, notifications: $notifications) { res } }"
    )
    assert all(call[3] is None for call in calls)
    assert not dialogue.choices
    with pytest.raises(ManagementError):
        await dialogue.submit()


@pytest.mark.parametrize("after", [inbox(True), None, MyVerisureConnectionError("private"), challenge(READ)])
async def test_acknowledgement_survives_unverified_post_read_without_replay(transport, after):
    client, context, _, calls, replies, request = transport
    replies[:] = [inbox(), {"res": "OK"}, after]
    dialogue = client.inbox_read_state_client(context, request(), lambda: None)
    result = await dialogue.submit()
    assert result.page is None
    with pytest.raises(ManagementError):
        await dialogue.submit()
    assert [row[0] for row in calls] == [READ, WRITE, READ]


@pytest.mark.parametrize("reply,expected_error", [
    (None, ManagementError),
    ({"res": "DENIED"}, ManagementError),
    (challenge(auth_type="OTP-DEVICE"), ManagementVerificationRequired),
    (challenge(auth_type=None), ManagementVerificationRequired),
    (challenge(code="other"), ManagementError),
    (challenge(**{"auth-phones": []}), ManagementError),
])
async def test_unknown_or_malformed_write_has_no_readback_or_sms(transport, reply, expected_error):
    client, context, _, calls, replies, request = transport
    replies[:] = [inbox(), reply]
    dialogue = client.inbox_read_state_client(context, request(), lambda: None)
    with pytest.raises(expected_error):
        await dialogue.submit()
    assert not dialogue.choices
    with pytest.raises(ManagementError):
        await dialogue.send_sms("0")
    assert [row[0] for row in calls] == [READ, WRITE]


async def test_sms_send_acknowledgement_and_exact_replay_after_separate_preflight(transport):
    client, context, _, calls, replies, request = transport
    replies[:] = [inbox(), challenge(), {"res": "OK"}, inbox(), {"res": "OK"}, inbox(False)]
    dialogue = client.inbox_read_state_client(context, request(), lambda: None)
    assert await dialogue.submit() is None
    assert dialogue.choices == {"0": "••••18"}
    with pytest.raises(ManagementError):
        await dialogue.verify("012345")
    await dialogue.send_sms("0")
    assert not dialogue.choices
    result = await dialogue.verify("012345")
    assert result.page["items"][0]["unread"] is False
    with pytest.raises(ManagementError):
        await dialogue.verify("012345")
    assert [row[0] for row in calls] == [READ, WRITE, SMS, READ, WRITE, READ]
    assert calls[2][1] == {"recordId": 9, "otpHash": "test-proof"}
    assert calls[1][1:3] == calls[4][1:3]
    assert json.loads(calls[4][3]) == {"type": "OTP", "token": "012345", "otpHash": "test-proof"}
    assert all(row[3] is None for index, row in enumerate(calls) if index != 4)


@pytest.mark.parametrize("failure", ["sms_denied", "sms_timeout", "invalid_code", "stale", "new_challenge", "cancelled", "lost_session"])
async def test_sms_cannot_resend_or_target_a_changed_message(transport, failure):
    client, context, manager, calls, replies, request = transport
    replies[:] = [inbox(), challenge()]
    dialogue = client.inbox_read_state_client(context, request(), lambda: None)
    assert await dialogue.submit() is None
    if failure == "cancelled":
        dialogue.close()
        with pytest.raises(ManagementError):
            await dialogue.send_sms("0")
        expected = [READ, WRITE]
    elif failure in ("sms_denied", "sms_timeout"):
        replies.append({"res": "DENIED"} if failure == "sms_denied" else TimeoutError())
        with pytest.raises(ManagementError):
            await dialogue.send_sms("0")
        expected = [READ, WRITE, SMS]
    else:
        replies.append({"res": "OK"})
        await dialogue.send_sms("0")
        expected = [READ, WRITE, SMS]
        if failure == "lost_session":
            manager.hash_token = "other-session"
            with pytest.raises(MyVerisureAuthenticationError):
                await dialogue.verify("012345")
        else:
            if failure == "stale":
                replies.append(inbox(False))
                expected += [READ]
            if failure == "new_challenge":
                replies.extend([inbox(), challenge()])
                expected += [READ, WRITE]
            with pytest.raises(ManagementError):
                await dialogue.verify("invalid" if failure == "invalid_code" else "012345")
    assert not dialogue.choices
    with pytest.raises(ManagementError):
        await dialogue.send_sms("0")
    assert [row[0] for row in calls] == expected


async def test_read_challenge_requires_intervention_before_any_write(transport):
    client, context, _, calls, replies, request = transport
    replies.append(challenge(READ))
    dialogue = client.inbox_read_state_client(context, request(), lambda: None)
    with pytest.raises(ManagementVerificationRequired):
        await dialogue.submit()
    assert [row[0] for row in calls] == [READ]


@pytest.mark.parametrize("accepted", [False, True])
async def test_operation_timeout_keeps_only_a_known_acknowledgment(transport, accepted, monkeypatch):
    client, context, _, calls, replies, request = transport
    monkeypatch.setattr(inbox_read_state_client, "_OPERATION_SECONDS", 0.02)

    async def hang():
        return await asyncio.Future()

    replies[:] = [inbox(), {"res": "OK"}, hang] if accepted else [hang]
    dialogue = client.inbox_read_state_client(context, request(), lambda: None)
    if accepted:
        assert (await dialogue.submit()).page is None
    else:
        with pytest.raises(ManagementError):
            await dialogue.submit()
    assert [row[0] for row in calls] == ([READ, WRITE, READ] if accepted else [READ])


async def test_competing_submit_cancel_and_revoked_grant_stop_after_current_read(transport):
    client, context, _, calls, replies, request = transport
    entered, release = asyncio.Event(), asyncio.Event()
    active = True

    def guard():
        if not active:
            raise ManagementError("Review revoked")

    async def paused():
        entered.set()
        await release.wait()
        return {"data": {READ: inbox()}}

    replies.append(paused)
    dialogue = client.inbox_read_state_client(context, request(), guard)
    first = asyncio.create_task(dialogue.submit())
    await entered.wait()
    with pytest.raises(ManagementError):
        await dialogue.submit()
    active = False
    release.set()
    with pytest.raises(ManagementError):
        await first
    assert [row[0] for row in calls] == [READ]


async def test_changed_entitlement_and_expiry_admit_no_packet(transport, monkeypatch):
    client, context, _, calls, _, request = transport
    with pytest.raises(ManagementError):
        client.inbox_read_state_client(replace(context, services={}), request(), lambda: None)
    dialogue = client.inbox_read_state_client(context, request(now=10), lambda: None)
    monkeypatch.setattr(dialogue, "_clock", lambda: 310)
    with pytest.raises(ManagementError):
        await dialogue.submit()
    assert not calls


async def test_missing_wire_envelope_fails_and_closes_during_mutation(transport, monkeypatch):
    client, context, _, calls, replies, request = transport
    execute = client._execute_query_direct

    async def missing(document, variables, headers):
        if document.startswith("mutation "):
            return None
        return await execute(document, variables, headers)

    monkeypatch.setattr(client, "_execute_query_direct", missing)
    replies.append(inbox())
    dialogue = client.inbox_read_state_client(context, request(), lambda: None)
    with pytest.raises(ManagementError):
        await dialogue.submit()
    assert not dialogue.choices
    assert [row[0] for row in calls] == [READ]


async def test_cancellation_between_admission_and_next_packet(transport):
    client, context, _, calls, replies, request = transport
    dialogue = client.inbox_read_state_client(context, request(), lambda: None)

    async def revoked_after_read():
        dialogue.close()
        return {"data": {READ: inbox()}}

    replies.append(revoked_after_read)
    with pytest.raises(ManagementError):
        await dialogue.submit()
    assert [row[0] for row in calls] == [READ]


async def test_revocation_removes_pending_phone_choices(transport):
    client, context, _, calls, replies, request = transport
    revoked = False

    def guard():
        if revoked:
            raise ManagementError("Review revoked")

    replies[:] = [inbox(), challenge()]
    dialogue = client.inbox_read_state_client(context, request(), guard)
    assert await dialogue.submit() is None
    revoked = True
    with pytest.raises(ManagementError):
        assert dialogue.choices
    assert not dialogue.choices
    assert [row[0] for row in calls] == [READ, WRITE]


async def test_provider_pause_during_preflight_prevents_write(transport):
    client, context, _, calls, replies, request = transport
    replies.append(MyVerisureServiceBlockedError("Paced provider"))
    dialogue = client.inbox_read_state_client(context, request(), lambda: None)
    with pytest.raises(MyVerisureServiceBlockedError):
        await dialogue.submit()
    assert [row[0] for row in calls] == [READ]
