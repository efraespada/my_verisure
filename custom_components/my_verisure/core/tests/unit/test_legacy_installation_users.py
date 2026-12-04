"""Validate the scope and the minimal secondary-account projection."""

from dataclasses import replace

import pytest

from custom_components.my_verisure.core.application.legacy_installation_users import LegacyUsersScope, legacy_users_view
from custom_components.my_verisure.core.application.management import ManagementContext, ManagementError


def test_scope_is_bound_to_legacy_installation_panel_permissions_and_session():
    context = ManagementContext("selected", "SDVFAST", "caps", {})
    scope = LegacyUsersScope.open(context, "session")
    assert LegacyUsersScope.open(context, "session") == scope
    scope.require(context, "session")
    for changed, token in ((replace(context, panel="SDVECU"), "session"), (replace(context, capabilities=""), "session"),
                           (context, None), (context, ""), (context, "new-session"),
                           (replace(context, panel="SDVFSW"), "session"), (replace(context, installation_id="foreign"), "session")):
        with pytest.raises(ManagementError):
            scope.require(changed, token)


def account(login, memberships):
    return {"login": login, "installations": memberships, "mail": "unrequested-contact", "phone": "unrequested-phone"}


def test_selected_accounts_are_literal_and_foreign_accounts_are_withheld():
    here = [{"numinst": "selected"}]
    payload = {"res": "OK", "users": [
        account("owner", here), account("member <literal>", here + [{"numinst": "foreign"}]), account("member <literal>", here),
        account("foreign private", [{"numinst": "foreign"}]), account("no installations", []),
        account("unknown membership", None), account("bad membership", [{}]), account("extra memberships", here * 257),
        account("invalid membership row", ["selected"]), account("empty installation", [{"numinst": ""}]),
        account("large installation", [{"numinst": "x" * 129}]), account("", here), account("x" * 255, here),
        account(" leading", here), account("control\x07character", here), account(18, here), None,
    ]}
    assert legacy_users_view(payload, "selected", "owner") == {"users": ["member <literal>"], "omitted": 12}
    assert legacy_users_view({"res": "OK", "users": []}, "selected", "owner") == {"users": [], "omitted": 0}


@pytest.mark.parametrize("payload, login", [(None, "owner"), ({"res": "KO"}, "owner"), ({"res": "OK", "users": []}, None),
                                            ({"res": "OK"}, "owner"), ({"res": "OK", "users": [[]] * 257}, "owner")])
def test_malformed_or_denied_rosters_fail_without_leaking_the_payload(payload, login):
    with pytest.raises(ManagementError, match="^The secondary accounts for this installation are unavailable$"):
        legacy_users_view(payload, "selected", login)
