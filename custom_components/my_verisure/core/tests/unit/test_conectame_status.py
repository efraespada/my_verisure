"""Verify provider status projection and installation access for Conéctame."""

from dataclasses import replace

import pytest

from custom_components.my_verisure.core.application.conectame_status import ConectameStatusScope, conectame_status
from custom_components.my_verisure.core.application.management import ManagementContext, ManagementError


def test_scope_changes_with_installation_or_session():
    context = ManagementContext("synthetic", "SDVFAST", "caps", {"82": {}})
    scope = ConectameStatusScope.open(context, "session")
    scope.require_context(context, "session")
    for changed, token in [
        (replace(context, installation_id="different"), "session"),
        (replace(context, panel="SDVECUD"), "session"),
        (replace(context, capabilities="different"), "session"),
        (context, "new-session"),
    ]:
        assert ConectameStatusScope.open(changed, token) != scope
        with pytest.raises(ManagementError):
            scope.require_context(changed, token)


def test_scope_requires_supported_panel_capabilities_service_and_authenticated_session():
    context = ManagementContext("synthetic", "SDVECUD", "caps", {"82": {}})
    for changed, token in [
        (replace(context, panel="UNVERIFIED"), "session"),
        (replace(context, services={"PROTECT_ME": {}}), "session"),
        (replace(context, capabilities=""), "session"),
        (context, None), (context, ""),
    ]:
        with pytest.raises(ManagementError):
            ConectameStatusScope.open(changed, token)


@pytest.mark.parametrize(("value", "expected"), [
    ("ENABLED", "enabled"), ("PENDING", "pending"), ("DISABLED", "disabled"),
    (None, "unknown"), ("future", "unknown"), (True, "unknown"), ([], "unknown"),
])
def test_projection_reports_installation_status_only(value, expected):
    assert conectame_status({"status": value, "deviceStatus": "ENABLED", "legalAccepted": True,
                            "geofencing": {"address": "synthetic"}}) == expected


def test_unreported_installation_status_is_unknown_even_with_an_enabled_phone():
    assert conectame_status({"deviceStatus": "ENABLED"}) == "unknown"
