"""Observed appointment concurrency and fixed inputs; invented visits only."""

# flake8: noqa: F811 -- shared transport fixtures are intentionally injected.
from copy import deepcopy

import pytest

from custom_components.my_verisure.core.application.maintenance import (
    AppointmentIntent, appointment_date, appointment_revision, appointment_slot,
)
from custom_components.my_verisure.core.application.management import (
    ManagementAction as A, ManagementContext, ManagementError,
)
from custom_components.my_verisure.core.tests.unit.test_management_client import (
    appointments, transport,  # noqa: F401
    _maintenance_snapshot, _maintenance_availability,
)


def _row():
    return deepcopy(_maintenance_snapshot()["maintenances"][0])


@pytest.mark.parametrize("bad", [None, "schedule", "cancel_maintenance", [], A.LIST_KEYS, A.LIST_MAINTENANCE])
def test_unsupported_operation_cannot_become_cancellation(bad):
    with pytest.raises(ManagementError):
        AppointmentIntent.parse(bad, {"appointment_ref": "a" * 64, "confirm": True, "reason": "dontWant"})


@pytest.mark.parametrize("values", [None, [], "fields", False])
def test_intent_requires_a_mapping(values):
    with pytest.raises(ManagementError):
        AppointmentIntent.parse(A.CANCEL_MAINTENANCE, values)


@pytest.mark.parametrize("slot", ["９-１３", "٩-١٣", "9:０５-13", "9-13:١٥", None, "9-13" + " " * 32])
def test_time_inputs_are_ascii_before_any_provider_lookup(slot):
    with pytest.raises(ManagementError):
        appointment_slot(slot)


@pytest.mark.parametrize("value", [None, 20270101, "２０２７-01-01", "2027-02-29", "2027-13-01"])
def test_date_inputs_are_ascii_and_calendar_valid(value):
    with pytest.raises(ManagementError):
        appointment_date(value)


@pytest.mark.parametrize("slot", ["0-24", "00:00 - 24:00", "9:05-13", "09-13:15"])
def test_valid_time_ranges_preserve_provider_spelling(slot):
    assert appointment_slot(slot) == slot


@pytest.mark.parametrize("slot", ["0-24:01", "24-25", "0-0", "9:60-13", "9-13:60", "23-6", "-1-8"])
def test_invalid_ranges_are_rejected(slot):
    with pytest.raises(ManagementError):
        appointment_slot(slot)


def test_revision_binds_resource_installation_and_exact_readable_observation():
    row = _row()
    revision = appointment_revision("installation", row)
    assert isinstance(revision, str) and len(revision) == 64
    assert revision == appointment_revision("installation", dict(reversed(list(row.items()))))
    assert revision == appointment_revision("installation", {**row, "technicianUrl": "private", "address": "private"})
    assert revision != appointment_revision("other-installation", row)
    assert revision != appointment_revision("installation", {**row, "id": "other-visit"})
    assert revision != appointment_revision("installation", {**row, "slot": "9-13"})
    assert revision != appointment_revision("installation", {**row, "date": None, "slot": None})
    assert row == _row()


@pytest.mark.parametrize("field", ["type", "duration"])
def test_missing_null_false_zero_and_other_metadata_remain_distinct(field):
    row = _row()
    revisions = {appointment_revision("installation", row)}
    for value in (None, False, True, 0, 1, 1.0, 1.5, "", "0", "unknown"):
        revision = appointment_revision("installation", {**row, field: value})
        assert revision is not None and revision not in revisions
        revisions.add(revision)


@pytest.mark.parametrize("field,value", [
    ("id", None), ("id", True), ("id", ""),
    ("suspended", True), ("suspended", None), ("suspended", 0), ("suspended", "false"),
    ("date", None), ("date", "2027-02-30"), ("date", []),
    ("slot", None), ("slot", "9-14:99"),
    ("duration", []), ("duration", {}), ("duration", "x" * 129),
    ("duration", 2**53), ("duration", -(2**53)), ("duration", 10**400),
    ("duration", float("nan")), ("duration", float("inf")), ("duration", -float("inf")),
])
def test_unknown_or_malformed_baseline_has_no_edit_revision(field, value):
    assert appointment_revision("installation", {**_row(), field: value}) is None


@pytest.mark.parametrize("field", ["id", "suspended", "date", "slot"])
def test_missing_required_observation_cannot_become_an_edit_baseline(field):
    row = _row()
    row.pop(field)
    assert appointment_revision("installation", row) is None


def test_integer_resource_identity_matches_existing_reference_normalization():
    assert appointment_revision("installation", {**_row(), "id": 17}) == appointment_revision("installation", {**_row(), "id": "17"})


@pytest.mark.parametrize("case", ["duplicate", "unknown-suspension", "partial-date", "invalid-metadata", "no-id"])
async def test_list_withholds_revision_for_an_ambiguous_or_uneditable_visit(transport, appointments, case):
    client, _, replies, _ = transport
    context, _ = appointments
    snapshot = _maintenance_snapshot()
    first = snapshot["maintenances"][0]
    if case == "duplicate":
        snapshot["maintenances"].append(deepcopy(first))
    elif case == "unknown-suspension":
        first.pop("suspended")
    elif case == "partial-date":
        first["slot"] = None
    elif case == "invalid-metadata":
        first["duration"] = []
    else:
        first.pop("id")
    replies.append(snapshot)
    result = await client.execute(A.LIST_MAINTENANCE, context, None, {})
    assert "revision" not in result["items"][0]


