"""Verify the bounded private incident-history policy."""

from dataclasses import replace
import re

import pytest

from custom_components.my_verisure.core.application.incident_history import (
    INCIDENT_HISTORY_UNAVAILABLE, IncidentHistoryScope, IncidentSelections, incident_detail_view, incident_history_observation,
)
from custom_components.my_verisure.core.application.management import ManagementContext, ManagementError


def test_scope_is_bound_to_smart_notifications_and_current_installation_session():
    context = ManagementContext("fixture", "SDVFAST", "permissions", {"520": {}})
    scope = IncidentHistoryScope.open(context, "fixture-session")
    scope.require(context, "fixture-session")
    for changed, token in (
        (replace(context, services={}), "fixture-session"),
        (replace(context, panel=""), "fixture-session"),
        (replace(context, panel=1), "fixture-session"),
        (replace(context, capabilities=1), "fixture-session"),
        (replace(context, capabilities=" "), "fixture-session"),
        (context, None),
        (context, ""),
        (context, "other-session"),
        (replace(context, panel="SDVFSW"), "fixture-session"),
        (replace(context, capabilities="other"), "fixture-session"),
        (replace(context, installation_id="other"), "fixture-session"),
    ):
        with pytest.raises(ManagementError, match=INCIDENT_HISTORY_UNAVAILABLE):
            scope.require(changed, token)


def test_projects_reverse_order_distinguishing_unknown_status_and_time():
    payload = {"incidences": [
        {"incidenceNumber": 1, "date": 1790000000, "open": False, "contactPhone": "synthetic-private"},
        {"incidenceNumber": "event-2", "date": "1790000060", "open": True},
        {"incidenceNumber": "1", "date": "1790000000", "open": False},
        {"incidenceNumber": 3, "date": "private text", "open": "false"},
        {"incidenceNumber": 4, "date": True},
        {"incidenceNumber": 5, "date": 0},
        {"incidenceNumber": 6, "date": 253402300800},
        None, {"incidenceNumber": True}, {"incidenceNumber": "invalid identifier"},
        {"incidenceNumber": 2**53}, {"incidenceNumber": -1},
    ]}
    observation = incident_history_observation(payload)
    assert list(observation.rows_by_number.values()) == [{"date": None, "open": None}] * 4 + [
        {"date": 1790000000, "open": False}, {"date": 1790000060, "open": True},
    ]
    assert observation.omitted == 5


@pytest.mark.parametrize("payload", [
    None, {}, {"incidences": {}}, {"incidences": [{}] * 257},
    {"incidences": [{"incidenceNumber": 1, "open": False}, {"incidenceNumber": "1", "open": True}]},
])
def test_denies_malformed_oversized_or_contradictory_collection(payload):
    with pytest.raises(ManagementError, match=INCIDENT_HISTORY_UNAVAILABLE):
        incident_history_observation(payload)


def test_empty_collection_and_exact_row_limit():
    empty = incident_history_observation({"incidences": []})
    assert not empty.rows_by_number and empty.omitted == 0
    payload = {"incidences": [{"incidenceNumber": i + 1, "date": 253402300799, "open": False} for i in range(256)]}
    assert len(incident_history_observation(payload).rows_by_number) == 256


def test_detail_retains_only_safe_events_and_reported_dates():
    rows = [
        {"incidenceNumber": 31, "incidenceDate": 1780000000, "date": 1780000100, "template": "F1-Intrusion", "contactName": "fixture secret"},
        {"incidenceNumber": "31", "incidenceDate": "1780000000", "date": "1780000120", "template": "F2-Verify-1"},
        {"incidenceNumber": 31, "template": "fixture secret"},
        {"incidenceNumber": 31, "template": []},
    ]
    assert incident_detail_view(rows, 31) == {"incidence_date": 1780000000, "events": [
        {"date": None, "kind": "other"}, {"date": None, "kind": "other"},
        {"date": 1780000120, "kind": "verification"}, {"date": 1780000100, "kind": "intrusion_signal"},
    ]}
    assert incident_detail_view(rows[-1:], 31)["incidence_date"] is None


@pytest.mark.parametrize("payload", [
    None, [], [{}] * 257, [None], [{"incidenceNumber": 32}], [{"incidenceNumber": True}],
    [{"incidenceNumber": 31}, {"incidenceNumber": "031"}],
    [{"incidenceNumber": 31, "incidenceDate": 1780000000}, {"incidenceNumber": 31, "incidenceDate": 1790000000}],
])
def test_detail_denies_wrong_incidents_and_conflicting_or_unconfirmed_receipts(payload):
    with pytest.raises(ManagementError, match=INCIDENT_HISTORY_UNAVAILABLE):
        incident_detail_view(payload, 31)


def test_selections_are_opaque_bounded_to_the_exact_actor_scope_and_latest_roster():
    state = IncidentSelections()
    scope = IncidentHistoryScope("fixture")
    other_scope = IncidentHistoryScope("other")
    observation = incident_history_observation({"incidences": [
        {"incidenceNumber": "100"}, {"incidenceNumber": 2147483648},
        {"incidenceNumber": "other"}, {"incidenceNumber": 2147483647},
    ]})
    assert state.expire(0) is None
    view = state.publish(scope, "A", observation, now=0)
    largest, unsupported, out_of_range, selected = view["incidents"]
    assert unsupported["reference"] is None and out_of_range["reference"] is None
    reference = selected["reference"]
    assert re.fullmatch(r"[a-f0-9]{32}", reference)
    assert state.require(scope, "A", largest["reference"], now=5) == 2147483647
    assert state.require(scope, "A", reference, now=5) == 100
    for candidate, actor, ref in ((other_scope, "A", reference), (scope, "B", reference), (scope, "A", "other")):
        with pytest.raises(ManagementError):
            state.require(candidate, actor, ref, now=5)

    assert state.expire(299.9) == 300
    with pytest.raises(ManagementError):
        state.require(scope, "A", reference, now=300)

    references = [state.publish(scope, str(i), observation, now=301 + i)["incidents"][-1]["reference"] for i in range(9)]
    with pytest.raises(ManagementError):
        state.require(scope, "0", references[0], now=310)
    assert state.require(scope, "1", references[1], now=310) == 100
    updated = state.publish(scope, "8", observation, now=311)["incidents"][-1]["reference"]
    with pytest.raises(ManagementError):
        state.require(scope, "8", references[-1], now=311)
    assert state.require(scope, "8", updated, now=311) == 100

    state.publish(scope, "8", incident_history_observation({"incidences": []}), now=312)
    with pytest.raises(ManagementError):
        state.require(scope, "8", updated, now=312)
    state.synchronize(None)
    state.synchronize(scope)
    assert state.expire(312) is None
