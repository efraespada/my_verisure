"""Synthetic panel catalog policy and privacy contracts.

Generated with ha-integration@aurora-smart-home v1.1.0
https://github.com/tonylofgren/aurora-smart-home
"""

from copy import deepcopy

import pytest

from ...application.device_inventory import InventoryDevice, physical_reference
from ...application.management import DEVICE_ACTIONS, PRIVATE_ACTIONS
from ...application.management_view import management_view


@pytest.fixture
def snapshot():
    return {"detailed_installation": {"installation": {
        "numinst": "test", "role": "OWNER", "password": "PRIVATE_PASSWORD",
        "services": [{"id_service": code, "active": True, "visible": True,
                      "generic_config": {"attributes": [{"key": "DevicesPanelConfg", "value": "1"}]}}
                     for code in ("508", "511", "40", "68", "60", "67", "95", "66")],
        "devices": [{"id_service": "1", "type": "MG", "id": "provider-id", "code": "06",
                     "name": "Example", "is_active": True, "secret": "PRIVATE_DEVICE"}],
    }}}


def project(snapshot, **changes):
    options = dict(entry_id="entry", installation_id="test", panel="SDVFAST",
                   capabilities="PRIVATE_CAPABILITIES", enabled=True, fresh=True)
    options.update(changes)
    return management_view(snapshot, **options)


def test_stable_reference_preserves_the_deployed_registry_algorithm():
    device = InventoryDevice(("1", "MG", "provider-id"), "MG", "Example", "06", True)
    expected = "physical_6eb2d437b29d986208085935ca11f2f415ef3044a0a8c28ef6d5dd17d9cf710b"
    assert physical_reference("entry", "test", device) == expected
    assert physical_reference("other", "test", device) != expected
    assert physical_reference("entry", "other", device) != expected


def test_owned_catalog_projects_only_public_capabilities(snapshot):
    view = project(snapshot)
    assert view["reason"] is None
    assert view["management_enabled"] is True
    assert view["panel"] == "SDVFAST"
    assert view["devices"][0] == {
        "reference": "physical_6eb2d437b29d986208085935ca11f2f415ef3044a0a8c28ef6d5dd17d9cf710b",
        "alias": "Example", "family": "MG", "active": True,
        "actions": sorted(action.value for action in DEVICE_ACTIONS),
    }
    assert "get_comfort" in view["actions"]
    assert "set_entry_exit_delays" in view["actions"]
    for action in PRIVATE_ACTIONS | DEVICE_ACTIONS:
        assert action.value not in view["actions"]
    for private in ("provider-id", "PRIVATE_PASSWORD", "PRIVATE_DEVICE", "PRIVATE_CAPABILITIES", "generic_config"):
        assert private not in repr(view)
    assert snapshot["detailed_installation"]["installation"]["devices"][0]["secret"] == "PRIVATE_DEVICE"


def test_catalog_offers_only_positively_entitled_routine_sources(snapshot):
    assert project(snapshot)["routine_sources"] == ["smart", "legacy"]
    snapshot["detailed_installation"]["installation"]["services"] = [
        {"id_service": code, "active": True, "visible": True} for code in ("62", "519", "524")
    ]
    assert project(snapshot)["routine_sources"] == ["smart", "protect_me", "door_lock"]
    assert project(snapshot, enabled=False)["routine_sources"] == []
    assert project(snapshot, fresh=False)["routine_sources"] == []


@pytest.mark.parametrize("enabled", [False, None, 1, "true"])
def test_disabled_management_keeps_inventory_without_actions(snapshot, enabled):
    view = project(snapshot, enabled=enabled)
    assert view["reason"] == "management_disabled"
    assert view["management_enabled"] is False
    assert view["devices"][0]["actions"] == view["actions"] == []


@pytest.mark.parametrize("fresh", [False, None, 1])
def test_stale_data_keeps_inventory_without_actions(snapshot, fresh):
    view = project(snapshot, fresh=fresh)
    assert view["reason"] == "stale"
    assert view["devices"][0]["actions"] == view["actions"] == []


@pytest.mark.parametrize("options", [
    {"panel": None}, {"panel": []}, {"panel": "FUTURE_PANEL"},
    {"capabilities": None}, {"capabilities": 1}, {"capabilities": " "},
])
def test_unrecognized_context_is_not_executable(snapshot, options):
    view = project(snapshot, **options)
    assert view["reason"] == "capabilities_unavailable"
    assert view["devices"][0]["actions"] == view["actions"] == []


