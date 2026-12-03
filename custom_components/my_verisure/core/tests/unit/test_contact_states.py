"""Verify the selection and projection of invented Home Status contacts.

Generated with ha-integration@aurora-smart-home v1.1.0
https://github.com/tonylofgren/aurora-smart-home
"""

from dataclasses import replace

import pytest

from custom_components.my_verisure.core.application.contact_states import (
    ContactReadScope,
    contact_states,
    contact_targets,
    validate_contact_states,
)
from custom_components.my_verisure.core.application.device_inventory import InventoryDevice, physical_reference
from custom_components.my_verisure.core.application.management import ManagementContext, ManagementError


def device(code, *, family="MG", name=None, identity="first", active=True):
    return InventoryDevice(("1", family, identity), family, name, code, active)


@pytest.mark.parametrize("code,zone", [("6", "MG06"), ("06", "MG06"), ("006", "MG06"), ("12", "MG12"), ("010", "MG010"),
    ("0", "MG00"), ("1000", "MG1000")])
def test_official_ascii_zone_normalization_keeps_ha_identity(code, zone):
    unit = device(code)
    [item] = contact_targets("entry", "installation", (unit,))
    assert item.zone == zone and item.reference == physical_reference("entry", "installation", unit)
    assert contact_targets("entry", "installation", (replace(unit, alias="New alias"),)) == (item,)


@pytest.mark.parametrize("code", [None, "", " 6", "6 ", "+6", "-6", "99x", "٠٦", "0" * 17])
def test_bad_codes_do_not_grant_contact_identity(code):
    assert contact_targets("entry", "installation", (device(code),)) == ()


def test_same_zone_ambiguity_rejects_all_matching_physical_records():
    rows = (device("6"), device("06", identity="elsewhere", active=False),
            device("06", family="MR", identity="contact"),
            device("06", family="YP", identity="camera"), device("07", identity="inactive", active=False))
    [target] = contact_targets("entry", "installation", rows)
    assert target.zone == "MR06"
    assert not contact_targets("entry", "installation", rows * 129)


@pytest.fixture
def snapshot():
    context = ManagementContext("installation", "SDVFAST", "caps", {"531": {}})
    targets = contact_targets("entry", "installation", (device("6"), device("7", family="MR", identity="other")))
    scope = ContactReadScope.open(context, "session", targets)
    return context, scope, targets


@pytest.mark.parametrize("value,opened", [("open", True), ("closed", False), ("OPEN", None), ("unknown", None), (False, None), (None, None), (0, None)])
def test_only_literal_official_contact_states_are_reported(snapshot, value, opened):
    _, scope, targets = snapshot
    result = contact_states({"res": "OK", "devices": [
        {"zoneId": targets[0].zone, "magneticState": {"value": value, "timestamp": "provider timestamp"}, "rssiRf": 91},
        {"zoneId": "MG99", "magneticState": {"value": "closed"}},
    ]}, scope)
    assert result == {"contacts": {
        targets[0].reference: {"open": opened, "reported_at": "provider timestamp" if opened is not None else None},
        targets[1].reference: {"open": None, "reported_at": None},
    }}
    assert validate_contact_states(result, scope) == result["contacts"]
    assert targets[0].zone not in repr(result)


def test_duplicate_omitted_and_partial_rows_stay_unknown(snapshot):
    _, scope, targets = snapshot
    [first, second] = targets
    duplicated = {"zoneId": first.zone, "magneticState": {"value": "closed", "timestamp": 123}}
    data = {"res": "OK", "devices": [duplicated, duplicated, {"zoneId": second.zone}]}
    result = contact_states(data, scope)
    assert all(item == {"open": None, "reported_at": None} for item in result["contacts"].values())
    assert contact_states({"res": "OK", "devices": []}, scope) == result


@pytest.mark.parametrize("response", [None, {}, {"res": "KO"}, {"res": "OK", "devices": None},
    {"res": "OK", "devices": [None]}, {"res": "OK", "devices": [{}] * 513}])
def test_malformed_provider_document_is_not_a_confirmed_empty_read(snapshot, response):
    with pytest.raises(ManagementError):
        contact_states(response, snapshot[1])


def test_entitlement_and_session_cannot_be_substituted(snapshot):
    context, scope, targets = snapshot
    scope.require_context(context, "session")
    for changed, token in ((context, "other"), (replace(context, panel="SDVFSW"), "session"),
                           (replace(context, installation_id="other"), "session"),
                           (replace(context, services={}), "session")):
        with pytest.raises(ManagementError):
            scope.require_context(changed, token)
    with pytest.raises(ManagementError):
        ContactReadScope.open(context, "", targets)
    with pytest.raises(ManagementError):
        ContactReadScope.open(replace(context, capabilities=""), "session", targets)
    with pytest.raises(ManagementError):
        ContactReadScope.open(context, "session", ())


@pytest.mark.parametrize("timestamp,expected", [(0, 0), (1700000000000, 1700000000000), (-1, None), (2**53, None),
    (True, None), (" ", None), ("date\nother", None), ("z" * 65, None), (None, None)])
def test_source_timestamp_is_never_replaced_with_receipt_time(snapshot, timestamp, expected):
    _, scope, targets = snapshot
    result = contact_states({"res": "OK", "devices": [
        {"zoneId": 10, "magneticState": {"value": "open"}},
        {"zoneId": targets[0].zone, "magneticState": {"value": "closed", "timestamp": timestamp}},
    ]}, scope)
    assert result["contacts"][targets[0].reference] == {"open": False, "reported_at": expected}


@pytest.mark.parametrize("row", [None, {}, {"open": True, "reported_at": None, "zoneId": "MG06"},
    {"open": 0, "reported_at": None}, {"open": None, "reported_at": 1}, {"open": True, "reported_at": []}])
def test_publication_rejects_malformed_projected_readings(snapshot, row):
    _, scope, targets = snapshot
    rows = {target.reference: {"open": None, "reported_at": None} for target in targets}
    rows[targets[0].reference] = row
    with pytest.raises(ManagementError):
        validate_contact_states({"contacts": rows}, scope)


@pytest.mark.parametrize("response", [None, {"contacts": 1}, {"contacts": {}}, {"contacts": {}, "observed_at": 1}])
def test_publication_requires_exact_resources_and_projection(snapshot, response):
    with pytest.raises(ManagementError):
        validate_contact_states(response, snapshot[1])
