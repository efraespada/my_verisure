"""Check the private system-information grant and bounded projection."""

from dataclasses import replace

import pytest

from custom_components.my_verisure.core.application.management import ManagementContext, ManagementError
from custom_components.my_verisure.core.application.system_information import SystemInformationScope, system_information


@pytest.mark.parametrize("panel", ["SDVFAST", "SDVECUD"])
def test_scope_binds_service_94_to_the_active_installation_and_session(panel):
    context = ManagementContext("synthetic", panel, "caps", {"94": {}})
    scope = SystemInformationScope.open(context, "session")
    scope.require_context(context, "session")
    assert scope.binding != SystemInformationScope.open(replace(context, installation_id="different"), "session").binding
    for changed, session in [
        (replace(context, panel="unfamiliar"), "session"), (replace(context, services={"97": {}}), "session"),
        (replace(context, capabilities=""), "session"), (context, None), (context, ""),
        (context, "new-session"),
    ]:
        with pytest.raises(ManagementError):
            scope.require_context(changed, session)


def test_projection_selects_technical_fields_and_preserves_civil_date():
    assert system_information({"systemInfo": {"panelType": "<b>FAST</b>", "panelVersion": "1.02-β",
        "installationDate": "13/02/2025", "name": "invented", "surname": "private", "address": "ignored"}}) == {
        "panel_type": "<b>FAST</b>", "panel_version": "1.02-β", "installation_date": "13/02/2025",
    }
    assert system_information({"systemInfo": {"panelVersion": "v1"}}) == {
        "panel_type": None, "panel_version": "v1", "installation_date": None,
    }


@pytest.mark.parametrize("values", [None, {}, {"panelType": 3, "panelVersion": " ", "installationDate": False},
    {"panelType": "x" * 65, "panelVersion": "1.0\n", "installationDate": "x" * 33}])
def test_unreported_or_unusable_fields_remain_unknown(values):
    expected = {"panel_type": None, "panel_version": None, "installation_date": None}
    assert system_information({"systemInfo": values}) == expected
    assert system_information({}) == expected


def test_response_rejects_malformed_container():
    with pytest.raises(ManagementError):
        system_information({"systemInfo": []})
