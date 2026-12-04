"""Local routine expiry and scope lifecycle without provider access.

Generated with ha-integration@aurora-smart-home v1.1.0
https://github.com/tonylofgren/aurora-smart-home
"""

from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from custom_components.my_verisure.core.application.management import ManagementAction as A, ManagementContext, ManagementError
from custom_components.my_verisure.routine_settings_results import RoutineSettingsResults
from custom_components.my_verisure.tests.test_panel_settings_results import Clock


@pytest.fixture
def runtime():
    clock = Clock(); ctx = ManagementContext("synthetic", "SDVFAST", "permissions", {"60": {}, "62": {}})
    scope = SimpleNamespace(context=ctx, session="session", closing=False); notify = Mock()
    result = RoutineSettingsResults(SimpleNamespace(loop=clock), lambda: (scope.context, scope.session), notify, lambda: scope.closing)
    return result, clock, scope, notify, ctx


def confirmed(runtime):
    result, _, _, _, ctx = runtime
    token = result.begin(ctx, A.LIST_ROUTINES, {})
    assert result.confirm(token, {"items": [], "legal": True, "notify_only_failures": False})
    return token


def test_one_local_timer_expires_without_a_remote_request(runtime):
    result, clock, _, notify, _ = runtime
    assert result.view()["notification_preference"]["value"] is None and not clock.handles
    confirmed(runtime); handle = clock.handles[0]
    assert result.view()["notification_preference"]["value"] is False
    assert len(clock.handles) == 1 and handle.when() == 300
    clock.now = 300; handle.callback()
    assert result.view()["sources"]["legacy"]["state"] == "stale"
    assert result._timer is None and notify.call_count == 2


def test_changed_scope_discards_late_replies_and_defers_only_one_notification(runtime):
    result, clock, scope, notify, ctx = runtime
    confirmed(runtime)
    token = result.begin(ctx, A.LIST_ROUTINES, {})
    scope.session = "other"
    assert not result.confirm(token, {"items": []})
    assert result.view()["sources"]["legacy"]["last_confirmed"] is None
    scope.context = None
    assert result.view()["sources"] == {}
    result.view()
    assert len(clock.immediates) == 1
    clock.immediates[0].callback()
    assert result._pending_notify is None
    with pytest.raises(ManagementError):
        result.begin(ctx, A.LIST_ROUTINES, {})
    result.fail(token)


def test_failed_operation_consumes_authority_and_a_later_read_recovers(runtime):
    result, clock, _, _, ctx = runtime
    confirmed(runtime)
    token = result.begin(ctx, A.SET_ROUTINE_NOTIFICATIONS, {"only_failures": True, "expected": False})
    result.fail(token)
    assert result.view()["notification_preference"]["state"] == "unconfirmed"
    clock.now = 10
    confirmed(runtime)
    assert result.view()["notification_preference"]["state"] == "confirmed"
    assert any(handle.cancel.called for handle in clock.handles)


@pytest.mark.parametrize("close", [True, False])
def test_closing_releases_timers_notifications_and_authority(runtime, close):
    result, clock, scope, notify, ctx = runtime
    confirmed(runtime)
    clock.now = 300; result.view(); result.view()
    if close:
        result.close()
    else:
        scope.closing = True
        result.view()
    if close:
        assert clock.immediates[0].cancel.called
    notify.reset_mock()
    with pytest.raises(ManagementError):
        result.begin(ctx, A.LIST_ROUTINES, {})
    result._notify_after_read(); result._expire(); result.close(); result.close()
    assert result.view()["sources"] == {} and result._timer is None
    notify.assert_not_called()


def test_close_with_active_timer_and_fixed_listener_error(runtime, caplog):
    result, clock, _, notify, _ = runtime
    confirmed(runtime)
    notify.side_effect = RuntimeError("PRIVATE")
    result.notify()
    assert "PRIVATE" not in caplog.text and "routine" in caplog.text
    result.close()
    assert clock.handles[0].cancel.called
