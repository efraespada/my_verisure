"""Check the official power mapping and the volatile publication policy."""

from copy import deepcopy
from dataclasses import replace

import pytest

from custom_components.my_verisure.core.application.coordinator_snapshot import persistable_snapshot
from custom_components.my_verisure.core.application.management import ManagementContext
from custom_components.my_verisure.core.application.panel_power import (
    PanelPowerReceipt, bind_panel_power, panel_power_sample, panel_power_scope, panel_power_view, with_panel_power,
)


@pytest.mark.parametrize(("code", "state"), [("P", "mains"), ("R", "restored"), ("W", "battery"), ("N", "no_mains")])
def test_official_codes_preserve_only_observed_power_and_receipt_time(code, state):
    sample = panel_power_sample(code, 1000.25)
    zones = {"external": {"status": False}}
    assert with_panel_power(zones, sample) == {**zones, "panel_power": {"power": state, "observed_at": 1000.25}}
    assert "panel_power" not in zones


@pytest.mark.parametrize("code", [None, "unfamiliar", "W ", "w", False, 2, {}])
def test_unrecognized_codes_leave_existing_zone_result_untouched(code):
    zones = {"internal": {}}
    assert with_panel_power(zones, panel_power_sample(code, 1000)) is zones


def snapshot(sample):
    return {"last_updated": 1010, "alarm_status": {"data": {"panel_power": sample, "external": {"status": False}}},
            "detailed_installation": {"installation": {"numinst": "synth", "role": "OWNER", "panel": "SDVFAST",
                "capabilities": "caps", "services": [{"id_service": "97", "active": True, "visible": True}]}},
    }


def test_published_sample_moves_out_of_the_alarm_zones_and_is_not_persisted():
    read = snapshot(panel_power_sample("R", 1000.25))
    bind_panel_power(read, "synth", "private-session")
    receipt = read["panel_power_receipt"]
    assert isinstance(receipt, PanelPowerReceipt) and "private-session" not in repr(receipt)
    assert read["alarm_status"]["data"] == {"external": {"status": False}}
    assert "panel_power" not in repr(persistable_snapshot(read))
    assert panel_power_view(receipt, receipt.scope, 1010, 660) == {
        "state": "reported", "power": "restored", "observed_at": 1000.25, "expires_at": 1660.25,
    }
    assert panel_power_view(receipt, receipt.scope, 1660.25, 660) == {"state": "stale"}
    assert panel_power_view(receipt, receipt.scope, 900, 660) == {"state": "stale"}
    assert panel_power_view(receipt, "new-scope", 1010, 660) == {"state": "unknown"}
    assert panel_power_view(None, receipt.scope, 1010, 660) == {"state": "unknown"}
    assert panel_power_view(receipt, None, 1010, 660) == {}
    bind_panel_power(read, "synth", "private-session")
    assert "panel_power_receipt" not in read


@pytest.mark.parametrize("sample", [None, {}, {"power": 1, "observed_at": 10}, {"power": "bad", "observed_at": 10},
    {"power": "battery", "observed_at": True}, {"power": "battery", "observed_at": float("nan")},
    {"power": "battery", "observed_at": 2**53}])
def test_malformed_sample_is_removed_without_changing_the_alarm(sample):
    payload = snapshot(sample)
    bind_panel_power(payload, "synth", "private-session")
    assert "panel_power_receipt" not in payload
    assert payload["alarm_status"] == {"data": {"external": {"status": False}}}


@pytest.mark.parametrize("details", [None, {}, {"installation": {"capabilities": "caps"}},
    {"installation": {"panel": "SDVFAST"}},
    {"installation": {"panel": "SDVFAST", "capabilities": "caps", "numinst": "other", "role": "OWNER"}}])
def test_missing_or_unrelated_installation_cannot_publish(details):
    payload = snapshot(panel_power_sample("P", 10))
    payload["detailed_installation"] = details
    bind_panel_power(payload, "synth", "private-session")
    assert "panel_power_receipt" not in payload
    assert "panel_power" not in repr(payload)


@pytest.mark.parametrize("alarm", [None, {}, {"data": None}, {"data": {"external": {"status": True}}}])
def test_missing_alarm_data_stays_untouched(alarm):
    payload = {"alarm_status": alarm}
    previous = deepcopy(payload)
    bind_panel_power(payload, "synth", "private-session")
    assert payload == previous


def test_current_scope_binds_panel_installation_capabilities_and_session():
    context = ManagementContext("synth", "SDVFAST", "caps", {"97": {}})
    scope = panel_power_scope(context, "session")
    assert scope
    assert panel_power_scope(replace(context, installation_id="other"), "session") != scope
    assert panel_power_scope(replace(context, capabilities="other"), "session") != scope
    assert panel_power_scope(replace(context, panel="SDVECUD"), "session") != scope
    for changed, session in [(replace(context, panel="unknown"), "session"),
        (replace(context, services={"94": {}}), "session"), (replace(context, capabilities=""), "session"),
        (context, None), (context, ""),
    ]:
        assert panel_power_scope(changed, session) is None
