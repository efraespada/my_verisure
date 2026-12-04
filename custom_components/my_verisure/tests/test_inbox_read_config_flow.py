"""Verify private inbox controls through the native device, HA WebSocket and REST.

Generated with ha-integration@aurora-smart-home v1.1.0
https://github.com/tonylofgren/aurora-smart-home
"""

# Imported shared fixture is intentionally shadowed by the fixture argument.
# flake8: noqa: F811

from copy import deepcopy
from dataclasses import replace
import asyncio
import json
import re
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from homeassistant.auth import EVENT_USER_REMOVED
from homeassistant.components.config import config_entries as config_entry_api
from homeassistant.core import Context
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr
from homeassistant.setup import async_setup_component

from custom_components.my_verisure.core.api import management_client
from custom_components.my_verisure.core.api.management_client import ManagementClient
from custom_components.my_verisure.core.application.exceptions import MyVerisureServiceBlockedError
from custom_components.my_verisure.core.application.inbox_read_state import InboxSelection
from custom_components.my_verisure.core.application.management import ManagementAction as A
from custom_components.my_verisure.core.application.private_history import inbox_page
from custom_components.my_verisure.core.tests.unit.test_inbox_read_state_client import challenge
from custom_components.my_verisure.history_management_entities import async_discover_history_reads
from custom_components.my_verisure.inbox_read_config_flow import InboxReadConfigFlow
from custom_components.my_verisure.management_websocket import async_setup_management_catalog, management_catalog
from .test_management_services import installation  # noqa:F401

READ = "xSGetNotificationsInbox"
WRITE = "xSUpdateNotifications"
SMS = "xSSendOtp"
COUNTS = "xSGetNotificationsNotifier"


@pytest.fixture
async def mailbox(hass, installation, enable_custom_integrations, monkeypatch):
    entry, _, coordinator, _ = installation
    grants = coordinator.data["detailed_installation"]["installation"]["services"]
    grants.append({"id_service": "89", "active": True, "visible": True})
    client = ManagementClient(Mock(hash_token="session", get_current_session_data=Mock(return_value={"user": "fixture"})))
    coordinator.composition_root.get.return_value = client
    calls = []
    messages = [
        {"notificationId": "fixture-id-first", "title": "Synthetic <message>", "body": "PRIVATE literal body",
         "creationDate": "2026-12-03 15:10:00", "unread": True},
        {"notificationId": "fixture-id-other", "title": "Other", "body": None,
         "creationDate": "2026-12-03 15:11:00", "unread": False},
    ]
    mode = {"sms": False, "follow": True}

    async def execute(query, variables, headers):
        root = re.match(r"(?:query|mutation) (\w+)\(", query)[1]
        proof = json.loads(headers["Security"]) if "Security" in headers else None
        calls.append((root, deepcopy(variables), proof))
        if root == READ:
            category, page = variables["input"]["category"], variables["input"]["page"]
            selected = [] if category == "EVENT" else [messages[page]]
            if mode.get("duplicate") and page == 1: selected = messages[:]
            result = {"res": "OK", "category": category, "pages": 2, "notifications": deepcopy(selected)}
        elif root == COUNTS:
            result = {"res": "OK", "categories": [{"category": "ALARM", "unread": 1}]}
        elif root == SMS:
            result = {"res": "KO" if mode.get("send_failed") else "OK"}
        else:
            assert root == WRITE
            if mode.get("pause"):
                raise MyVerisureServiceBlockedError("Synthetic pause")
            if mode.get("block"):
                await mode["block"]()
            if mode["sms"] and proof is None:
                return challenge(auth_type=mode.get("auth_type", "OTP"))
            if mode["follow"]:
                [target] = [row for row in messages if row["notificationId"] == variables["notifications"][0]]
                target["unread"] = variables["operation"] == "UNREAD"
            result = {"res": "OK"}
        return {"data": {root: result}}

    monkeypatch.setattr(management_client, "_POLL_SECONDS", 0)
    monkeypatch.setattr(client, "_execute_query_direct", execute)
    assert await async_setup_component(hass, "config", {})
    config_entry_api.async_setup(hass)
    async_setup_management_catalog(hass)
    return entry, coordinator, calls, messages, mode


def selection(coordinator, index=0, category="ALARM"):
    model = coordinator.management_history()
    observed = model["sources"]["inbox_" + category]
    return {"instance": model["instance_id"], "category": category, "receipt": observed["receipt"],
            "reference": observed["value"]["items"][index]["reference"]}


async def open_review(ws, entry, selected):
    await ws.send_json_auto_id({"type": "my_verisure/inbox/read_state", "config_entry_id": entry.entry_id, "selection": selected})
    return await ws.receive_json()


