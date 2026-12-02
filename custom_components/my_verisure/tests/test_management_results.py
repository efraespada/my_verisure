"""Deterministic entry-owned timer and observation adapter contracts.

Generated with ha-integration@aurora-smart-home v1.1.0
https://github.com/tonylofgren/aurora-smart-home
"""

from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from custom_components.my_verisure.core.application.management import ManagementAction as A, ManagementError
from custom_components.my_verisure.management_results import ManagementResults

REF = "physical_" + "a" * 64


class Clock:
    def __init__(self):
        self.now = 0
        self.handles = []
        self.immediates = []

    def time(self):
        return self.now

    def call_at(self, deadline, callback):
        handle = SimpleNamespace(when=lambda: deadline, cancel=Mock(), callback=callback)
        self.handles.append(handle)
        return handle

    def call_soon(self, callback):
        handle = SimpleNamespace(cancel=Mock(), callback=callback)
        self.immediates.append(handle)
        return handle


@pytest.fixture
def runtime():
    clock = Clock()
    scope = SimpleNamespace(session="session", closing=False)
    notify = Mock()
    result = ManagementResults(SimpleNamespace(loop=clock), lambda: scope.session, notify, lambda: scope.closing)
    return result, clock, scope, notify


def test_timer_starts_only_after_a_confirmed_timed_observation(runtime):
    result, clock, _, notify = runtime
    assert result.view(REF) == {} and clock.handles == []
    token = result.begin(REF, A.SET_DEVICE_CHIME, {"enabled": True})
    assert clock.handles == []
    assert result.confirm(token, {"enabled": True})
    handle = clock.handles[0]
    assert handle.when() == 300
    assert result.view(REF)["chime"]["value"] is True
    assert len(clock.handles) == 1
    clock.now = 300
    handle.callback()
    assert result.view(REF)["chime"]["state"] == "stale"
    assert result._timer is None and notify.call_count == 2


def test_scope_change_and_close_cancel_the_only_owned_timer(runtime):
    result, clock, scope, _ = runtime
    token = result.begin(REF, A.SET_DEVICE_CHIME, {"enabled": True})
    result.confirm(token, {"enabled": True})
    old = clock.handles[0]
    scope.session = "other"
    assert result.view(REF) == {}
    old.cancel.assert_called_once()
    token = result.begin(REF, A.SET_DEVICE_CHIME, {"enabled": False})
    result.confirm(token, {"enabled": False})
    latest = clock.handles[-1]
    result.close()
    latest.cancel.assert_called_once()
    result.close()
    assert result.view(REF) == {}


def test_closing_stops_rescheduling_and_notifications(runtime):
    result, clock, scope, notify = runtime
    token = result.begin(REF, A.SET_DEVICE_CHIME, {"enabled": True})
    result.confirm(token, {"enabled": True})
    scope.closing = True
    result.view(REF)
    clock.handles[0].cancel.assert_called_once()
    notify.reset_mock()
    result.fail(token)
    assert result._timer is None
    notify.assert_not_called()


def test_session_change_during_operation_rejects_result_and_bad_intent_cleans_timer(runtime):
    result, clock, scope, _ = runtime
    token = result.begin(REF, A.SET_DEVICE_CHIME, {"enabled": True})
    scope.session = "other"
    assert not result.confirm(token, {"enabled": True})
    token = result.begin(REF, A.SET_DEVICE_CHIME, {"enabled": False})
    result.confirm(token, {"enabled": False})
    scope.session = "third"
    with pytest.raises(ManagementError):
        result.begin(REF, A.SET_DEVICE_CHIME, {"enabled": "PRIVATE"})
    clock.handles[0].cancel.assert_called_once()


def test_listener_failure_has_a_fixed_log_and_does_not_expose_values(runtime, caplog):
    result, _, _, notify = runtime
    notify.side_effect = RuntimeError("PRIVATE")
    token = result.begin(REF, A.RENAME_DEVICE, {"alias": "Example"})
    assert result.confirm(token, {"alias": "Example"})
    result.notify()
    assert "PRIVATE" not in caplog.text and "Example" not in caplog.text
    assert "Could not publish" in caplog.text


def test_alias_reconciliation_uses_no_timer_or_network(runtime):
    result, clock, _, _ = runtime
    result.reconcile({}, "entry", "installation")
    assert result.view(REF) == {} and clock.handles == []


def test_reading_at_expiry_still_notifies_other_consumers_without_recursion(runtime):
    result, clock, _, notify = runtime
    token = result.begin(REF, A.SET_DEVICE_CHIME, {"enabled": True})
    result.confirm(token, {"enabled": True})
    clock.now = 300
    assert result.view(REF)["chime"]["value"] is None
    clock.handles[0].cancel.assert_called_once()
    assert len(clock.immediates) == 1
    result.view(REF)
    assert len(clock.immediates) == 1
    clock.immediates[0].callback()
    assert notify.call_count == 2 and result._pending_notify is None


def test_close_cancels_the_coalesced_notification_for_a_replaced_session(runtime):
    result, clock, scope, notify = runtime
    token = result.begin(REF, A.RENAME_DEVICE, {"alias": "Example"})
    result.confirm(token, {"alias": "Example"})
    scope.session = "other"
    assert result.view(REF) == {}
    result.close()
    clock.immediates[0].cancel.assert_called_once()
    assert result._pending_notify is None
    scope.closing = True
    notify.reset_mock()
    clock.immediates[0].callback()
    notify.assert_not_called()
