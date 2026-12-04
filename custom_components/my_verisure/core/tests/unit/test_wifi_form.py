"""Bound private Wi-Fi form authority without retaining session material.

Generated with ha-integration@aurora-smart-home v1.1.0
https://github.com/tonylofgren/aurora-smart-home
"""

from dataclasses import replace

import pytest

from custom_components.my_verisure.core.application.management import ManagementContext, ManagementError
from custom_components.my_verisure.core.application.wifi_form import WifiFormScope


def context(panel="SDVFAST", installation="synthetic", services=None):
    return ManagementContext(installation, panel, "permissions", {"509": {}} if services is None else services)


def test_lease_is_bound_without_retaining_private_session_or_installation_values():
    ctx = context()
    lease = WifiFormScope.open(ctx, "PRIVATE_SESSION", now=10)
    assert lease.deadline == 310
    lease.require(ctx, "PRIVATE_SESSION", now=10)
    lease.require(ctx, "PRIVATE_SESSION", now=309.999)
    with pytest.raises(ManagementError):
        lease.require(ctx, "PRIVATE_SESSION", now=9)
    assert all(value not in repr(lease) + repr(vars(lease)) for value in ("PRIVATE_SESSION", "synthetic", "SDVFAST"))
    with pytest.raises(ManagementError):
        lease.require(ctx, "PRIVATE_SESSION", now=310)


@pytest.mark.parametrize("change", ["session", "panel", "installation", "permission"])
def test_scope_and_permission_changes_require_a_new_explicit_form(change):
    ctx = context()
    lease = WifiFormScope.open(ctx, "session", now=0)
    session = "other" if change == "session" else "session"
    if change == "panel": ctx = replace(ctx, panel="SDVECU")
    if change == "installation": ctx = replace(ctx, installation_id="other")
    if change == "permission": ctx = replace(ctx, services={})
    with pytest.raises(ManagementError):
        lease.require(ctx, session, now=1)


@pytest.mark.parametrize("session", [None, False, "", "  ", "x" * 16385], ids=["none", "boolean", "empty", "blank", "oversized"])
def test_missing_or_unbounded_sessions_cannot_open_forms(session):
    with pytest.raises(ManagementError):
        WifiFormScope.open(context(), session, now=0)


@pytest.mark.parametrize("now", [None, False, -1, float("nan"), float("inf")])
def test_bad_clocks_cannot_create_or_extend_authority(now):
    with pytest.raises(ManagementError):
        WifiFormScope.open(context(), "session", now=now)
    scope = WifiFormScope.open(context(), "session", now=0)
    with pytest.raises(ManagementError):
        scope.require(context(), "session", now=now)


@pytest.mark.parametrize("ctx", [None, context(panel=None), context(panel="OTHER"), context(services={}), context(installation=True), context(installation=""), context(installation="x" * 129)])
def test_unknown_panel_or_installation_does_not_open_a_wifi_form(ctx):
    with pytest.raises(ManagementError):
        WifiFormScope.open(ctx, "session", now=0)


def test_network_revision_binds_open_forms_and_only_their_own_confirmation():
    ctx = context()
    scope = WifiFormScope.open(ctx, "session", now=0, generation=4)
    scope.require(ctx, "session", now=1, generation=4)
    scope.require_result(ctx, "session", now=2, generation=5)
    with pytest.raises(ManagementError): scope.require(ctx, "session", now=2, generation=5)
    with pytest.raises(ManagementError): scope.require_result(ctx, "session", now=2, generation=4)


@pytest.mark.parametrize("generation", [None, False, -1, 2**63, 1.0])
def test_bad_revisions_never_grant_form_or_result_authority(generation):
    ctx = context()
    with pytest.raises(ManagementError): WifiFormScope.open(ctx, "session", now=0, generation=generation)
    scope = WifiFormScope.open(ctx, "session", now=0)
    with pytest.raises(ManagementError): scope.require(ctx, "session", now=0, generation=generation)
    with pytest.raises(ManagementError): scope.require_result(ctx, "session", now=0, generation=generation)