async def submit(http, url, values):
    return await (await http.post(url, json=values)).json()


@pytest.mark.parametrize("with_sms", [False, True])
async def test_actual_native_link_and_scoped_panel_review(hass, mailbox, hass_ws_client, hass_client, hass_owner_user,
                                                         hass_read_only_user, monkeypatch, with_sms):
    entry, coordinator, calls, messages, mode = mailbox
    mode["sms"] = with_sms
    controls, notices = [], []
    async_discover_history_reads(hass, entry, controls.extend)
    button = next(item for item in controls if item.source == "inbox_review")
    button.hass = hass
    monkeypatch.setattr("custom_components.my_verisure.history_management_entities.async_create",
        lambda hass, text, **fields: notices.append((text, fields)))
    for context in (Context(), Context(user_id=hass_read_only_user.id), Context(user_id=hass_owner_user.id, parent_id="fixture")):
        button.async_set_context(context)
        with pytest.raises(HomeAssistantError):
            await button.async_press()
    button.async_set_context(Context(user_id=hass_owner_user.id))
    await button.async_press()
    assert button.extra_state_attributes == {}
    assert f"/my-verisure?config_entry_id={entry.entry_id}&inbox=1" in notices[0][0]
    assert not calls and "PRIVATE" not in repr(notices)

    await coordinator.async_manage_installation(A.LIST_INBOX, frozenset(), {"category": "ALARM"})
    first = selection(coordinator)
    next_cursor = coordinator.management_history()["sources"]["inbox_ALARM"]["next_cursor"]
    await coordinator.async_manage_installation(A.LIST_INBOX, frozenset(), {"cursor": next_cursor})
    await coordinator.async_manage_installation(A.GET_INBOX_COUNTS, frozenset(), {})
    ws, http = await hass_ws_client(), await hass_client()
    assert (await open_review(ws, entry, first))["result"]["reason"] == "inbox_read_unavailable"
    chosen = selection(coordinator)
    opened = (await open_review(ws, entry, chosen))["result"]
    assert opened["type"] == "form" and "data_schema" not in opened
    assert (await open_review(ws, entry, chosen))["result"]["reason"] == "inbox_read_unavailable"
    assert [root for root, *_ in calls] == [READ, READ, COUNTS]
    assert "inbox_read_state" in management_catalog(hass, entry.entry_id)["selected"]["private_actions"]
    url = "/api/config/config_entries/flow/" + opened["flow_id"]
    form = await (await http.get(url)).json()
    assert form["step_id"] == "inbox_mark_read" and form["description_placeholders"]["message"] == "Synthetic <message>"
    assert form["description_placeholders"]["message_markdown"] == r"Synthetic \<message\>"
    assert form["data_schema"][0]["default"] is False
    assert "PRIVATE literal body" not in repr(form) and "fixture-id-first" not in repr(form)
    assert (await submit(http, url, {"inbox_confirm": False}))["errors"] == {"inbox_confirm": "inbox_confirm_required"}
    result = await submit(http, url, {"inbox_confirm": True})
    if with_sms:
        assert result["step_id"] == "inbox_read_phone"
        assert result["data_schema"][0]["selector"]["select"]["options"] == [{"value": "0", "label": "••••18"}]
        result = await submit(http, url, {"phone_id": "0"})
        assert result["data_schema"][0]["selector"]["text"]["type"] == "password"
        assert (await submit(http, url, {"otp_code": "bad"}))["errors"] == {"otp_code": "otp_invalid"}
        result = await submit(http, url, {"otp_code": "012345"})
    assert result["reason"] == "inbox_read_saved"
    assert messages[0]["unread"] is False and messages[1]["unread"] is False
    assert [root for root, *_ in calls] == [READ, READ, COUNTS, READ, WRITE] + ([SMS, READ, WRITE] if with_sms else []) + [READ]
    assert calls[3][1]["input"]["page"] == calls[-1][1]["input"]["page"] == 0
    assert calls[4][1] == {"operation": "READ", "notifications": ["fixture-id-first"]}
    after = coordinator.management_history()["sources"]
    assert after["inbox_ALARM"]["value"]["items"][0]["unread"] is False
    assert after["counts"]["state"] == "unconfirmed"
    assert "fixture-id-first" not in repr(after) and "012345" not in repr(after)
    if not with_sms:
        reverse = (await open_review(ws, entry, selection(coordinator)))["result"]
        url = "/api/config/config_entries/flow/" + reverse["flow_id"]
        assert (await (await http.get(url)).json())["step_id"] == "inbox_mark_unread"
        assert (await submit(http, url, {"inbox_confirm": True}))["reason"] == "inbox_read_saved"
        assert messages[0]["unread"] is True


