"""Private history contracts with invented records and no provider connection.

Generated with ha-integration@aurora-smart-home v1.1.0
https://github.com/tonylofgren/aurora-smart-home
"""

from copy import deepcopy

import pytest

from custom_components.my_verisure.core.application.management import ManagementError
from custom_components.my_verisure.core.application.private_history import (
    ActivityPage, InboxPage, activity_page, inbox_counts, inbox_page, validate_history_result,
)


def test_activity_request_uses_observed_defaults_and_provider_wall_dates():
    request = ActivityPage.parse({})
    assert request.variables() == {"offset": 0, "numRows": 30, "timeFilter": "LASTMONTH", "singleActivityFilter": [0]}
    values = {"offset": 30, "limit": 5, "date_from": "2028-02-29", "date_to": "2028-03-01", "signal_types": [32, 31, 31]}
    request = ActivityPage.parse(values)
    values["signal_types"].clear()
    assert request.variables() == {"offset": 30, "numRows": 5, "timeFilter": "BETWEENTIMESTAMPS", "dateFrom": "2028-02-29 00:00:00", "dateTo": "2028-03-01 23:59:00", "singleActivityFilter": [31, 32]}
    assert "2028" not in repr(request)
    assert ActivityPage.parse({"date_to": "0001-01-01"}).variables()["dateTo"] == "0001-01-01 23:59:00"
    assert ActivityPage.parse({"date_from": "2028-02-29"}).variables()["timeFilter"] == "BETWEENTIMESTAMPS"


@pytest.mark.parametrize("values", [
    None, [], {"request": "PRIVATE"}, {"offset": True}, {"offset": -1}, {"offset": 10001},
    {"limit": False}, {"limit": 0}, {"limit": 31}, {"limit": 1.0},
    {"date_from": None}, {"date_from": "2027-02-29"}, {"date_to": "0000-01-01"},
    {"date_from": "２０２８-01-01"}, {"date_to": "2028-01-01T00:00:00Z"},
    {"date_from": "2028-03-01", "date_to": "2028-02-29"},
    {"signal_types": []}, {"signal_types": "1"}, {"signal_types": [True]},
    {"signal_types": [-1]}, {"signal_types": [1000000]}, {"signal_types": [0, 1]},
    {"signal_types": list(range(129))},
])
def test_activity_request_rejects_unbounded_or_ambiguous_values(values):
    with pytest.raises(ManagementError) as error:
        ActivityPage.parse(values)
    assert "PRIVATE" not in str(error.value)


def test_inbox_request_has_no_native_news_or_arbitrary_operation():
    assert InboxPage.parse({}).variables() == {"input": {"category": "ALARM", "page": 0}}
    request = InboxPage.parse({"category": "EVENT", "page": 2})
    assert request.variables() == {"input": {"category": "EVENT", "page": 2}}
    assert "EVENT" not in repr(request)


@pytest.mark.parametrize("values", [None, [], {"category": "NEWS"}, {"category": []}, {"page": True}, {"page": -1}, {"page": 10000}, {"operation": "READ"}])
def test_inbox_request_rejects_native_or_mutating_inputs(values):
    with pytest.raises(ManagementError):
        InboxPage.parse(values)


def test_activity_projection_keeps_private_text_but_removes_provider_action_fields():
    request = ActivityPage.parse({"limit": 2})
    row = {"idSignal": 0, "time": "provider time", "type": 0, "signalType": 31, "alias": "<literal>", "device": "opaque", "deviceName": "Synthetic detector", "myVerisureUser": "Synthetic actor", "source": "App", "img": 0, "incidenceId": None, "token": "PRIVATE", "extraAttributes": {"url": "PRIVATE"}}
    payload = {"reg": [row, deepcopy(row)]}
    result = activity_page(payload, request, "installation")
    assert len(result["items"]) == 1 and result["more_possible"] is True
    item = result["items"][0]
    assert item["title"] == "<literal>" and item["kind"] == 0
    assert item["has_media"] is False and item["incident_reported"] is False
    assert item["occurred_at"] == "provider time" and len(item["reference"]) == 64
    assert "PRIVATE" not in repr(result) and "opaque" not in repr(result)
    assert item["reference"] != activity_page({"reg": [row]}, request, "other")["items"][0]["reference"]
    row["alias"] = "Changed title"
    assert result["items"][0]["title"] == "<literal>"
    with pytest.raises(ManagementError):
        activity_page(payload, request, "installation")


