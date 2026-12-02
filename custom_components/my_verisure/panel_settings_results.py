"""Entry-owned panel settings and local observation expiry notifications.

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
from .core.application.panel_settings_state import PanelSettingsIntent, PanelSettingsState

_LOGGER = logging.getLogger(__name__)


class PanelSettingsResults:
    """Share observations without a provider poll, storage or optimistic updates."""

    def __init__(self, hass: HomeAssistant, scope: Callable[[], tuple[object, object, object]], notify: Callable[[], None], closing: Callable[[], bool]) -> None:
        self._hass = hass
        self._scope = scope
        self._notify = notify
        self._closing = closing
        self._state = PanelSettingsState()
        self._timer: asyncio.TimerHandle | None = None
        self._pending_notify: asyncio.Handle | None = None
        self._closed = False

    def _synchronize(self) -> tuple[object, object, object]:
        scope = (None, None, None) if self._closed or self._closing() else self._scope()
        self._state.synchronize(*scope)
        return scope

    def begin(self, context: ManagementContext, action: ManagementAction, desired: Mapping[str, Any]) -> PanelSettingsIntent:
        try:
            scope = self._synchronize()
            if scope[:2] != (context.installation_id, context.panel):
                raise ManagementError("Panel settings scope is unavailable")
            return self._state.begin(context, scope[2], action, desired)
        finally:
            self._schedule()
            self.notify()

    def confirm(self, intent: PanelSettingsIntent, result: Mapping[str, Any]) -> bool:
        self._synchronize()
        confirmed = self._state.confirm(intent, result, now=self._hass.loop.time(), observed_at=dt_util.utcnow().timestamp())
        self._schedule()
        return confirmed

    def fail(self, intent: PanelSettingsIntent) -> None:
        self._synchronize()
        self._state.fail(intent)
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
            _LOGGER.error("Could not publish panel settings observations")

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
