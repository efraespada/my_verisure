"""Verify provider field admission and privacy in the action plan projection."""

from dataclasses import replace

import pytest

from custom_components.my_verisure.core.application.action_plan_overview import ActionPlanScope, action_plan_overview
from custom_components.my_verisure.core.application.management import ManagementContext, ManagementError


def vacation_fields(**changes):
    return {"activated": False, "startDate": "2027-03-27", "endDate": "2027-03-31T00:00:00Z",
            "startTime": "03:00:10", "endTime": None, **changes}


@pytest.mark.parametrize("panel", ["SDVFAST", "SDVECUD"])
def test_scope_is_bound_to_the_exact_installation_and_session(panel):
    context = ManagementContext("synthetic", panel, "synthetic-capabilities", {"45": {}})
    scope = ActionPlanScope.open(context, "session")
    scope.require_context(context, "session")
    assert len(scope.binding) == 64
    with pytest.raises(ManagementError):
        scope.require_context(replace(context, installation_id="different"), "session")
    with pytest.raises(ManagementError):
        scope.require_context(context, "new-session")
    for bad, session in [(replace(context, panel="unknown"), "session"), (replace(context, services={}), "session"),
                         (replace(context, capabilities=""), "session"), (context, None), (context, "")]:
        with pytest.raises(ManagementError):
            ActionPlanScope.open(bad, session)


def test_projection_drops_names_ids_contacts_and_unknown_plan_types():
    value = action_plan_overview({"plans": [
        {"id": 80, "name": "invented emergency plan", "contacts": ["invented contact"]},
        {"id": 15, "vacationPlan": vacation_fields(private="excluded")}, {"id": 0},
    ]})
    assert value == {"general_present": True, "vacation_present": True, "vacation": {
        "enabled": False, "start_date": "2027-03-27", "end_date": "2027-03-31",
        "start_time": "03:00:10", "end_time": None,
    }}


@pytest.mark.parametrize(("rows", "general", "vacation"), [
    ([], False, False), ([{"id": 0}], True, False), ([{"id": 15, "vacationPlan": None}], False, True),
])
def test_absent_plans_remain_distinct_from_an_undated_vacation_plan(rows, general, vacation):
    assert action_plan_overview({"plans": rows}) == {"general_present": general, "vacation_present": vacation, "vacation": None}
    plan = action_plan_overview({"plans": [{"id": 15, "vacationPlan": vacation_fields(activated=None, startDate=None)}]})
    assert plan["vacation"] is not None and plan["vacation"]["enabled"] is None and plan["vacation"]["start_date"] is None


MALFORMED_VACATION: tuple[dict[str, object], ...] = (
    {"activated": 1}, {"startDate": "2027-02-29"}, {"endDate": True}, {"startTime": False}, {"endTime": "25:00"},
)


@pytest.mark.parametrize("payload", [
    None, {"plans": None}, {"plans": [{}] * 257}, {"plans": [None]}, {"plans": [{"id": False}]},
    {"plans": [{"id": 0}, {"id": 0}]}, {"plans": [{"id": 15}]}, {"plans": [{"id": 15, "vacationPlan": 0}]},
    {"plans": [{"id": 15, "vacationPlan": {"activated": False}}]},
    *({"plans": [{"id": 15, "vacationPlan": vacation_fields(**field)}]} for field in MALFORMED_VACATION),
])
def test_invalid_or_partial_provider_results_are_unavailable(payload):
    with pytest.raises(ManagementError):
        action_plan_overview(payload)
