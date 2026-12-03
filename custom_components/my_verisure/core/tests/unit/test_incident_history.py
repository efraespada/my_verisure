"""Verify the bounded private incident-history policy."""

from dataclasses import replace

import pytest

from custom_components.my_verisure.core.application.incident_history import (
    INCIDENT_HISTORY_UNAVAILABLE, IncidentHistoryScope, incident_history_view,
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
    assert incident_history_view(payload) == {
        "incidents": [{"date": None, "open": None}] * 4 + [
            {"date": 1790000000, "open": False}, {"date": 1790000060, "open": True},
        ],
        "omitted": 5,
    }


@pytest.mark.parametrize("payload", [
    None, {}, {"incidences": {}}, {"incidences": [{}] * 257},
    {"incidences": [{"incidenceNumber": 1, "open": False}, {"incidenceNumber": "1", "open": True}]},
])
def test_denies_malformed_oversized_or_contradictory_collection(payload):
    with pytest.raises(ManagementError, match=INCIDENT_HISTORY_UNAVAILABLE):
        incident_history_view(payload)


def test_empty_collection_and_exact_row_limit():
    assert incident_history_view({"incidences": []}) == {"incidents": [], "omitted": 0}
    payload = {"incidences": [{"incidenceNumber": i + 1, "date": 253402300799, "open": False} for i in range(256)]}
    assert len(incident_history_view(payload)["incidents"]) == 256