def test_unknown_activity_identity_is_not_fabricated_and_unknown_values_are_not_zero():
    rows = [{"img": True, "incidenceId": ""}, {"idSignal": False, "type": 1.5, "time": 0, "alias": "\x00", "img": -1}, {"idSignal": "x", "img": 2, "incidenceId": "reported", "alias": "x" * 129}]
    result = activity_page({"reg": rows}, ActivityPage.parse({}), "installation")
    assert len(result["items"]) == 3
    first, second, third = result["items"]
    assert first["reference"] is None and first["has_media"] is None and first["incident_reported"] is False
    assert second["kind"] is None and second["occurred_at"] is None
    assert third["has_media"] is True and third["incident_reported"] is True and third["title"] is None
    assert activity_page({"reg": []}, ActivityPage.parse({}), "installation")["items"] == []


@pytest.mark.parametrize("payload", [None, [], {}, {"reg": None}, {"reg": [None]}, {"reg": [{}, {}]}])
def test_activity_projection_requires_a_bounded_real_page(payload):
    with pytest.raises(ManagementError):
        activity_page(payload, ActivityPage.parse({"limit": 1}), "installation")


def test_inbox_projection_is_category_scoped_literal_and_read_only():
    request = InboxPage.parse({})
    row = {"notificationId": "id", "title": "Synthetic notice", "body": "<a>literal</a>\nNext line", "creationDate": "provider time", "unread": False, "request": "READ", "extraAttributes": "PRIVATE", "token": "PRIVATE"}
    payload = {"category": "ALARM", "pages": 1, "notifications": [row, deepcopy(row)]}
    result = inbox_page(payload, request, "installation")
    assert result["pages"] == 1 and len(result["items"]) == 1
    item = result["items"][0]
    assert item["unread"] is False and item["body"] == row["body"] and len(item["reference"]) == 64
    assert "PRIVATE" not in repr(result) and "READ" not in repr(result)
    row["body"] = "Changed body"
    with pytest.raises(ManagementError):
        inbox_page(payload, request, "installation")


def test_inbox_unknowns_and_confirmed_empty_are_distinct():
    result = inbox_page({"category": "EVENT", "pages": 1, "notifications": [{"notificationId": None, "body": "x" * 8193, "unread": 0}]}, InboxPage.parse({"category": "EVENT"}), "installation")
    assert result["items"][0]["reference"] is None and result["items"][0]["unread"] is None and result["items"][0]["body"] is None
    assert inbox_page({"category": "ALARM", "pages": 0, "notifications": []}, InboxPage.parse({}), "installation")["items"] == []


@pytest.mark.parametrize("payload", [None, [], {}, {"category": "EVENT", "pages": 1, "notifications": []}, {"category": "ALARM", "pages": True, "notifications": []}, {"category": "ALARM", "pages": -1, "notifications": []}, {"category": "ALARM", "pages": 10001, "notifications": []}, {"category": "ALARM", "pages": 0, "notifications": [{}]}, {"category": "ALARM", "pages": 1, "notifications": [None]}, {"category": "ALARM", "pages": 1, "notifications": [{}] * 201}])
def test_inbox_projection_rejects_wrong_scope_or_impossible_paging(payload):
    with pytest.raises(ManagementError):
        inbox_page(payload, InboxPage.parse({}), "installation")


def test_counts_keep_categories_and_unknown_counts_separate_from_native_news():
    result = inbox_counts({"categories": [{"category": "ALARM", "unread": 0}, {"category": "EVENT", "unread": "2"}]})
    assert result == {"categories": [{"category": "ALARM", "unread": 0}, {"category": "EVENT", "unread": 2}], "reported_unread": 2}
    assert inbox_counts({"categories": []}) == {"categories": [], "reported_unread": 0}
    assert inbox_counts({"categories": [{"category": "OTHER", "unread": None}]})["reported_unread"] is None


@pytest.mark.parametrize("value", [True, False, -1, 1000001, 0.0, "-1", "1.5", "nan", "", "x" * 10000])
def test_malformed_counts_are_unknown_not_zero(value):
    assert inbox_counts({"categories": [{"category": "ALARM", "unread": value}]}) == {"categories": [{"category": "ALARM", "unread": None}], "reported_unread": None}


