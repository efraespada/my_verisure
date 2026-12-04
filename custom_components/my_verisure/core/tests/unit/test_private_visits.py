"""Private field visits use invented cases and an entry-scoped semantic port."""

from dataclasses import replace
import math

import pytest

from custom_components.my_verisure.core.api.management_client import ManagementClient
from custom_components.my_verisure.core.application.maintenance import (
    appointment_reference,
)
from custom_components.my_verisure.core.application.management import (
    ManagementAction as A, ManagementContext, ManagementError,
)
from custom_components.my_verisure.core.application.protected_visits import (
    VisitAuthority, VisitCapacity, VisitChange, VisitRequest, VisitRoster,
    VisitSnapshot, visits_available,
)


def context(installation="invented-installation", services=None):
    return ManagementContext(installation, "SDVFAST", "caps", {"67": {}} if services is None else services)


def raw(**changes):
    return {"id": "invented-visit", "date": "2027-01-03", "slot": "9-13", "suspended": False, **changes}


def scope():
    return VisitAuthority().open(context(), "invented-session", now=20)


def snapshot(**changes):
    return VisitSnapshot.parse(raw(**changes))


def change(owned=None, *, cancel=False, original=None, **values):
    owned = owned or scope()
    original = original or snapshot()
    action = A.CANCEL_MAINTENANCE if cancel else A.SCHEDULE_MAINTENANCE
    fields = {"reason": "dontWant"} if cancel else {"date": "2027-01-09", "slot": "9-13"}
    return VisitChange.create(owned, original, action, {
        "appointment_ref": appointment_reference(owned.installation_id, original.identity),
        "expected_revision": original.revision(owned.installation_id),
        "confirm": True, **fields, **values,
    })


def capacity(owned, original=None, **changes):
    return VisitCapacity.parse(owned, original or snapshot(), "2027-01-09", {
        "res": "OK", "maintenance": {"highPrio": [{"date": "2027-01-09", "slot": "9-13"}], "lowPrio": [], **changes},
    })


def packet(phase="read", *, cancel=False):
    owned = scope()
    if phase == "read":
        return VisitRequest(owned, phase)
    if phase == "capacity":
        return VisitRequest(owned, phase, original=snapshot(), date_from="2027-01-09")
    edit = change(owned, cancel=cancel)
    return VisitRequest(
        owned, phase, edit,
        snapshot() if phase in ("write", "preflight_slots") else None,
        capacity(owned) if phase == "write" and not cancel else None,
    )


def test_private_visit_transport_has_three_explicit_operations():
    for operation in ("visit_request", "visit_send_sms", "visit_verify"):
        assert callable(getattr(ManagementClient, operation, None))


@pytest.mark.parametrize("ctx", [None, {}, context(""), context(" " * 4), context("x" * 129), ManagementContext("id", "UNKNOWN", "caps", {}), ManagementContext("id", "SDVFAST", "", {})])
def test_unknown_context_cannot_open_an_authority(ctx):
    assert not visits_available(ctx)
    with pytest.raises(ManagementError):
        VisitAuthority().open(ctx, "invented-session", now=20)


@pytest.mark.parametrize("session", [None, "", "  ", "x" * 16385, "bad\n"])
def test_session_must_be_present_bounded_and_printable(session):
    with pytest.raises(ManagementError):
        VisitAuthority().open(context(), session, now=20)


def test_authority_expires_identity_replacements_and_cancelled_forms():
    owner = VisitAuthority()
    first = owner.open(context(), "invented-session", now=20)
    owner.require(first, context(), "invented-session", now=21)
    with pytest.raises(ManagementError):
        owner.require(replace(first), context(), "invented-session", now=21)
    owner.release(replace(first))
    owner.require(first, context(), "invented-session", now=21)
    owner.release(first)
    with pytest.raises(ManagementError):
        owner.require(first, context(), "invented-session", now=22)
    second = owner.open(context(), "invented-session", now=30)
    with pytest.raises(ManagementError):
        owner.require(second, context(), "invented-session", now=330)
    owner.release(second)


