"""Read-only activity/inbox adapter with invented private provider replies.

Generated with ha-integration@aurora-smart-home v1.1.0
https://github.com/tonylofgren/aurora-smart-home
"""

from copy import deepcopy
from dataclasses import replace
import re
from unittest.mock import Mock

import pytest

from custom_components.my_verisure.core.api import management_client
from custom_components.my_verisure.core.api.management_client import ManagementClient
from custom_components.my_verisure.core.application.exceptions import MyVerisureAuthenticationError
from custom_components.my_verisure.core.application.management import ManagementAction as A, ManagementContext, ManagementError


@pytest.fixture
def history_transport(monkeypatch):
    calls, replies = [], []
    manager = Mock(hash_token="session", get_current_session_data=Mock(return_value={"user": "owner"}))
    client = ManagementClient(manager)
    monkeypatch.setattr(management_client, "_POLL_SECONDS", 0)

    async def execute(document, variables, headers):
        root = re.match(r"query (\w+)\(", document)[1]
        assert headers["numinst"] == "installation" and headers["panel"] == "SDVFAST"
        calls.append((root, deepcopy(variables), document))
        reply = replies.pop(0)
        if isinstance(reply, BaseException):
            raise reply
        return reply if isinstance(reply, dict) and "errors" in reply else {"data": {root: reply}}

    monkeypatch.setattr(client, "_execute_query_direct", execute)
    context = ManagementContext("installation", "SDVFAST", "caps", {"506": {}, "89": {}})
    return client, calls, replies, manager, context


@pytest.mark.parametrize("action,values,reply,root,expected", [
    (A.LIST_ACTIVITY, {}, {"res": "OK", "reg": []}, "xSActV2", {"offset": 0, "numRows": 30, "timeFilter": "LASTMONTH", "singleActivityFilter": [0]}),
    (A.LIST_INBOX, {"category": "EVENT", "page": 1}, {"res": "OK", "category": "EVENT", "pages": 2, "notifications": []}, "xSGetNotificationsInbox", {"input": {"category": "EVENT", "page": 1}}),
    (A.GET_INBOX_COUNTS, {}, {"res": "OK", "categories": []}, "xSGetNotificationsNotifier", {}),
])
async def test_history_action_performs_one_fixed_query_without_state_change(history_transport, action, values, reply, root, expected):
    client, calls, replies, _, context = history_transport
    replies.append(reply)
    result = await client.execute(action, context, None, values)
    assert result["items"] == [] if action is not A.GET_INBOX_COUNTS else result["reported_unread"] == 0
    assert len(calls) == 1 and calls[0][0] == root
    variables = calls[0][1]
    assert variables == {"numinst": "installation", **({} if action is not A.LIST_ACTIVITY else {"panel": "SDVFAST"}), **expected}
    assert "mutation" not in calls[0][2] and "UpdateNotifications" not in calls[0][2]


@pytest.mark.parametrize("action,service", [(A.LIST_ACTIVITY, "506"), (A.LIST_INBOX, "89"), (A.GET_INBOX_COUNTS, "89")])
async def test_history_requires_positive_entitlement_and_known_panel_before_query(history_transport, action, service):
    client, calls, _, _, context = history_transport
    for denied in [replace(context, services={}), replace(context, panel="UNKNOWN")]:
        assert not denied.supports(action, None)
        with pytest.raises(ManagementError):
            await client.execute(action, denied, None, {})
    assert calls == []
    assert replace(context, services={service: {}}).supports(action, None)


@pytest.mark.parametrize("action,values", [(A.LIST_ACTIVITY, {"date_from": "invalid"}), (A.LIST_INBOX, {"category": "NEWS"}), (A.GET_INBOX_COUNTS, {"operation": "READ"}), (A.GET_INBOX_COUNTS, None)])
async def test_history_rejects_bad_request_before_provider_call(history_transport, action, values):
    client, calls, _, _, context = history_transport
    with pytest.raises(ManagementError):
        await client.execute(action, context, None, values)
    assert calls == []


@pytest.mark.parametrize("reply", [None, {"res": "DENIED", "private": "PRIVATE"}, {"res": "OK"}, {"errors": [{"message": "PRIVATE"}]}])
async def test_history_failure_never_becomes_confirmed_empty_or_retries(history_transport, reply):
    client, calls, replies, _, context = history_transport
    replies.append(reply)
    with pytest.raises(ManagementError) as error:
        await client.execute(A.LIST_ACTIVITY, context, None, {})
    assert "PRIVATE" not in str(error.value) and len(calls) == 1


async def test_history_uses_session_guard_and_does_not_publish_a_late_page(history_transport):
    client, calls, _, manager, context = history_transport

    async def replaced(*args):
        manager.hash_token = "new session"
        calls.append(args)
        return {"data": {"xSActV2": {"res": "OK", "reg": []}}}

    client._execute_query_direct = replaced
    with pytest.raises(MyVerisureAuthenticationError):
        await client.execute(A.LIST_ACTIVITY, context, None, {})
    assert len(calls) == 1
