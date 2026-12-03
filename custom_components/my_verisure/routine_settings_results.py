"""Entry-owned routine observations and local expiry, without provider polling.

Generated with ha-integration@aurora-smart-home v1.1.0
https://github.com/tonylofgren/aurora-smart-home
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable, Mapping
import logging
from typing import Any

from homeassistant.core import HomeAssistant, callback
from homeassistant.util import dt as dt_util

from .core.application.management import ManagementAction, ManagementContext, ManagementError
from .core.application.routine_settings_state import RoutineIntent, RoutineSettingsState

_LOGGER = logging.getLogger(__name__)


class RoutineSettingsResults:
    """One local timer; never store the raw session returned by the scope port."""

    def __init__(self, hass: HomeAssistant, scope: Callable[[], tuple[ManagementContext | None, object]], notify: Callable[[], None], closing: Callable[[], bool]) -> None:
        self._hass, self._scope, self._notify, self._closing = hass, scope, notify, closing
        self._state = RoutineSettingsState()
        self._timer: asyncio.TimerHandle | None = None
        self._pending_notify: asyncio.Handle | None = None
        self._closed = False

    def _synchronize(self) -> tuple[ManagementContext | None, object]:
        scope = (None, None) if self._closed or self._closing() else self._scope()
        self._state.synchronize(*scope)
        return scope

    def begin(self, context: ManagementContext, action: ManagementAction, desired: Mapping[str, Any]) -> RoutineIntent:
        try:
            current, session = self._synchronize()
            if current != context:
                raise ManagementError("Routine management scope is unavailable")
            today = dt_util.now().date() if action in (ManagementAction.CREATE_REMINDER, ManagementAction.CREATE_PROGRAM) else None
            return self._state.begin(context, session, action, desired, now=self._hass.loop.time(), today=today)
        finally:
            self._schedule()
            self.notify()

    def confirm(self, token: RoutineIntent, result: Mapping[str, Any]) -> bool:
        self._synchronize()
        confirmed = self._state.confirm(token, result, now=self._hass.loop.time(), observed_at=dt_util.utcnow().timestamp())
        self._schedule()
        return confirmed

    def fail(self, token: RoutineIntent) -> None:
        self._synchronize()
        self._state.fail(token)
        self._schedule()
        self.notify()

    def view(self) -> dict[str, Any]:
        before = self._state.revision
        scope = self._synchronize()
        result = self._state.view(*scope, now=self._hass.loop.time())
        self._schedule()
        if before != self._state.revision and self._pending_notify is None and not self._closed and not self._closing():
            self._pending_notify = self._hass.loop.call_soon(self._notify_after_read)
        return result

    @callback
    def _notify_after_read(self) -> None:
        self._pending_notify = None
        self.notify()

    @callback
    def notify(self) -> None:
        if self._closed or self._closing():
            return
        try:
            self._notify()
        except Exception:
            _LOGGER.error("Could not publish routine observations")

    def _schedule(self) -> None:
        deadline = None if self._closed or self._closing() else self._state.next_expiry()
        if self._timer is not None:
            if self._timer.when() == deadline:
                return
            self._timer.cancel()
            self._timer = None
        if deadline is not None:
            self._timer = self._hass.loop.call_at(deadline, self._expire)

    @callback
    def _expire(self) -> None:
        self._timer = None
        self._synchronize()
        self._state.expire(now=self._hass.loop.time())
        self._schedule()
        self.notify()

    def close(self) -> None:
        self._closed = True
        if self._pending_notify is not None:
            self._pending_notify.cancel()
            self._pending_notify = None
        if self._timer is not None:
            self._timer.cancel()
            self._timer = None
        self._state.clear()
