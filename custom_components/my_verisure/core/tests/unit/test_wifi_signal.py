"""Verify that private signal admission uses one current affirmative alarm receipt."""

from dataclasses import replace

import pytest

from custom_components.my_verisure.core.application.coordinator_snapshot import persistable_snapshot
from custom_components.my_verisure.core.application.management import ManagementContext, ManagementError
from custom_components.my_verisure.core.application.wifi_signal import (
    WifiConnectionReceipt, WifiSignalScope, bind_wifi_connection, wifi_connection_sample, wifi_signal, with_panel_wifi,
)

GRANT = {"id_service": "509", "active": True, "visible": True}
CONTEXT = ManagementContext("sample", "SDVFAST", "caps", {"509": GRANT})


def snapshot(sample):
    return {
        "last_updated": 1010,
        "alarm_status": {"data": {"panel_wifi": sample, "external": {"status": False}}},
        "detailed_installation": {"installation": {
            "numinst": "sample", "role": "OWNER", "panel": "SDVFAST", "capabilities": "caps", "services": [GRANT],
        }},
    }


@pytest.mark.parametrize("connected", [True, False, None, "true", 1])
def test_connected_sample_accepts_only_boolean(connected):
    zones = {"external": {"status": False}}
    sample = wifi_connection_sample(connected, 1010)
    if type(connected) is bool:
        assert with_panel_wifi(zones, sample) == {**zones, "panel_wifi": {"connected": connected, "observed_at": 1010}}
        assert "panel_wifi" not in zones
    else:
        assert with_panel_wifi(zones, sample) is zones


def test_binding_and_expiry_are_specific_to_the_installation_and_network_revision():
    payload = snapshot(wifi_connection_sample(True, 1000))
    bind_wifi_connection(payload, "sample", "session", 1)
    receipt = payload["panel_wifi_receipt"]
    assert isinstance(receipt, WifiConnectionReceipt) and "session" not in repr(receipt)
    assert payload["alarm_status"]["data"] == {"external": {"status": False}}
    assert "panel_wifi" not in repr(persistable_snapshot(payload))
    scope = WifiSignalScope.open(CONTEXT, "session", 1)
    scope.require_context(CONTEXT, "session")
    with pytest.raises(ManagementError):
        scope.require_context(CONTEXT, "another")
    assert receipt.admits(scope, 1010, 660)
    assert not receipt.admits(scope, 1660, 660)
    assert not receipt.admits(scope, 999, 660)
    assert not receipt.admits(WifiSignalScope.open(CONTEXT, "session", 2), 1010, 660)
    bind_wifi_connection(payload, "sample", "session", 1)
    assert "panel_wifi_receipt" not in payload


@pytest.mark.parametrize("changes, session", [
    ({"services": {}}, "same"), ({"panel": "unknown"}, "same"), ({"capabilities": ""}, "same"),
    ({}, ""), ({}, None), ({}, 12),
])
def test_scope_requires_positive_eligibility(changes, session):
    with pytest.raises(ManagementError):
        WifiSignalScope.open(replace(CONTEXT, **changes), session, 1)


@pytest.mark.parametrize("sample", [
    None, {}, {"connected": False, "observed_at": 1000}, {"connected": True, "observed_at": True},
    {"connected": True, "observed_at": float("nan")}, {"connected": True, "observed_at": 2**53},
])
def test_bad_sample_leaves_the_alarm_intact_and_releases_old_receipt(sample):
    payload = snapshot(sample)
    payload["panel_wifi_receipt"] = "previous"
    bind_wifi_connection(payload, "sample", "session", 1)
    assert "panel_wifi_receipt" not in payload
    assert payload["alarm_status"]["data"] == {"external": {"status": False}}


@pytest.mark.parametrize("installation, session", [("other", "session"), ("sample", None)])
def test_mismatched_owner_or_session_cannot_keep_wifi_connection(installation, session):
    payload = snapshot(wifi_connection_sample(True, 1000))
    bind_wifi_connection(payload, installation, session, 1)
    assert "panel_wifi_receipt" not in payload


@pytest.mark.parametrize("panel, status, router, expected", [
    ("SDVFAST", "1", True, ("measured", 1)), ("SDVFSW", "2", True, ("measured", 2)),
    ("SDVECUD", "3", None, ("measured", 3)), ("MODPRO", "4", False, ("measured", 4)),
    ("SDVFAST", "4", False, ("disconnected", None)), ("SDVECU", "0", None, ("disconnected", None)),
    ("SDVFAST", "1", None, ("unknown", None)), ("SDVFAST", "1", "true", ("unknown", None)),
    ("SDVFAST", "5", True, ("unknown", None)), ("SDVECUD", 2, None, ("unknown", None)),
])
def test_signal_scale_is_distinct_from_router_presence(panel, status, router, expected):
    scope = WifiSignalScope.open(replace(CONTEXT, panel=panel), "session", 0)
    result = wifi_signal({"status": status, "connectedToRouter": router}, scope)
    assert result == {"state": expected[0], "level": expected[1]}