def test_claim_invalidates_competing_observations_and_limit_recovers_on_expiry():
    owner = VisitAuthority()
    opened = [owner.open(context(), "invented-session", now=20) for _ in range(64)]
    with pytest.raises(ManagementError):
        owner.open(context(), "invented-session", now=20)
    owner.claim(opened[0], context(), "invented-session", now=21)
    with pytest.raises(ManagementError):
        owner.require(opened[1], context(), "invented-session", now=22)
    owner.require(opened[0], context(), "invented-session", now=22)
    owner.open(context(), "invented-session", now=320)


@pytest.mark.parametrize("field,value", [("binding", None), ("binding", "x"), ("instance", False), ("instance", "x"), ("installation_id", ""), ("can_manage", 1), ("opened_at", -1), ("deadline", math.inf), ("deadline", 319), ("deadline", math.nextafter(320, math.inf))])
def test_scope_factory_invariants_cannot_be_extended(field, value):
    with pytest.raises(ManagementError):
        replace(scope(), **{field: value})


@pytest.mark.parametrize("ctx,session", [(context("other"), "invented-session"), (context(), "other-session"), (context(services={}), "invented-session"), (None, "invented-session")])
def test_actual_scope_binding_rejects_context_or_permission_substitution(ctx, session):
    with pytest.raises(ManagementError):
        scope().require_context(ctx, session)


def test_read_only_grant_cannot_be_promoted_by_a_snapshot_or_intent():
    owner = VisitAuthority()
    ctx = context(services={})
    owned = owner.open(ctx, "invented-session", now=20)
    assert visits_available(ctx) and not owned.can_manage
    VisitRequest(owned, "read")
    with pytest.raises(ManagementError):
        owner.claim(owned, ctx, "invented-session", now=21)
    with pytest.raises(ManagementError):
        change(owned)
    with pytest.raises(ManagementError):
        VisitRequest(owned, "capacity", original=snapshot(), date_from="2027-01-09")


def test_snapshot_is_immutable_and_drops_private_unrequested_fields():
    original = raw(type=None, duration=0, technicianUrl="SECRET", address="SECRET")
    visit = VisitSnapshot.parse(original)
    original["date"] = "2027-01-08"
    copied = visit.details()
    assert copied == {"date": "2027-01-03", "slot": "9-13", "suspended": False, "type": None, "duration": 0}
    copied["slot"] = "0-24"
    assert visit.details()["slot"] == "9-13" and "SECRET" not in repr(visit)
    assert not visit.unscheduled and snapshot(date=None, slot=None).unscheduled
    assert not VisitSnapshot.parse({"id": 17}).unscheduled
    assert VisitSnapshot.parse({"id": 17}).identity == "17"


@pytest.mark.parametrize("value", [None, [], {"id": None}, {"id": True}, {"id": ""}, raw(duration=[]), raw(type={}), raw(type="x" * 129), raw(type=10**400), raw(type=math.nan), raw(type=math.inf), {"id": "i", "extra": "x" * (2**20)}, {"id": "i", "extra": object()}])
def test_malformed_snapshot_fails_without_retaining_private_payload(value):
    with pytest.raises(ManagementError):
        VisitSnapshot.parse(value)


@pytest.mark.parametrize("details", [[], (("foreign", 1),), (("date",),), ((1, 0),), (("date", {}),), (("date", None), ("date", None)), tuple(("date", None) for _ in range(6))])
def test_direct_snapshot_construction_cannot_bypass_field_limits(details):
    with pytest.raises(ManagementError):
        VisitSnapshot("invented", details)


def test_roster_missing_and_empty_are_separate_and_ids_are_private():
    owned = scope()
    unknown = VisitRoster.parse(owned, {"res": "OK", "maintenances": None})
    empty = VisitRoster.parse(owned, {"res": "OK", "maintenances": []})
    assert unknown.visits is None and empty.visits == ()
    with pytest.raises(ManagementError):
        unknown.find("invented")
    assert empty.find("invented") is None
    actual = VisitRoster.parse(owned, {"res": "OK", "maintenances": [raw()]})
    assert actual.find("invented-visit") == snapshot()
    assert "invented-visit" not in repr(actual)


