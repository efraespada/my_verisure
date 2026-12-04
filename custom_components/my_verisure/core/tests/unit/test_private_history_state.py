"""Volatile history authority, independent receipts and explicit continuation.

Generated with ha-integration@aurora-smart-home v1.1.0
https://github.com/tonylofgren/aurora-smart-home
"""

from copy import deepcopy
from dataclasses import replace

import pytest

from custom_components.my_verisure.core.application.inbox_read_state import InboxSelection
from custom_components.my_verisure.core.application.management import ManagementAction as A, ManagementContext, ManagementError
from custom_components.my_verisure.core.application.private_history import ActivityPage, InboxPage, activity_page, inbox_page
from custom_components.my_verisure.core.application.private_history_state import PrivateHistoryState


@pytest.fixture
def context():
    return ManagementContext("installation", "SDVFAST", "caps", {"506": {}, "89": {}})


def begin(state, context, action=A.LIST_ACTIVITY, values=None, now=0):
    return state.begin(context, "session", action, {} if values is None else values, now=now)


def result(token, identities=()):
    page = token.page
    if isinstance(page, ActivityPage):
        return activity_page({"reg": [{"idSignal": value, "time": "provider time", "alias": str(value)} for value in identities]}, page, "installation")
    if isinstance(page, InboxPage):
        return inbox_page({"category": page.category, "pages": 3, "notifications": [{"notificationId": str(value), "body": str(value)} for value in identities]}, page, "installation")
    return {"categories": [{"category": "ALARM", "unread": 0}], "reported_unread": 0}


def view(state, context, now=0):
    return state.view(context, "session", now=now)


def test_independent_explicit_pages_and_counters_keep_their_own_receipt_times(context):
    state = PrivateHistoryState()
    assert view(state, context)["sources"]["activity"]["state"] == "unknown"
    first = begin(state, context, values={"limit": 2})
    assert first.values == {"offset": 0, "limit": 2, "signal_types": [0]}
    receipt = state.confirm(first, result(first, [1, 2]), now=1, observed_at=100)
    activity = deepcopy(view(state, context, 1)["sources"]["activity"])
    assert receipt == {"instance_id": view(state, context, 1)["instance_id"], "source": "activity", "receipt": activity["receipt"]}
    assert len(activity["next_cursor"]) == 64
    counter = begin(state, context, A.GET_INBOX_COUNTS, now=2)
    assert counter.values == {}
    assert state.confirm(counter, result(counter), now=3, observed_at=102)
    snapshot = view(state, context, 3)
    assert snapshot["sources"]["activity"] == activity
    assert snapshot["sources"]["counts"]["value"]["reported_unread"] == 0
    assert snapshot["sources"]["activity"]["value"]["pages_read"] == [{"position": 0, "observed_at": 100, "added": 2}]
    snapshot["sources"].clear()
    assert len(view(state, context, 3)["sources"]) == 4
    assert "session" not in repr(state) and "provider time" not in repr(first)


def test_export_uses_current_non_empty_search_and_restarts_at_zero_after_continuation(context):
    state = PrivateHistoryState()
    initial = view(state, context)
    instance = initial["instance_id"]
    with pytest.raises(ManagementError):
        state.activity_export(instance, 1, now=0)

    empty = begin(state, context)
    first = state.confirm(empty, result(empty), now=1, observed_at=100)
    with pytest.raises(ManagementError):
        state.activity_export(instance, first["receipt"], now=2)

    token = begin(state, context, values={"limit": 1, "date_from": "2028-02-29", "signal_types": [25, 26]}, now=2)
    first = state.confirm(token, result(token, [1]), now=3, observed_at=102)
    cursor = view(state, context, 3)["sources"]["activity"]["next_cursor"]
    token = begin(state, context, values={"cursor": cursor}, now=4)
    with pytest.raises(ManagementError):
        state.activity_export(instance, first["receipt"], now=4)
    latest = state.confirm(token, result(token, [2]), now=5, observed_at=104)
    page = state.activity_export(instance, latest["receipt"], now=304)
    assert page == ActivityPage(0, 1, "2028-02-29", None, (25, 26))
    for wrong_instance, wrong_receipt, now in (("bad", latest["receipt"], 5), (instance, first["receipt"], 5),
                                                (instance, latest["receipt"], 305)):
        with pytest.raises(ManagementError):
            state.activity_export(wrong_instance, wrong_receipt, now=now)


