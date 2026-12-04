"""Verify service admission and the minimal private visit projection."""

from dataclasses import replace

import pytest

from custom_components.my_verisure.core.application.maintenance_history import MaintenanceHistoryScope, maintenance_history
from custom_components.my_verisure.core.application.management import ManagementContext, ManagementError


def test_scope_requires_service_95_and_binds_provider_context():
    context = ManagementContext("fixture", "SDVFAST", "caps", {"95": {}})
    scope = MaintenanceHistoryScope.open(context, "session")
    scope.require_context(context, "session")
    for changed, session in (
        (replace(context, services={"67": {}}), "session"),
        (replace(context, panel=""), "session"),
        (replace(context, capabilities=""), "session"),
        (replace(context, installation_id="other"), "session"),
        (context, False), (context, ""), (context, "other"),
    ):
        with pytest.raises(ManagementError):
            scope.require_context(changed, session)


@pytest.mark.parametrize("records", [None, {}, [None] * 257])
def test_missing_invalid_or_excessive_history_cannot_be_reported_as_empty(records):
    with pytest.raises(ManagementError):
        maintenance_history({"maintenances": records})


def test_projection_preserves_reported_order_and_omits_unsolicited_fields():
    assert maintenance_history({"maintenances": []}) == {"visits": [], "omitted": 0}
    assert maintenance_history({"maintenances": [
        {"maintenanceIndex": 0, "date": "2/12/2026", "description": "Check\n<b>fixture</b>",
         "technician": "  A.   Example  ", "address": "private", "callType": 1},
        {"maintenanceIndex": 2, "date": " ", "description": "unprintable\x00", "technician": "x" * 129},
        {"maintenanceIndex": False, "date": "01/12/2026"},
        {"maintenanceIndex": -1}, {"maintenanceIndex": 2**31}, None,
    ]}) == {
        "visits": [
            {"number": 0, "date": "2/12/2026", "description": "Check <b>fixture</b>", "technician": "A. Example"},
            {"number": 2, "date": None, "description": None, "technician": None},
            {"number": None, "date": "01/12/2026", "description": None, "technician": None},
        ],
        "omitted": 3,
    }
