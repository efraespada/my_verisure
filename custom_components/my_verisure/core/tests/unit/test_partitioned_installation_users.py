"""Verify private scope, opaque binding and partition permission projection."""

from dataclasses import replace

import pytest

from custom_components.my_verisure.core.application.management import ManagementContext, ManagementError
from custom_components.my_verisure.core.application.partitioned_installation_users import PartitionedUsersScope, partitioned_users


def test_scope_accepts_a_supported_panel_and_rejects_another_session_or_installation():
    context = ManagementContext("fixture", "SDVECU", "permissions", {})
    scope = PartitionedUsersScope.open(context, "synthetic-session")
    assert len(scope.binding) == 64 and "synthetic-session" not in repr(scope)
    scope.require_context(context, "synthetic-session")
    for changed, token in (
        (replace(context, installation_id="other"), "synthetic-session"),
        (replace(context, panel="SDVFAST"), "synthetic-session"),
        (replace(context, capabilities="changed"), "synthetic-session"),
        (replace(context, capabilities=""), "synthetic-session"),
        (context, "other"),
        (context, None),
        (context, ""),
    ):
        with pytest.raises(ManagementError, match="user list"):
            scope.require_context(changed, token)


def test_projection_keeps_false_flags_provider_order_and_known_empty_permissions():
    roster = [{
        "alias": "  Fixture <literal>  ", "role": "OWNER", "hasPin": False, "appAccess": True,
        "idUser": "synthetic-private-id", "phone": "synthetic-private-phone", "email": "synthetic-private-email",
        "login": "synthetic-private-login", "pin": "synthetic-private-pin",
        "armModesPermissions": [
            {"id": "P1", "armModes": [
                {"id": "M2", "userPermissions": {"enterState": True, "leaveState": False}},
                {"id": "M1", "userPermissions": {"enterState": 0, "leaveState": True}},
                {"id": "M0", "userPermissions": None},
            ]},
            {"id": "P2", "armModes": []},
            {"id": "P0"},
        ],
    }, {"alias": "Unknown\nrole", "role": "unknown role", "appAccess": False, "armModesPermissions": []}]
    assert partitioned_users(roster) == [{
        "alias": "Fixture <literal>", "role": "OWNER", "app_access": True, "has_pin": False,
        "partitions": [
            {"id": "P1", "modes": [{"id": "M2", "enter": True, "leave": False}, {"id": "M1", "enter": None, "leave": True},
                                   {"id": "M0", "enter": None, "leave": None}]},
            {"id": "P2", "modes": []}, {"id": "P0", "modes": None},
        ],
    }, {"alias": None, "role": None, "app_access": False, "has_pin": None, "partitions": []}]


@pytest.mark.parametrize("roster", [None, {}, [False], [{}] * 257])
def test_unknown_or_oversized_roster_does_not_mean_no_users(roster):
    with pytest.raises(ManagementError, match="user list"):
        partitioned_users(roster)


@pytest.mark.parametrize("partitions", [
    None, [{"id": "dup"}, {"id": "dup"}], [{"id": None}],
    [{"id": "P", "armModes": []}] * 65,
])
def test_unidentified_partitions_leave_only_their_permission_view_unknown(partitions):
    user, = partitioned_users([{"alias": " ", "role": "RESTRICTED", "hasPin": True, "armModesPermissions": partitions}])
    assert user == {"alias": None, "role": "RESTRICTED", "app_access": None, "has_pin": True, "partitions": None}


@pytest.mark.parametrize("modes", [[{"id": "dup"}, {"id": "dup"}], [{"id": "invalid mode"}], [{"id": "M"}] * 65])
def test_unidentified_modes_leave_the_affected_partition_unknown(modes):
    user, = partitioned_users([{"armModesPermissions": [{"id": "P1", "armModes": modes}, {"id": "P2", "armModes": []}]}])
    assert user["partitions"] == [{"id": "P1", "modes": None}, {"id": "P2", "modes": []}]
    assert partitioned_users([]) == []