def test_continuation_is_consumed_bound_to_query_and_deduplicates_overlap(context):
    state = PrivateHistoryState()
    token = begin(state, context, values={"limit": 2, "date_from": "2028-02-29", "date_to": "2028-03-01"})
    state.confirm(token, result(token, [1, 2]), now=1, observed_at=100)
    cursor = view(state, context, 1)["sources"]["activity"]["next_cursor"]
    for action, values in [(A.LIST_INBOX, {"cursor": cursor}), (A.LIST_ACTIVITY, {"cursor": cursor, "limit": 1}), (A.LIST_ACTIVITY, {"cursor": "bad"})]:
        with pytest.raises(ManagementError):
            begin(state, context, action, values, now=2)
    more = begin(state, context, values={"cursor": cursor}, now=2)
    assert more.values == {"offset": 2, "limit": 2, "signal_types": [0], "date_from": "2028-02-29", "date_to": "2028-03-01"}
    with pytest.raises(ManagementError):
        begin(state, context, values={"cursor": cursor}, now=2)
    state.confirm(more, result(more, [2, 3]), now=3, observed_at=102)
    observed = view(state, context, 3)["sources"]["activity"]
    assert len(observed["value"]["items"]) == 3
    assert observed["value"]["query"] == more.values
    assert observed["value"]["pages_read"] == [{"position": 0, "observed_at": 100, "added": 2}, {"position": 2, "observed_at": 102, "added": 1}]
    with pytest.raises(ManagementError):
        begin(state, context, values={"cursor": cursor}, now=4)
    new = begin(state, context, values={"limit": 1}, now=4)
    state.confirm(new, result(new, [4]), now=5, observed_at=104)
    assert len(view(state, context, 5)["sources"]["activity"]["value"]["items"]) == 1


def test_inbox_categories_are_separate_and_last_page_has_no_continuation(context):
    state = PrivateHistoryState()
    alarm = begin(state, context, A.LIST_INBOX)
    assert alarm.values == {"category": "ALARM", "page": 0}
    state.confirm(alarm, result(alarm, [1]), now=1, observed_at=100)
    first = deepcopy(view(state, context, 1)["sources"]["inbox_ALARM"])
    event = begin(state, context, A.LIST_INBOX, {"category": "EVENT", "page": 2}, now=2)
    state.confirm(event, result(event, []), now=3, observed_at=102)
    snapshot = view(state, context, 3)
    assert snapshot["sources"]["inbox_ALARM"] == first
    assert snapshot["sources"]["inbox_EVENT"]["next_cursor"] is None
    more = begin(state, context, A.LIST_INBOX, {"cursor": first["next_cursor"]}, now=4)
    assert more.values == {"category": "ALARM", "page": 1}
    state.confirm(more, result(more, [1, 2]), now=5, observed_at=104)
    assert len(view(state, context, 5)["sources"]["inbox_ALARM"]["value"]["items"]) == 2


