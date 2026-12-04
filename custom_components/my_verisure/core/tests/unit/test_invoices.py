"""Verify the minimized invoice projection and its session-scoped lifetime."""

from dataclasses import replace
from datetime import date

import pytest

from custom_components.my_verisure.core.application.invoices import (
    Invoice, InvoiceScope, InvoiceSelections, InvoiceTarget, invoice_observation,
)
from custom_components.my_verisure.core.application.management import ManagementContext, ManagementError

CONTEXT = ManagementContext("sample", "SDVFAST", "sample-capability", {"51": {}})
INVOICE = {"numInvoice": "example-A / 23", "contract": "example-contract", "date": "2026-10-15"}
TARGET = InvoiceTarget(INVOICE["numInvoice"], INVOICE["contract"])


@pytest.mark.parametrize("changes, session", [
    ({"services": {}}, "same"), ({"panel": "unknown"}, "same"), ({"capabilities": ""}, "same"),
    ({}, ""), ({}, None), ({}, 12),
])
def test_scope_requires_positive_eligibility(changes, session):
    with pytest.raises(ManagementError):
        InvoiceScope.open(replace(CONTEXT, **changes), session)


def test_scope_binds_installation_panel_capabilities_and_session():
    scope = InvoiceScope.open(CONTEXT, "same")
    assert len(scope.binding) == 64
    scope.require_context(CONTEXT, "same")
    for changed in (
        replace(CONTEXT, installation_id="another"), replace(CONTEXT, panel="MODPRO"),
        replace(CONTEXT, capabilities="changed"), CONTEXT,
    ):
        with pytest.raises(ManagementError):
            scope.require_context(changed, "another" if changed == CONTEXT else "same")


def test_projection_keeps_exact_distinct_targets_and_unknown_dates():
    assert invoice_observation({"invoices": []}) == ([], 0)
    observed, omitted = invoice_observation({"invoices": [
        INVOICE, {**INVOICE, "amount": "private", "owner": "private"},
        {**INVOICE, "contract": "another", "date": "unreported"},
        None, {**INVOICE, "numInvoice": ""}, {**INVOICE, "contract": 9}, {**INVOICE, "contract": " ambiguous "},
    ]})
    assert observed == [Invoice(TARGET, date(2026, 10, 15)), Invoice(InvoiceTarget(TARGET.number, "another"), None)]
    assert omitted == 4
    assert TARGET.number not in repr(observed) and "private" not in repr(observed)


@pytest.mark.parametrize("rows", [None, {}, [None] * 257, [INVOICE, {**INVOICE, "date": "2026-09-10"}]])
def test_malformed_or_ambiguous_lists_are_unavailable(rows):
    with pytest.raises(ManagementError):
        invoice_observation({"invoices": rows})


def test_selections_are_volatile_and_replaced_per_actor():
    selections = InvoiceSelections()
    scope = InvoiceScope.open(CONTEXT, "same")
    other_scope = InvoiceScope.open(CONTEXT, "another")
    observed = [Invoice(TARGET, None)]
    row, = selections.publish(scope, "actor", observed, 1, now=5)["invoices"]
    reference = row["reference"]
    assert row["date"] is None and len(reference) == 32
    assert selections.require(scope, "actor", reference, now=20) == TARGET
    for active, actor, candidate in ((other_scope, "actor", reference), (scope, "second", reference), (scope, "actor", "X")):
        with pytest.raises(ManagementError):
            selections.require(active, actor, candidate, now=20)
    selections.publish(scope, "actor", [], 0, now=10)
    with pytest.raises(ManagementError):
        selections.require(scope, "actor", reference, now=11)


def test_selections_expire_evict_and_clear_on_scope_change():
    selections = InvoiceSelections()
    scope = InvoiceScope.open(CONTEXT, "same")
    observed = [Invoice(TARGET, date(2026, 10, 15))]

    def publish(actor, now):
        row, = selections.publish(scope, actor, observed, 0, now=now)["invoices"]
        assert row["date"] == "2026-10-15"
        return row["reference"]

    first = publish("actor-0", 0)
    for index in range(1, 8):
        publish(f"actor-{index}", index)
    assert selections.expire(10) == 300
    last = publish("actor-8", 8)
    with pytest.raises(ManagementError):
        selections.require(scope, "actor-0", first, now=10)
    assert selections.expire(301) == 302
    assert selections.require(scope, "actor-8", last, now=307) == TARGET
    with pytest.raises(ManagementError):
        selections.require(scope, "actor-8", last, now=308)
    last = publish("actor-8", 310)
    selections.synchronize(None)
    selections.synchronize(scope)
    with pytest.raises(ManagementError):
        selections.require(scope, "actor-8", last, now=310)
    assert selections.expire(500) is None