async def test_selected_visit_change_after_observation_is_not_overwritten(transport, appointments):
    client, calls, replies, _ = transport
    context, reference = appointments
    replies.append(_maintenance_snapshot())
    observed = await client.execute(A.LIST_MAINTENANCE, context, None, {})
    revision = observed["items"][0]["revision"]
    calls.clear()
    replies.extend([
        _maintenance_snapshot(visit_date="2027-01-08"), _maintenance_availability(),
        {"res": "OK"}, _maintenance_snapshot(visit_date="2027-01-09"),
    ])
    with pytest.raises(ManagementError, match="changed"):
        await client.execute(A.SCHEDULE_MAINTENANCE, context, None, {
            "appointment_ref": reference, "date": "2027-01-09", "slot": "9-13",
            "confirm": True, "expected_revision": revision,
        })
    assert [r[1] for r in calls] == ["xSListAppointment"]


@pytest.mark.parametrize("action,values,operations", [
    (A.LIST_MAINTENANCE_SLOTS, {"date_from": "2027-01-09"}, ["xSListAppointment", "xSAppointmentCapacity"]),
    (A.SCHEDULE_MAINTENANCE, {"date": "2027-01-09", "slot": "9-13", "confirm": True}, ["xSListAppointment", "xSAppointmentCapacity", "xSScheduleAppointment", "xSListAppointment"]),
    (A.CANCEL_MAINTENANCE, {"reason": "canNot", "confirm": True}, ["xSListAppointment", "xSCancelAppointment", "xSListAppointment"]),
])
async def test_matching_observation_reuses_existing_reads(transport, appointments, action, values, operations):
    client, calls, replies, _ = transport
    context, reference = appointments
    replies.append(_maintenance_snapshot())
    if action is not A.CANCEL_MAINTENANCE:
        replies.append(_maintenance_availability())
    if action is not A.LIST_MAINTENANCE_SLOTS:
        replies.extend([{"res": "OK"}, _maintenance_snapshot(
            visit_date="2027-01-09" if action is A.SCHEDULE_MAINTENANCE else None,
            slot="09:00 - 13:00" if action is A.SCHEDULE_MAINTENANCE else None,
        )])
    await client.execute(action, context, None, {
        "appointment_ref": reference, "expected_revision": appointment_revision("installation", _row()), **values,
    })
    assert [call[1] for call in calls] == operations


@pytest.mark.parametrize("action,values", [
    (A.LIST_MAINTENANCE_SLOTS, {"date_from": "2027-01-09"}),
    (A.CANCEL_MAINTENANCE, {"reason": "dontWant", "confirm": True}),
    (A.SCHEDULE_MAINTENANCE, {"date": "2027-01-07", "slot": "9-13", "confirm": True}),
])
@pytest.mark.parametrize("change", ["type", "duration", "suspension", "disappeared", "partial", "ambiguous"])
async def test_observed_conflict_stops_before_capacity_write_or_noop(transport, appointments, action, values, change):
    client, calls, replies, _ = transport
    context, reference = appointments
    snapshot = _maintenance_snapshot()
    first = snapshot["maintenances"][0]
    if change in ("type", "duration"):
        first[change] = 0
    elif change == "suspension":
        first["suspended"] = None
    elif change == "partial":
        first["date"] = None
    elif change == "ambiguous":
        snapshot["maintenances"].append(deepcopy(first))
    else:
        snapshot["maintenances"].pop(0)
    replies.append(snapshot)
    with pytest.raises(ManagementError):
        await client.execute(action, context, None, {
            "appointment_ref": reference, "expected_revision": appointment_revision("installation", _row()), **values,
        })
    assert [call[1] for call in calls] == ["xSListAppointment"]


@pytest.mark.parametrize("action,values", [
    (A.LIST_MAINTENANCE_SLOTS, {"date_from": "2027-01-09"}),
    (A.CANCEL_MAINTENANCE, {"reason": "dontWant", "confirm": True}),
    (A.SCHEDULE_MAINTENANCE, {"date": "2027-01-07", "slot": "9-13", "confirm": True}),
])
@pytest.mark.parametrize("revision", [None, False, 0, {}, "a" * 63, "A" * 64, "b" * 65])
async def test_invalid_expected_revision_is_rejected_before_provider_io(transport, appointments, action, values, revision):
    client, calls, _, _ = transport
    context, reference = appointments
    with pytest.raises(ManagementError):
        await client.execute(action, context, None, {"appointment_ref": reference, "expected_revision": revision, **values})
    assert calls == []


@pytest.mark.parametrize("cancel", [False, True])
async def test_matching_revision_preserves_noop_without_writing(transport, appointments, cancel):
    client, calls, replies, _ = transport
    context, reference = appointments
    snapshot = _maintenance_snapshot(visit_date=None, slot=None) if cancel else _maintenance_snapshot()
    replies.append(snapshot)
    action = A.CANCEL_MAINTENANCE if cancel else A.SCHEDULE_MAINTENANCE
    values = {"reason": "dontWant"} if cancel else {"date": "2027-01-07", "slot": "9-13"}
    result = await client.execute(action, context, None, {
        "appointment_ref": reference, "expected_revision": appointment_revision("installation", snapshot["maintenances"][0]),
        "confirm": True, **values,
    })
    assert result["changed"] is False
    assert [call[1] for call in calls] == ["xSListAppointment"]


async def test_observation_digest_does_not_grant_missing_entitlement(transport, appointments):
    client, calls, _, _ = transport
    _, reference = appointments
    context = ManagementContext("installation", "SDVFAST", "permissions", {})
    with pytest.raises(ManagementError):
        await client.execute(A.CANCEL_MAINTENANCE, context, None, {
            "appointment_ref": reference, "expected_revision": appointment_revision("installation", _row()),
            "confirm": True, "reason": "dontWant",
        })
    assert calls == []