@pytest.mark.parametrize("change", ["guest", "foreign", "missing", "empty"])
def test_unknown_or_foreign_permission_context_is_denied(snapshot, change):
    installation = snapshot["detailed_installation"]["installation"]
    if change == "guest":
        installation["role"] = "GUEST"
    elif change == "foreign":
        installation["numinst"] = "other"
    elif change == "missing":
        snapshot.clear()
    else:
        snapshot = None
    view = project(snapshot)
    assert view["reason"] == "capabilities_unavailable"
    assert view["actions"] == []
    assert all(not row["actions"] for row in view["devices"])


@pytest.mark.parametrize("change", ["absent", "inactive", "hidden"])
def test_device_actions_require_positive_service_permission(snapshot, change):
    service = snapshot["detailed_installation"]["installation"]["services"][0]
    if change == "absent":
        service["id_service"] = "unknown"
    else:
        service["active" if change == "inactive" else "visible"] = False
    assert project(snapshot)["devices"][0]["actions"] == []


@pytest.mark.parametrize("change", ["duplicate", "missing_code", "inactive", "perimeter", "photo"])
def test_device_catalog_matches_target_and_family_eligibility(snapshot, change):
    rows = snapshot["detailed_installation"]["installation"]["devices"]
    if change == "duplicate":
        rows.append({**rows[0], "id": "second-provider-id"})
    elif change == "missing_code":
        rows[0].pop("code")
    elif change == "inactive":
        rows[0]["is_active"] = False
    else:
        rows[0]["type"] = "YR" if change == "perimeter" else "YP"
    view = project(snapshot)
    expected = [] if change in {"duplicate", "missing_code"} else (
        ["get_sensor_modes"] if change == "inactive" else (
            ["rename_device"] if change == "perimeter" else ["get_sensor_modes", "rename_device", "set_sensor_modes"]
        )
    )
    assert view["devices"][0]["actions"] == expected


@pytest.mark.parametrize("alias,expected", [(None, None), (" ", None), ("A" * 129, None), ("A\nB", None), ("Example", "Example")])
def test_alias_projection_is_bounded_and_printable(snapshot, alias, expected):
    snapshot["detailed_installation"]["installation"]["devices"][0]["name"] = alias
    assert project(snapshot)["devices"][0]["alias"] == expected


@pytest.mark.parametrize("family,expected", [("MG", "MG"), ("FUTURE_2", "FUTURE_2"), ("type secret", "Unknown"), ("X" * 17, "Unknown")])
def test_family_projection_uses_a_bounded_code(snapshot, family, expected):
    snapshot["detailed_installation"]["installation"]["devices"][0]["type"] = family
    assert project(snapshot)["devices"][0]["family"] == expected


def test_oversized_inventory_is_not_presented_as_complete(snapshot):
    rows = snapshot["detailed_installation"]["installation"]["devices"]
    original = deepcopy(rows[0])
    rows[:] = [{**original, "id": str(index), "code": str(index)} for index in range(513)]
    view = project(snapshot)
    assert view["reason"] == "inventory_unavailable"
    assert view["devices"] == []
    assert view["actions"] == []


def test_inventory_at_the_bound_is_complete(snapshot):
    rows = snapshot["detailed_installation"]["installation"]["devices"]
    original = deepcopy(rows[0])
    rows[:] = [{**original, "id": str(index), "code": str(index)} for index in range(512)]
    view = project(snapshot)
    assert view["reason"] is None
    assert len(view["devices"]) == 512
    assert all("rename_device" in row["actions"] for row in view["devices"])


def test_partition_catalog_uses_the_same_eligibility(snapshot):
    view = project(snapshot, panel="MODPRO")
    assert "set_partition_delays" in view["actions"]
    assert "set_entry_exit_delays" not in view["actions"]
    assert "list_installation_users" in view["actions"]
    assert view["devices"][0]["actions"] == []


def test_wifi_private_actions_require_current_positive_permissions(snapshot):
    assert project(snapshot)["private_actions"] == ["visits", "batteries", "visits_manage"]
    snapshot["detailed_installation"]["installation"]["services"].append({"id_service": "509", "active": True, "visible": True})
    assert project(snapshot)["private_actions"] == ["set_wifi_configuration", "visits", "batteries", "visits_manage"]
    assert "set_wifi_configuration" not in project(snapshot)["actions"]
    assert project(snapshot, fresh=False)["private_actions"] == []
    assert project(snapshot, enabled=False)["private_actions"] == []
