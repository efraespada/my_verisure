"""Deterministic panel observation lifetime and publication adapter contracts.

Generated with ha-integration@aurora-smart-home v1.1.0
https://github.com/tonylofgren/aurora-smart-home
"""

from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from custom_components.my_verisure.core.application.management import ManagementAction as A, ManagementContext, ManagementError
from custom_components.my_verisure.panel_settings_results import PanelSettingsResults

VALUES = {"entry_time_total": 30, "exit_time_total": 60, "entry_time_partial": 45, "exit_time_partial": 90}
RESPONSE = {**VALUES, "write_options": {"entry": [30, 45, 60], "exit": [60, 90, 120]}}


class Clock:
    def __init__(self):
        self.now, self.handles, self.immediates = 0, [], []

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
    scope = SimpleNamespace(session="session", panel="SDVFAST", installation="synthetic", closing=False)
    notify = Mock()
    result = PanelSettingsResults(SimpleNamespace(loop=clock), lambda: (scope.installation, scope.panel, scope.session), notify, lambda: scope.closing)
    ctx = ManagementContext(scope.installation, scope.panel, "permissions", {"511": {}})
    return result, clock, scope, notify, ctx


def confirmed(runtime):
    result, _, _, _, ctx = runtime
    token = result.begin(ctx, A.GET_ENTRY_EXIT_DELAYS, {})
    assert result.confirm(token, RESPONSE)
    return token


def test_one_timer_expires_locally_without_provider_polling(runtime):
    result, clock, _, notify, _ = runtime
    assert result.view()["resources"] == [] and clock.handles == []
    confirmed(runtime)
    handle = clock.handles[0]
    assert handle.when() == 300 and len(clock.handles) == 1
    assert result.view()["resources"][0]["settings"]["entry_time_total"]["value"] == 30
    clock.now = 300
    handle.callback()
    assert result.view()["resources"][0]["settings"]["entry_time_total"]["state"] == "stale"
    assert result._timer is None and notify.call_count == 2


@pytest.mark.parametrize("change", ["session", "panel", "installation"])
def test_scope_change_rejects_late_replies_and_defers_listener_notification(runtime, change):
    result, clock, scope, notify, ctx = runtime
    confirmed(runtime)
    handle = clock.handles[0]
    setattr(scope, change, "other")
    assert result.view()["resources"] == []
    result.view()
    assert len(clock.immediates) == 1
    handle.cancel.assert_called_once()
    clock.immediates[0].callback()
    assert result._pending_notify is None and notify.call_count == 2
    if change != "session":
        with pytest.raises(ManagementError):
            result.begin(ctx, A.GET_ENTRY_EXIT_DELAYS, {})
    else:
        token = result.begin(ctx, A.GET_ENTRY_EXIT_DELAYS, {})
        result.fail(token)


def test_session_change_during_operation_discards_result_and_failure(runtime):
    result, _, scope, _, ctx = runtime
    token = result.begin(ctx, A.SET_ENTRY_EXIT_DELAYS, VALUES)
    scope.session = "other"
    assert not result.confirm(token, VALUES)
    result.fail(token)
    assert result.view()["resources"] == []


def test_failed_operation_consumes_pending_observations_and_recovers(runtime):
    result, clock, _, _, ctx = runtime
    confirmed(runtime)
    token = result.begin(ctx, A.SET_ENTRY_EXIT_DELAYS, VALUES)
    assert result._timer is clock.handles[0]
    result.fail(token)
    assert result.view()["resources"][0]["settings"]["exit_time_total"]["state"] == "unconfirmed"
    clock.now = 10
    confirmed(runtime)
    clock.handles[0].cancel.assert_called_once()
    assert len(clock.handles) == 2


def test_reading_at_expiry_coalesces_notifications_and_close_cancels_them(runtime):
    result, clock, _, _, _ = runtime
    confirmed(runtime)
    clock.now = 300
    assert result.view()["read"]["state"] == "stale"
    result.view()
    assert len(clock.immediates) == 1
    result.close()
    clock.immediates[0].cancel.assert_called_once()
    assert result._pending_notify is None
    result.close()


@pytest.mark.parametrize("close", [True, False])
def test_close_and_closing_stop_timers_updates_and_new_operations(runtime, close):
    result, clock, scope, notify, ctx = runtime
    token = confirmed(runtime)
    if close:
        result.close()
    else:
        scope.closing = True
        result.view()
    clock.handles[0].cancel.assert_called_once()
    notify.reset_mock()
    with pytest.raises(ManagementError):
        result.begin(ctx, A.GET_ENTRY_EXIT_DELAYS, {})
    result.fail(token)
    result._notify_after_read()
    result._expire()
    assert result.view()["resources"] == [] and result._timer is None
    notify.assert_not_called()


def test_close_cancels_an_active_timer(runtime):
    result, clock, _, _, _ = runtime
    confirmed(runtime)
    result.close()
    clock.handles[0].cancel.assert_called_once()


def test_listener_failure_has_a_fixed_sanitized_log(runtime, caplog):
    result, _, _, notify, _ = runtime
    notify.side_effect = RuntimeError("PRIVATE")
    confirmed(runtime)
    result.notify()
    assert "PRIVATE" not in caplog.text and "Could not publish panel" in caplog.text