@pytest.mark.parametrize("payload", [None, [], {}, {"categories": None}, {"categories": [None]}, {"categories": [{}]}, {"categories": [{"category": "bad space"}]}, {"categories": [{"category": "ALARM"}, {"category": "ALARM"}]}, {"categories": [{}] * 33}])
def test_counts_reject_ambiguous_or_unbounded_categories(payload):
    with pytest.raises(ManagementError):
        inbox_counts(payload)


@pytest.mark.parametrize("installation", [None, "", " ", "x" * 129, "\x00"])
def test_projection_requires_a_bounded_installation_scope(installation):
    with pytest.raises(ManagementError):
        activity_page({"reg": []}, ActivityPage.parse({}), installation)
    with pytest.raises(ManagementError):
        inbox_page({"category": "ALARM", "pages": 0, "notifications": []}, InboxPage.parse({}), installation)


def test_projected_results_are_bounded_again_before_shared_publication():
    activity = ActivityPage.parse({"limit": 1})
    result = activity_page({"reg": [{"idSignal": 1, "img": 1}]}, activity, "installation")
    assert validate_history_result("activity", result, activity) == result
    inbox = InboxPage.parse({})
    page = inbox_page({"category": "ALARM", "pages": 1, "notifications": [{"notificationId": "id", "body": "Literal"}]}, inbox, "installation")
    assert validate_history_result("inbox_ALARM", page, inbox) == page
    counts = inbox_counts({"categories": [{"category": "EVENT", "unread": 1000000}]})
    assert validate_history_result("counts", counts, None) == counts
    assert inbox_counts({"categories": [{"category": "ALARM", "unread": "1000001"}]})["reported_unread"] is None
    assert activity_page({"reg": [{"idSignal": 2**64}]}, activity, "installation")["items"][0]["reference"] is None
    assert inbox_page({"category": "EVENT", "pages": 10000, "notifications": []}, InboxPage.parse({"category": "EVENT", "page": 9999}), "installation")["page"] == 9999


@pytest.mark.parametrize("source,result,page_request", [
    ("activity", None, ActivityPage.parse({})),
    ("activity", {"items": [], "offset": 1, "limit": 30, "more_possible": False}, ActivityPage.parse({})),
    ("activity", {"items": [], "offset": 0, "limit": 30, "more_possible": 0}, ActivityPage.parse({})),
    ("activity", {"items": [], "offset": 0, "limit": 30, "more_possible": False, "token": "PRIVATE"}, ActivityPage.parse({})),
    ("activity", {"items": [{}], "offset": 0, "limit": 30, "more_possible": False}, ActivityPage.parse({})),
    ("activity", {"items": [None], "offset": 0, "limit": 30, "more_possible": False}, ActivityPage.parse({})),
    ("activity", {"items": [{}] * 31, "offset": 0, "limit": 30, "more_possible": True}, ActivityPage.parse({})),
    ("activity", {"items": [], "offset": 0, "limit": 30, "more_possible": False}, None),
    ("inbox_ALARM", {"category": "EVENT", "page": 0, "pages": 1, "items": []}, InboxPage.parse({})),
    ("inbox_ALARM", {"category": "ALARM", "page": 1, "pages": 1, "items": []}, InboxPage.parse({})),
    ("inbox_ALARM", {"category": "ALARM", "page": 0, "pages": True, "items": []}, InboxPage.parse({})),
    ("inbox_ALARM", {"category": "ALARM", "page": 0, "pages": 0, "items": [{}]}, InboxPage.parse({})),
    ("inbox_ALARM", {"category": "ALARM", "page": 0, "pages": 1, "items": []}, None),
    ("counts", {"categories": [], "reported_unread": 1}, None),
    ("counts", {"categories": [], "reported_unread": False}, None),
    ("counts", {"categories": [{"category": "EVENT", "unread": True}], "reported_unread": 0}, None),
    ("counts", {"categories": [], "reported_unread": 0, "token": "PRIVATE"}, None),
    ("unknown", {}, None),
])
def test_shared_publication_rejects_malformed_or_wrong_query_results(source, result, page_request):
    with pytest.raises(ManagementError):
        validate_history_result(source, result, page_request)


@pytest.mark.parametrize("field,value", [("reference", "raw-id"), ("title", "x" * 129), ("kind", True), ("has_media", 0), ("occurred_at", 123)])
def test_shared_publication_rejects_invalid_record_fields(field, value):
    request = ActivityPage.parse({})
    result = activity_page({"reg": [{}]}, request, "installation")
    result["items"][0][field] = value
    with pytest.raises(ManagementError):
        validate_history_result("activity", result, request)