@pytest.mark.parametrize("fault", ["cancel", "role", "session", "device", "origin", "expiry"])
async def test_cancel_or_changed_authority_stops_before_provider_call(hass, mailbox, hass_ws_client, hass_client, fault):
    entry, coordinator, calls, _, _ = mailbox
    await coordinator.async_manage_installation(A.LIST_INBOX, frozenset(), {})
    ws, http = await hass_ws_client(), await hass_client()
    chosen = selection(coordinator)
    opened = (await open_review(ws, entry, chosen))["result"]
    url = "/api/config/config_entries/flow/" + opened["flow_id"]
    if fault == "cancel":
        assert (await http.delete(url)).status == 200
        reopened = (await open_review(ws, entry, chosen))["result"]
        assert reopened["type"] == "form"
        assert (await http.delete("/api/config/config_entries/flow/" + reopened["flow_id"])).status == 200
    else:
        if fault == "role": coordinator.data["detailed_installation"]["installation"]["role"] = "MEMBER"
        if fault == "session": coordinator.get_session_hash.return_value = "other"
        if fault == "device":
            registry = dr.async_get(hass)
            device = registry.async_get_device_by_identifier(("my_verisure", entry.entry_id), entry.entry_id)
            registry.async_remove_device(device.id)
        if fault == "origin":
            await coordinator.async_manage_installation(A.LIST_INBOX, frozenset(), {})
            calls.pop()
        if fault == "expiry":
            real = coordinator._inbox_review.request.scope
            coordinator._inbox_review.request = replace(coordinator._inbox_review.request, scope=replace(real, deadline=real.opened_at))
        assert (await submit(http, url, {"inbox_confirm": True}))["reason"] == "inbox_read_unavailable"
    assert [root for root, *_ in calls] == [READ]


@pytest.mark.parametrize("failure,reason", [
    ("follow", "inbox_read_accepted"), ("auth_type", "inbox_read_intervention"), ("send_failed", "inbox_read_sms_unconfirmed"),
    ("pause", "inbox_read_paused"),
])
async def test_failure_remains_explicit_without_retry(mailbox, hass_ws_client, hass_client, failure, reason):
    entry, coordinator, calls, messages, mode = mailbox
    mode["sms"] = failure != "follow"
    mode[failure] = {"follow": False, "auth_type": "OTP-DEVICE", "send_failed": True, "pause": True}[failure]
    await coordinator.async_manage_installation(A.LIST_INBOX, frozenset(), {})
    ws, http = await hass_ws_client(), await hass_client()
    opened = (await open_review(ws, entry, selection(coordinator)))["result"]
    url = "/api/config/config_entries/flow/" + opened["flow_id"]
    result = await submit(http, url, {"inbox_confirm": True})
    if failure == "send_failed":
        result = await submit(http, url, {"phone_id": "0"})
    assert result["reason"] == reason
    assert messages[0]["unread"] is True
    assert [root for root, *_ in calls] == [READ, READ, WRITE] + {"follow": [READ], "auth_type": [], "send_failed": [SMS], "pause": []}[failure]


async def test_duplicate_origin_and_untrusted_selection_never_open(mailbox, hass_ws_client, hass_read_only_access_token, hass_client):
    entry, coordinator, calls, _, mode = mailbox
    mode["duplicate"] = True
    await coordinator.async_manage_installation(A.LIST_INBOX, frozenset(), {})
    cursor = coordinator.management_history()["sources"]["inbox_ALARM"]["next_cursor"]
    await coordinator.async_manage_installation(A.LIST_INBOX, frozenset(), {"cursor": cursor})
    ws = await hass_ws_client()
    target = selection(coordinator)
    assert (await open_review(ws, entry, target))["result"]["reason"] == "inbox_read_unavailable"
    others = await hass_ws_client(access_token=hass_read_only_access_token)
    allowed = selection(coordinator, 1)
    assert (await open_review(others, entry, allowed))["success"] is False
    assert (await open_review(ws, SimpleNamespace(entry_id="unknown-entry"), allowed))["success"] is False
    for malformed in (None, {**allowed, "page": 1}, {**allowed, "receipt": True}, {**allowed, "reference": "PRIVATE"},
                      {**allowed, "category": "NEWS"}, {**allowed, "instance": "not-an-instance"}):
        result = await open_review(ws, entry, malformed)
        assert not result["success"] and "PRIVATE" not in repr(result)
    opened = (await open_review(ws, entry, allowed))["result"]
    assert opened["type"] == "form"
    http = await hass_client()
    assert (await http.delete("/api/config/config_entries/flow/" + opened["flow_id"])).status == 200
    assert [root for root, *_ in calls] == [READ, READ]