@pytest.mark.parametrize("body", [{}, {"res": "WAIT", "maintenances": []}, {"res": "OK", "maintenances": {}}, {"res": "OK", "maintenances": [raw()] * 257}, {"res": "OK", "maintenances": [raw(id=17), raw(id="17")]}])
def test_roster_requires_a_bounded_authoritative_unique_list(body):
    with pytest.raises(ManagementError):
        VisitRoster.parse(scope(), body)


@pytest.mark.parametrize("visits", [[], tuple([snapshot()] * 257), (False,), (snapshot(), snapshot())])
def test_direct_roster_construction_is_bounded(visits):
    with pytest.raises(ManagementError):
        VisitRoster(scope(), visits)


def test_capacity_preserves_partial_unknown_priorities_without_fabricating_slots():
    owned = scope()
    actual = capacity(owned)
    assert actual.complete and actual.contains("2027-01-09", "9-13")
    assert not actual.contains("2027-01-09", "09:00 - 13:00")
    partial = capacity(owned, highPrio=None)
    assert not partial.complete and partial.high is None and partial.low == ()
    assert not partial.contains("2027-01-09", "9-13")
    assert capacity(owned, highPrio=[]).complete


@pytest.mark.parametrize("body", [{}, {"res": "OK"}, {"res": "WAIT", "maintenance": {}}, {"res": "OK", "maintenance": []}, {"res": "OK", "maintenance": {"highPrio": {}}}, {"res": "OK", "maintenance": {"highPrio": [None]}}, {"res": "OK", "maintenance": {"highPrio": [{}]}}, {"res": "OK", "maintenance": {"highPrio": [{}] * 257}}])
def test_capacity_rejects_unconfirmed_malformed_or_oversized_offers(body):
    with pytest.raises(ManagementError):
        VisitCapacity.parse(scope(), snapshot(), "2027-01-09", body)


@pytest.mark.parametrize("cancel", [False, True])
def test_change_and_request_build_only_the_exact_confirmed_field_packet(cancel):
    owned = scope()
    edit = change(owned, cancel=cancel)
    offers = None if cancel else capacity(owned)
    request = VisitRequest(owned, "write", edit, snapshot(), offers)
    expected = {"maintenanceId": "invented-visit", **({"reason": "dontWant"} if cancel else {"date": "2027-01-09", "slot": "9-13"})}
    assert request.variables == expected
    assert request.root == ("xSCancelAppointment" if cancel else "xSScheduleAppointment")
    assert edit.validate(snapshot()) == snapshot()
    assert "invented-visit" not in repr(request)
    assert not edit.matches(snapshot())
    assert edit.matches(None) is cancel
    after = snapshot(date=None, slot=None) if cancel else snapshot(date="2027-01-09", slot="09:00 - 13:00")
    assert edit.matches(after)


@pytest.mark.parametrize("case", ["foreign", "changed", "missing", "suspended", "metadata"])
def test_changed_visit_is_rejected_before_it_can_be_built(case):
    current = {"foreign": snapshot(id="other"), "changed": snapshot(date="2027-01-08"), "missing": None, "suspended": snapshot(suspended=None), "metadata": snapshot(duration=0)}[case]
    with pytest.raises(ManagementError, match="changed"):
        change().validate(current)


@pytest.mark.parametrize("case", ["foreign-scope", "foreign-resource", "changed-baseline", "wrong-date", "unoffered", "no-capacity"])
def test_capacity_from_another_resource_change_or_form_cannot_authorize_booking(case):
    owned = scope()
    offer = capacity(owned)
    if case == "foreign-scope":
        offer = capacity(scope())
    elif case == "foreign-resource":
        offer = capacity(owned, snapshot(id="other"))
    elif case == "changed-baseline":
        offer = capacity(owned, snapshot(duration=0))
    elif case == "wrong-date":
        offer = replace(offer, date_from="2027-01-08")
    elif case == "unoffered":
        offer = capacity(owned, highPrio=[])
    else:
        offer = None
    with pytest.raises(ManagementError):
        VisitRequest(owned, "write", change(owned), snapshot(), offer)