def test_inbox_edit_origin_has_its_own_age_and_unknown_state_is_read_only(context):
    state = PrivateHistoryState()
    before = begin(state, context, A.LIST_INBOX)
    first = result(before, [1])
    first["items"][0].update(occurred_at="Provider time", unread=True)
    state.confirm(before, first, now=1, observed_at=100)
    cursor = view(state, context, 1)["sources"]["inbox_ALARM"]["next_cursor"]
    more = begin(state, context, A.LIST_INBOX, {"cursor": cursor}, now=100)
    then = result(more, [2, 3])
    then["items"][0].update(occurred_at="Provider time", unread=False)
    state.confirm(more, then, now=101, observed_at=200)
    current = view(state, context, 101)
    alarm = current["sources"]["inbox_ALARM"]
    refs = [row["reference"] for row in alarm["value"]["items"]]
    scoped = lambda number: InboxSelection(current["instance_id"], "ALARM", alarm["receipt"], refs[number])
    assert alarm["editable"] == refs[:2]
    assert state.inbox_message(scoped(1), now=101)[0].page == 1
    assert state.inbox_message(scoped(0), now=300)[0].page == 0
    for rejected, at in [(scoped(0), 301), (scoped(2), 101), (replace(scoped(1), instance="0" * 32), 101)]:
        with pytest.raises(ManagementError):
            state.inbox_message(rejected, now=at)
    assert view(state, context, 301)["sources"]["inbox_ALARM"]["editable"] == [refs[1]]


@pytest.mark.parametrize("change", ["session", "panel", "installation", "capabilities", "services"])
def test_scope_change_discards_private_content_and_rejects_late_publication(context, change):
    state = PrivateHistoryState()
    token = begin(state, context)
    session = "other" if change == "session" else "session"
    changes = {"panel": "SDVECU", "installation": "other", "capabilities": "other", "services": {"89": {}}}
    updated = context if change == "session" else replace(context, **{"installation_id" if change == "installation" else change: changes[change]})
    state.synchronize(updated, session)
    assert not state.confirm(token, result(token, [1]), now=1, observed_at=100)
    assert "provider time" not in repr(state.view(updated, session, now=1))


@pytest.mark.parametrize("context_value,session", [(None, "session"), ("bad", "session"), (None, None)])
def test_unavailable_scope_has_no_observations(context_value, session):
    state = PrivateHistoryState()
    assert not state.synchronize(context_value, session)
    assert state.view(context_value, session, now=0)["sources"] == {}
    assert state.next_expiry() is None


def test_expiry_failure_forgery_and_recovery_never_replay_a_read(context):
    state = PrivateHistoryState()
    token = begin(state, context, values={"limit": 1})
    assert state.next_expiry() == 300
    assert not state.confirm(replace(token), result(token, [1]), now=1, observed_at=100)
    assert not state.fail(replace(token))
    state.confirm(token, result(token, [1]), now=1, observed_at=100)
    cursor = view(state, context, 1)["sources"]["activity"]["next_cursor"]
    state.expire(now=301)
    assert state.next_expiry() is None
    stale = view(state, context, 301)["sources"]["activity"]
    assert stale["state"] == "stale" and stale["value"] is None and stale["next_cursor"] is None
    assert len(stale["last_confirmed"]["value"]["items"]) == 1
    with pytest.raises(ManagementError):
        begin(state, context, values={"cursor": cursor}, now=301)
    pending = begin(state, context, now=302)
    state.expire(now=602)
    assert view(state, context, 602)["sources"]["activity"]["state"] == "unconfirmed"
    assert not state.confirm(pending, result(pending), now=603, observed_at=1000)
    recovered = begin(state, context, now=604)
    assert not state.confirm(recovered, {"items": [], "PRIVATE": "token"}, now=605, observed_at=1001)
    recovered = begin(state, context, now=606)
    assert state.confirm(recovered, result(recovered), now=607, observed_at=1002)
    assert view(state, context, 607)["sources"]["activity"]["state"] == "confirmed"
    assert not state.fail(recovered)


