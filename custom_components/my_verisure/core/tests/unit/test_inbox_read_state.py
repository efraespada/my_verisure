"""Verify read-state safety against invented inbox messages and sessions.

Generated with ha-integration@aurora-smart-home v1.1.0
https://github.com/tonylofgren/aurora-smart-home
"""

from dataclasses import replace

import pytest

from custom_components.my_verisure.core.application.inbox_read_state import (
    InboxReadRequest,
    InboxReadScope,
    inbox_change_target,
)
from custom_components.my_verisure.core.application.management import ManagementContext, ManagementError
from custom_components.my_verisure.core.application.private_history import InboxPage, inbox_page


@pytest.fixture
def observation():
    context = ManagementContext("fixture-installation", "SDVFAST", "caps", {"89": {}})
    page = InboxPage("EVENT", 1)
    row = {"notificationId": "fixture-item", "title": "Synthetic", "body": "Example",
           "creationDate": "2026-12-03 14:14:00", "unread": True}
    payload = {"res": "OK", "category": "EVENT", "pages": 2, "notifications": [row]}
    item = inbox_page(payload, page, context.installation_id)["items"][0]
    return context, page, row, payload, item


@pytest.mark.parametrize("unread", [True, False])
def test_packet_binds_one_message_and_one_explicit_direction(observation, unread):
    context, page, row, payload, _ = observation
    row["unread"] = unread
    item = inbox_page(payload, page, context.installation_id)["items"][0]
    scope = InboxReadScope.open(context, "fixture-session", now=30)
    request = InboxReadRequest.from_review(scope, page, item)
    assert request.desired_unread is not unread
    resolved = inbox_change_target(payload, request, unread=unread)
    assert resolved.variables() == {"operation": "READ" if unread else "UNREAD", "notifications": ["fixture-item"]}
    assert all(value not in repr(request) for value in ("fixture-item", "Synthetic", "Example", "fixture-session"))
    assert "fixture-item" not in repr(resolved)


@pytest.mark.parametrize("change", ["duplicate", "absent", "type", "state", "content", "category", "page", "result", "null", "unknown"])
def test_fresh_slot_and_review_must_still_match(observation, change):
    context, page, row, payload, item = observation
    request = InboxReadRequest.from_review(InboxReadScope.open(context, "fixture-session", now=0), page, item)
    match change:
        case "duplicate":
            payload["notifications"].append(dict(row))
        case "absent":
            payload["notifications"] = []
        case "type":
            row["notificationId"] = 123
        case "state":
            row["unread"] = False
        case "content":
            row["body"] = "Changed"
        case "category":
            payload["category"] = "ALARM"
        case "page":
            payload["pages"] = 1
        case "result":
            payload["res"] = "DENIED"
        case "null":
            payload = None
        case "unknown":
            row["unread"] = None
    with pytest.raises(ManagementError):
        inbox_change_target(payload, request, unread=True)


def test_scope_rejects_replaced_session_installation_caps_entitlement_or_expiry(observation):
    context, _, _, _, _ = observation
    scope = InboxReadScope.open(context, "fixture-session", now=10)
    scope.require_context(context, "fixture-session")
    scope.require_time(309.999)
    for changed, session in (
        (context, "different"),
        (replace(context, installation_id="different"), "fixture-session"),
        (replace(context, capabilities="different"), "fixture-session"),
        (replace(context, services={}), "fixture-session"),
    ):
        with pytest.raises(ManagementError):
            scope.require_context(changed, session)
    for clock in (9.999, 310, float("nan")):
        with pytest.raises(ManagementError):
            scope.require_time(clock)


@pytest.mark.parametrize("override", [
    {"reference": None}, {"reference": "bad"}, {"unread": 1}, {"unread": None},
    {"occurred_at": None}, {"occurred_at": " "},
])
def test_unknown_review_fields_do_not_create_mutation_intent(observation, override):
    context, page, _, _, item = observation
    with pytest.raises(ManagementError):
        InboxReadRequest.from_review(InboxReadScope.open(context, "fixture-session", now=0), page, {**item, **override})


@pytest.mark.parametrize("identifier", [123, " fixture-item", "fixture-item ", " "])
def test_display_identity_is_not_sufficient_for_a_mutation(observation, identifier):
    context, page, row, payload, _ = observation
    row["notificationId"] = identifier
    item = inbox_page(payload, page, context.installation_id)["items"][0]
    request = InboxReadRequest.from_review(InboxReadScope.open(context, "fixture-session", now=0), page, item)
    with pytest.raises(ManagementError):
        inbox_change_target(payload, request, unread=True)