async def test_competing_submit_cannot_dispatch_twice(mailbox, hass_ws_client, hass_client):
    entry, coordinator, calls, _, mode = mailbox
    await coordinator.async_manage_installation(A.LIST_INBOX, frozenset(), {})
    entered, release = asyncio.Event(), asyncio.Event()

    async def block():
        entered.set()
        await release.wait()

    mode["block"] = block
    ws, http = await hass_ws_client(), await hass_client()
    opened = (await open_review(ws, entry, selection(coordinator)))["result"]
    url = "/api/config/config_entries/flow/" + opened["flow_id"]
    task = asyncio.create_task(submit(http, url, {"inbox_confirm": True}))
    try:
        await asyncio.wait_for(entered.wait(), 5)
        competing = await submit(http, url, {"inbox_confirm": True})
        assert competing["errors"] == {"base": "inbox_busy"}
    finally:
        release.set()
    assert (await task)["reason"] == "inbox_read_saved"
    assert sum(root == WRITE for root, *_ in calls) == 1


async def test_stale_form_steps_do_not_apply_a_different_direction(mailbox, hass_owner_user):
    _, coordinator, calls, _, _ = mailbox
    await coordinator.async_manage_installation(A.LIST_INBOX, frozenset(), {})
    flow = InboxReadConfigFlow(coordinator, hass_owner_user, InboxSelection.parse(selection(coordinator)),
        lambda **fields: fields, lambda **fields: fields, lambda: None)
    assert flow.start()["step_id"] == "inbox_mark_read"
    assert (await flow.step("inbox_mark_read", None))["step_id"] == "inbox_mark_read"
    assert (await flow.step("inbox_mark_unread", {"inbox_confirm": True}))["reason"] == "inbox_read_expired"
    assert (await flow.step("inbox_mark_read", {}))["reason"] == "inbox_read_expired"
    assert [root for root, *_ in calls] == [READ]


async def test_removal_of_the_initiating_admin_closes_the_review(hass, mailbox, hass_owner_user):
    _, coordinator, calls, _, _ = mailbox
    await coordinator.async_manage_installation(A.LIST_INBOX, frozenset(), {})
    expired = []
    flow = InboxReadConfigFlow(coordinator, hass_owner_user, InboxSelection.parse(selection(coordinator)),
        lambda **fields: fields, lambda **fields: fields, lambda: expired.append(True))
    assert flow.start()["step_id"] == "inbox_mark_read"
    hass.bus.async_fire(EVENT_USER_REMOVED, {"user_id": "unrelated-fixture"})
    assert coordinator.__dict__.get("_inbox_review") is not None
    hass.bus.async_fire(EVENT_USER_REMOVED, {"user_id": hass_owner_user.id})
    assert expired == [True] and coordinator.__dict__.get("_inbox_review") is None
    assert (await flow.step("inbox_mark_read", {"inbox_confirm": True}))["reason"] == "inbox_read_expired"
    assert [root for root, *_ in calls] == [READ]


@pytest.mark.parametrize("change", ["role", "session", "pending"])
async def test_verified_page_cannot_publish_across_authority_or_active_collection(mailbox, change):
    _, coordinator, calls, messages, _ = mailbox
    await coordinator.async_manage_installation(A.LIST_INBOX, frozenset(), {})
    review = coordinator.open_inbox_review(InboxSelection.parse(selection(coordinator)))
    private = coordinator._history_results()
    context, _ = coordinator._private_history_scope()
    page = inbox_page({"category": "ALARM", "pages": 2, "notifications": [messages[0]]}, review.request.page, "test")
    if change == "role":
        coordinator.data["detailed_installation"]["installation"]["role"] = "MEMBER"
    elif change == "session":
        coordinator.get_session_hash.return_value = "different"
    else:
        pending = private.begin(context, A.GET_INBOX_COUNTS, {})
    private.finish_inbox_change(review.request, page)
    if change == "pending":
        assert private.view()["sources"]["counts"]["state"] == "pending"
        assert private.view()["sources"]["inbox_ALARM"]["state"] == "unconfirmed"
        private.fail(pending)
    elif change == "role":
        assert private.view()["sources"] == {}
    else:
        assert private.view()["sources"]["inbox_ALARM"]["state"] == "unknown"
    coordinator.release_inbox_review(review)
    assert [root for root, *_ in calls] == [READ]