def test_private_collection_and_page_provenance_are_bounded(context):
    state = PrivateHistoryState()
    token = begin(state, context, A.LIST_INBOX)
    state.confirm(token, result(token, range(150)), now=1, observed_at=100)
    cursor = view(state, context, 1)["sources"]["inbox_ALARM"]["next_cursor"]
    more = begin(state, context, A.LIST_INBOX, {"cursor": cursor}, now=2)
    state.confirm(more, result(more, range(150, 300)), now=3, observed_at=102)
    snapshot = view(state, context, 3)["sources"]["inbox_ALARM"]
    assert len(snapshot["value"]["items"]) == 200 and snapshot["value"]["capped"] is True
    assert snapshot["next_cursor"] is None


@pytest.mark.parametrize("value", [True, -1, float("nan"), float("inf"), 10**400, "1", None])
def test_invalid_clock_is_rejected_without_exposing_intent(context, value):
    state = PrivateHistoryState()
    with pytest.raises(ManagementError):
        begin(state, context, now=value)


@pytest.mark.parametrize("field,value", [("panel", []), ("panel", "UNKNOWN"), ("installation_id", None), ("installation_id", "\x00"), ("installation_id", "x" * 129), ("services", {}), ("services", []), ("capabilities", ""), ("capabilities", "x" * 16385)])
def test_invalid_or_unentitled_context_fails_closed(context, field, value):
    state = PrivateHistoryState()
    invalid = replace(context, **{field: value})
    assert not state.synchronize(invalid, "session")
    with pytest.raises(ManagementError):
        begin(state, invalid)


@pytest.mark.parametrize("action,values", [(A.LIST_ACTIVITY, None), (A.RENAME_KEY, {}), ("list_activity", {}), (A.GET_INBOX_COUNTS, {"operation": "READ"}), (A.LIST_ACTIVITY, {"cursor": None})])
def test_invalid_intent_or_cursor_is_rejected(context, action, values):
    state = PrivateHistoryState()
    with pytest.raises(ManagementError):
        state.begin(context, "session", action, values, now=0)
    assert state.next_expiry() is None
    restricted = replace(context, services={"89": {}})
    with pytest.raises(ManagementError):
        begin(state, restricted)


@pytest.mark.parametrize("now,wall", [(300, 100), (-1, 100), (1, float("nan")), (1, 10**400)])
def test_expired_or_invalid_result_time_consumes_intent(context, now, wall):
    state = PrivateHistoryState()
    token = begin(state, context)
    assert not state.confirm(token, result(token), now=now, observed_at=wall)
    assert view(state, context, 301)["sources"]["activity"]["state"] == "unconfirmed"


def test_page_provenance_limit_and_offset_limit_stop_continuation(context):
    state = PrivateHistoryState()
    token = begin(state, context, values={"limit": 1})
    for index in range(20):
        state.confirm(token, result(token, [1]), now=index + 1, observed_at=100 + index)
        snapshot = view(state, context, index + 1)["sources"]["activity"]
        if index < 19:
            token = begin(state, context, values={"cursor": snapshot["next_cursor"]}, now=index + 1)
    assert len(snapshot["value"]["pages_read"]) == 20 and snapshot["value"]["capped"] is True
    assert snapshot["next_cursor"] is None
    token = begin(state, context, values={"offset": 10000, "limit": 1}, now=30)
    state.confirm(token, result(token, [1]), now=31, observed_at=130)
    assert view(state, context, 31)["sources"]["activity"]["next_cursor"] is None


def test_conflicting_record_on_later_page_does_not_replace_confirmed_history(context):
    state = PrivateHistoryState()
    token = begin(state, context, values={"limit": 1})
    state.confirm(token, result(token, [1]), now=1, observed_at=100)
    cursor = view(state, context, 1)["sources"]["activity"]["next_cursor"]
    more = begin(state, context, values={"cursor": cursor}, now=2)
    conflicting = result(more, [1]); conflicting["items"][0]["title"] = "Changed title"
    assert not state.confirm(more, conflicting, now=3, observed_at=102)
    observed = view(state, context, 3)["sources"]["activity"]
    assert observed["state"] == "unconfirmed" and observed["last_confirmed"]["observed_at"] == 100
