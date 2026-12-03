"""Verify the vacation period projection and installation-specific scope."""

import pytest

from custom_components.my_verisure.core.application.long_term_schedule import LongTermScheduleScope, long_term_period
from custom_components.my_verisure.core.application.management import ManagementContext, ManagementError


def schedule_row(**updates):
    return {
        "id": "synthetic-private-period", "startDate": "27-03-2027", "endDate": "2027-03-31",
        "startHour": "01:40", "endHour": "22:15", "interior": "ARM_NIGHT", "exterior": "ARM_PERIMETER",
        **updates,
    }


@pytest.mark.parametrize("panel", ["SDVFAST", "SDVFSW", "SDVECU"])
def test_scope_is_derived_from_current_service_505_and_real_session(panel):
    ctx = ManagementContext("installation", panel, "permissions", {"505": {}})
    scope = LongTermScheduleScope.open(ctx, "synthetic-session")
    assert len(scope.binding) == 64 and "synthetic" not in repr(scope)
    scope.require_context(ctx, "synthetic-session")
    with pytest.raises(ManagementError):
        scope.require_context(ctx, "changed-session")
    with pytest.raises(ManagementError):
        scope.require_context(ManagementContext("other-installation", panel, "permissions", {"505": {}}), "synthetic-session")


@pytest.mark.parametrize("panel,caps,services,session", [
    ("unsupported", "permissions", {"505": {}}, "session"),
    ("SDVFAST", "permissions", {"60": {}}, "session"),
    ("SDVFAST", "", {"505": {}}, "session"),
    ("SDVFAST", "permissions", {"505": {}}, None),
    ("SDVFAST", "permissions", {"505": {}}, ""),
])
def test_scope_fails_closed_without_a_supported_panel_service_or_session(panel, caps, services, session):
    with pytest.raises(ManagementError):
        LongTermScheduleScope.open(ManagementContext("installation", panel, caps, services), session)


def test_period_uses_verisure_wall_clock_and_omits_all_unselected_information():
    projected = long_term_period({
        "res": "OK",
        "schedule": schedule_row(phones=["synthetic-phone"], name="synthetic-name", comment="unselected"),
        "configUrls": {"legalConditionsPdf": "unselected"},
        "plan": {"contacts": ["synthetic-contact"]},
    })
    assert projected == {
        "start_date": "2027-03-27", "end_date": "2027-03-31", "start_time": "01:40", "end_time": "22:15",
        "interior": "ARM_NIGHT", "exterior": "ARM_PERIMETER",
    }
    no_mode = long_term_period({"res": "OK", "schedule": schedule_row(interior="UNKNOWN", exterior={"private": True})})
    assert no_mode["interior"] == "UNKNOWN" and no_mode["exterior"] is None


@pytest.mark.parametrize("row", [None, dict.fromkeys(schedule_row(), ""), dict.fromkeys(schedule_row())])
def test_explicit_empty_is_distinct_from_malformed_and_unavailable(row):
    assert long_term_period({"res": "OK", "schedule": row}) is None


@pytest.mark.parametrize("payload", [
    None, {"res": "ERROR", "schedule": None}, {"res": "OK"}, {"res": "OK", "schedule": []},
    {"res": "OK", "schedule": {"id": ""}},
    *({"res": "OK", "schedule": schedule_row(**update)} for update in (
        {"id": None}, {"id": "  "}, {"id": "x" * 129}, {"id": "line\nbreak"},
        {"startDate": None}, {"startDate": "not a date"}, {"startDate": "31-02-2027"},
        {"startDate": "0000-01-01"}, {"startDate": "2027-03-27T00:00:00Z"},
        {"startHour": None}, {"endHour": "24:00"}, {"endHour": "22:15:00"},
        {"endDate": "2027-03-26"}, {"endDate": "2027-03-27", "endHour": "01:40"},
    )),
])
def test_malformed_period_never_becomes_a_confirmed_empty_or_reversed_schedule(payload):
    with pytest.raises(ManagementError, match="unavailable"):
        long_term_period(payload)
