"""Verify bounded reader scope and explicit quick-locking observations."""

from dataclasses import replace

import pytest

from custom_components.my_verisure.core.application.device_inventory import InventoryDevice, physical_reference
from custom_components.my_verisure.core.application.management import ManagementContext, ManagementError
from custom_components.my_verisure.core.application.reader_quick_locking import (
    QuickLockingReview, ReaderQuickLockingScope, quick_locking_snapshot, quick_locking_targets, reader_quick_locking,
)

_CONTEXT = ManagementContext("installation", "SDVECUD", "capabilities", {})
_FIRST = InventoryDevice(("1", "VK", "first"), "VK", "Reader A", "01", True)
_SECOND = InventoryDevice(("1", "VK", "second"), "VK", "Reader B", "02", False)


def _row(device, value=True, **changes):
    return {"idService": device.identity[0], "type": device.family, "id": device.identity[2],
            "code": device.code, "config": {"flags": {"quickLocking": value}}, **changes}


def _scope():
    targets = quick_locking_targets("entry", "installation", [_FIRST, _SECOND])
    return ReaderQuickLockingScope.open(_CONTEXT, "session", targets)


def test_target_scope_is_exact_and_independent_of_active_flags():
    invalid = [replace(_FIRST, code=None), replace(_FIRST, code="invalid"), replace(_FIRST, code="0"),
               replace(_FIRST, family="MG"), replace(_FIRST, identity=("1", "VK", "third"), code="1")]
    scope = _scope()
    targets = quick_locking_targets("entry", "installation", [_FIRST, _SECOND, *invalid])
    assert [row.reference for row in targets] == [physical_reference("entry", "installation", _SECOND)]
    assert quick_locking_targets("entry", "installation", [replace(_FIRST, code=str(i)) for i in range(1, 66)]) == ()
    assert scope == ReaderQuickLockingScope.open(_CONTEXT, "session", scope.targets)
    scope.require_context(_CONTEXT, "session")
    for changed in (replace(_CONTEXT, installation_id="other"), replace(_CONTEXT, panel="SDVECUW"),
                    replace(_CONTEXT, capabilities="changed")):
        with pytest.raises(ManagementError):
            scope.require_context(changed, "session")
    with pytest.raises(ManagementError):
        scope.require_context(_CONTEXT, "new-session")


@pytest.mark.parametrize("context,session,targets", [
    (replace(_CONTEXT, panel="SDVFAST"), "session", True), (replace(_CONTEXT, capabilities=""), "session", True),
    (_CONTEXT, None, True), (_CONTEXT, "", True), (_CONTEXT, "session", False),
])
def test_scope_rejects_missing_authority_or_registered_reader(context, session, targets):
    with pytest.raises(ManagementError):
        ReaderQuickLockingScope.open(context, session, _scope().targets if targets else ())


@pytest.mark.parametrize("values,state", [
    ((True, True), "enabled"), ((False, False), "disabled"), ((True, False), "mixed"),
    ((True, None), "unknown"), ((True, "false"), "unknown"), ((1, False), "unknown"),
])
def test_boolean_states_are_explicit_and_never_report_provider_identifiers(values, state):
    first, second = values
    result = reader_quick_locking({"devices": [_row(_SECOND, second), _row(_FIRST, first, code="1")]}, _scope())
    assert result["state"] == state and result["omitted"] == 0
    expected = {_FIRST: first, _SECOND: second}
    assert {row["reference"]: row["enabled"] for row in result["readers"]} == {
        physical_reference("entry", "installation", target): value if type(value) is bool else None
        for target, value in expected.items()
    }


@pytest.mark.parametrize("rows,omitted", [
    ([_row(_FIRST), _row(_FIRST), _row(_SECOND, False)], 2),
    ([_row(_FIRST), _row(_FIRST, code="07"), _row(_SECOND, False)], 2),
    ([_row(_FIRST, id="replacement"), _row(_SECOND, False)], 1),
    ([_row(_FIRST, idService="2"), _row(_SECOND, False)], 1),
    ([_row(_FIRST, type="VV"), _row(_SECOND, False)], 1),
    ([None, _row(_SECOND, False)], 1), ([_row(_SECOND, False)], 0),
    ([_row(_FIRST, config=None), _row(_SECOND, False)], 0),
    ([_row(_FIRST, config={"flags": "false"}), _row(_SECOND, False)], 0),
])
def test_partial_results_never_claim_an_installation_setting(rows, omitted):
    result = reader_quick_locking({"devices": rows}, _scope())
    assert result["state"] == "unknown" and result["omitted"] == omitted
    assert next(row for row in result["readers"] if row["reference"] == physical_reference("entry", "installation", _FIRST))["enabled"] is None


def test_confirmed_empty_differs_from_missing_or_oversized_inventory():
    assert reader_quick_locking({"devices": []}, _scope()) == {"state": "empty", "readers": [], "omitted": 0}
    for rows in (None, {}, [None] * 65):
        with pytest.raises(ManagementError):
            reader_quick_locking({"devices": rows}, _scope())


def test_review_targets_the_complete_roster_with_the_official_zone_spelling():
    further = replace(_SECOND, code="012")
    targets = quick_locking_targets("entry", "installation", [_FIRST, further])
    scope = ReaderQuickLockingScope.open(_CONTEXT, "session", targets)
    current = quick_locking_snapshot({"devices": [_row(further, False), _row(_FIRST, code="001")]}, scope)
    review = QuickLockingReview("a" * 32, scope, "browse", current.settings, 300.0)
    review.require(scope, "browse", "a" * 32, 299)
    update = review.update(current, False)
    assert {row["zoneId"] for row in update} == {"VK01", "VK012"}
    assert all(row["config"] == {"flags": {"quickLocking": False}} for row in update)
    updated = quick_locking_snapshot({"devices": [_row(_FIRST, False), _row(further, False)]}, scope)
    assert review.confirmed(updated, False) and not review.confirmed(current, False)
    canonicalized = quick_locking_snapshot({"devices": [_row(_FIRST, False), _row(further, False, code="12")]}, scope)
    assert not review.confirmed(canonicalized, False)
    partial = quick_locking_snapshot({"devices": [_row(_FIRST, False)]}, scope)
    with pytest.raises(ManagementError):
        review.update(partial, False)
    with pytest.raises(ManagementError):
        review.update(updated, True)
    with pytest.raises(ManagementError):
        review.update(current, 0)
    for candidate in (
        (replace(scope, binding="other"), "browse", "a" * 32, 299), (scope, "other", "a" * 32, 299),
        (scope, "browse", "b" * 32, 299), (scope, "browse", "a" * 32, 300),
    ):
        with pytest.raises(ManagementError):
            review.require(*candidate)
