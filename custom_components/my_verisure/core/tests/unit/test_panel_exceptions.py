"""Verify the bounded projection and private lifetime of panel alerts."""

from dataclasses import replace

import pytest

from custom_components.my_verisure.core.application.coordinator_snapshot import persistable_snapshot
from custom_components.my_verisure.core.application.management import ManagementContext
from custom_components.my_verisure.core.application.panel_exceptions import (
    PANEL_EXCEPTIONS_RECEIPT, bind_panel_exceptions, panel_exceptions_sample, panel_exceptions_scope,
    panel_exceptions_view, with_panel_exceptions,
)
from custom_components.my_verisure.core.log_utils import redact_sensitive_data

_ALIAS = "Synthetic entryway"


def snapshot(sample):
    return {"last_updated": 1010, "alarm_status": {"data": {"panel_exceptions": sample, "external": {"status": False}}},
            "detailed_installation": {"installation": {"numinst": "synth", "role": "OWNER", "panel": "SDVFAST",
                "capabilities": "caps", "services": [{"id_service": "97", "active": True, "visible": True}]}}}


@pytest.mark.parametrize(("code", "kind"), [
    ("0", "open_zone"), ("1", "tamper"), ("2", "low_battery"), ("3", "ac_fault"), ("4", "supervision"),
    ("5", "battery_fault"), ({"code": "61303"}, "open_zone"), ({"code": "alarm-manager.usm3"}, "open_zone"),
    ({"code": ["bad"]}, "unknown"), ({}, "unknown"), ("61303", "unknown"), ("x", "unknown"), (0, "unknown"),
    (None, "unknown"),
])
def test_official_codes_preserve_only_the_classification_and_optional_literal_labels(code, kind):
    sample = panel_exceptions_sample([{"status": code, "alias": _ALIAS, "deviceType": "MG", "ignored": "extra"}], 1000)
    payload = snapshot(sample)
    bind_panel_exceptions(payload, "synth", "private-session")
    receipt = payload[PANEL_EXCEPTIONS_RECEIPT]
    assert panel_exceptions_view(receipt, receipt.scope, 1010, 660) == {
        "state": "reported", "observed_at": 1000, "expires_at": 1660, "incomplete": False,
        "alerts": [{"kind": kind, "alias": _ALIAS, "device_type": "MG"}],
    }


@pytest.mark.parametrize("alias", ["", "  ", "x" * 129, "x\r", "\u2028", "name\u202e", None, ["string"]])
def test_unrenderable_labels_are_omitted_without_a_false_clear(alias):
    sample = panel_exceptions_sample([{"status": "4", "alias": alias, "deviceType": "unsafe family"}], 1000)
    assert sample.rows == (("supervision", None, None),) and sample.incomplete is False


def test_explicit_empty_is_distinct_from_omission_corruption_and_truncation():
    zones = {"external": {"status": False}}
    assert with_panel_exceptions(zones, panel_exceptions_sample(None, 1000)) is zones
    sample = panel_exceptions_sample([], 1000)
    assert with_panel_exceptions(zones, sample) == {**zones, "panel_exceptions": sample}
    assert sample.rows == () and sample.incomplete is False
    incomplete = panel_exceptions_sample([None, {}, {"alias": _ALIAS}], 1000)
    assert incomplete.rows == () and incomplete.incomplete is True
    capped = panel_exceptions_sample([{"status": "0", "deviceType": 4}] * 129, 1000)
    assert len(capped.rows) == 128 and capped.incomplete is True
    assert capped.rows[0] == ("open_zone", None, None)


def test_receipt_is_volatile_and_scope_or_age_prevents_alias_disclosure():
    sample = panel_exceptions_sample([{"status": "0", "alias": _ALIAS}], 1000)
    payload = snapshot(sample)
    bind_panel_exceptions(payload, "synth", "private-session")
    receipt = payload[PANEL_EXCEPTIONS_RECEIPT]
    assert all(_ALIAS not in repr(value) for value in (payload, persistable_snapshot(payload), redact_sensitive_data(payload),
        redact_sensitive_data({"exceptions": [{"alias": _ALIAS}], "panel_exceptions": sample})))
    assert payload["alarm_status"]["data"] == {"external": {"status": False}}
    assert panel_exceptions_view(receipt, receipt.scope, 1660, 660) == {"state": "stale"}
    assert panel_exceptions_view(receipt, receipt.scope, 999, 660) == {"state": "stale"}
    assert panel_exceptions_view(receipt, "rotated", 1010, 660) == {"state": "unknown"}
    assert panel_exceptions_view(None, receipt.scope, 1010, 660) == {"state": "unknown"}
    bind_panel_exceptions(payload, "synth", "private-session")
    assert PANEL_EXCEPTIONS_RECEIPT not in payload


@pytest.mark.parametrize(("installation", "session"), [("unrelated", "session"), ("synth", None)])
def test_no_receipt_binds_without_current_owner_context_and_session(installation, session):
    payload = snapshot(panel_exceptions_sample([], 1000))
    bind_panel_exceptions(payload, installation, session)
    assert PANEL_EXCEPTIONS_RECEIPT not in payload
    assert payload["alarm_status"]["data"] == {"external": {"status": False}}


def test_supported_service_scope_is_bound_to_installation_panel_permissions_and_session():
    context = ManagementContext("synth", "SDVFAST", "caps", {"97": {}})
    scope = panel_exceptions_scope(context, "session")
    assert scope and len(scope) == 64
    for changed in (replace(context, installation_id="other"), replace(context, capabilities="other"),
                    replace(context, panel="SDVECUD")):
        assert panel_exceptions_scope(changed, "session") not in (None, scope)
    assert panel_exceptions_scope(context, "new-session") != scope
    for changed, session in [(replace(context, panel="other"), "session"), (replace(context, services={}), "session"),
                             (replace(context, capabilities=""), "session"), (context, ""), (context, 1)]:
        assert panel_exceptions_scope(changed, session) is None