@pytest.mark.parametrize("phase", ["read", "capacity", "preflight", "preflight_slots", "readback"])
def test_read_packets_have_only_the_fixed_root_and_selected_resource(phase):
    request = packet(phase)
    if phase in ("capacity", "preflight_slots"):
        assert request.root == "xSAppointmentCapacity"
        assert request.variables == {"maintenanceId": "invented-visit", "dateFrom": "2027-01-09"}
    else:
        assert request.root == "xSListAppointment" and request.variables == {}


@pytest.mark.parametrize("case", ["scope", "phase", "foreign-phase", "read-edit", "missing-edit", "foreign-installation", "missing-original", "unexpected-original", "unexpected-date", "unexpected-capacity", "cancel-capacity"])
def test_invalid_packet_combinations_fail_before_transport(case):
    owned = scope()
    args = {"scope": owned, "phase": "read"}
    if case == "scope": args["scope"] = None
    elif case == "phase": args["phase"] = None
    elif case == "foreign-phase": args["phase"] = "diy"
    elif case == "read-edit": args["edit"] = change(owned)
    elif case == "missing-edit": args["phase"] = "write"
    elif case == "foreign-installation": args.update(phase="preflight", edit=change(replace(owned, installation_id="other")))
    elif case == "missing-original": args.update(phase="preflight_slots", edit=change(owned))
    elif case == "unexpected-original": args["original"] = snapshot()
    elif case == "unexpected-date": args["date_from"] = "2027-01-09"
    elif case == "unexpected-capacity": args["capacity"] = capacity(owned)
    else: args.update(phase="preflight_slots", edit=change(owned, cancel=True), original=snapshot())
    with pytest.raises(ManagementError):
        VisitRequest(**args)


def test_direct_roster_requires_a_scope_and_valid_metadata_preserves_types():
    with pytest.raises(ManagementError):
        VisitRoster(None, ())
    visit = snapshot(type=1.5, duration=-3)
    assert type(visit.details()["type"]) is float and visit.details()["type"] == 1.5
    assert visit.details()["duration"] == -3


@pytest.mark.parametrize("fields", [
    {"scope": None}, {"original": None}, {"original": snapshot(suspended=None)},
    {"high": []}, {"high": tuple(("2027-01-09", "9-13") for _ in range(257))},
    {"high": (None,)}, {"high": (("2027-01-09",),)},
    {"date_from": "2027-02-31"}, {"high": (("2027-01-09", "9-13:99"),)},
])
def test_direct_capacity_cannot_bypass_bounded_resource_or_offer_rules(fields):
    with pytest.raises(ManagementError):
        replace(capacity(scope()), **fields)


@pytest.mark.parametrize("fields", [
    {"installation_id": None}, {"original": None}, {"action": None},
    {"action": A.LIST_MAINTENANCE}, {"action": "schedule_maintenance"},
    {"intent": None}, {"confirmed": False}, {"confirmed": 1},
    {"original": snapshot(suspended=None)},
])
def test_direct_change_cannot_bypass_confirmation_or_baseline(fields):
    with pytest.raises(ManagementError):
        replace(change(), **fields)


def test_cross_reference_noop_and_unsupported_extra_mutation_fields_are_rejected():
    edit = change()
    with pytest.raises(ManagementError):
        replace(edit, intent=replace(edit.intent, reference="f" * 64))
    with pytest.raises(ManagementError):
        replace(edit, intent=replace(edit.intent, reason="dontWant"))
    assert not edit.matches(snapshot(suspended=None))
    owned = scope()
    no_op = change(owned, date="2027-01-03")
    with pytest.raises(ManagementError):
        no_op.variables(owned, snapshot(), capacity(owned))
    with pytest.raises(ManagementError):
        change(owned).variables(replace(owned, installation_id="other"), snapshot(), capacity(owned))
    with pytest.raises(ManagementError):
        change(owned, cancel=True).variables(owned, snapshot(), capacity(owned))
    with pytest.raises(ManagementError):
        VisitRequest(owned, "capacity", original=snapshot(suspended=None), date_from="2027-01-09")
