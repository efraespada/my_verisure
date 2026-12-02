"""Entry-owned device observation lifetime and local expiry notifications.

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

from .core.application.device_management_state import DeviceIntent, DeviceManagementState
from .core.application.management import ManagementAction

_LOGGER = logging.getLogger(__name__)


class ManagementResults:
    """Use one local timer, with no background provider reads or persistence."""

    def __init__(self, hass: HomeAssistant, session: Callable[[], str | None], notify: Callable[[], None], closing: Callable[[], bool]) -> None:
        self._hass = hass
        self._session = session
        self._notify = notify
        self._closing = closing
        self._state = DeviceManagementState()
        self._timer: asyncio.TimerHandle | None = None
        self._pending_notify: asyncio.Handle | None = None

    def begin(self, reference: str, action: ManagementAction, desired: Mapping[str, Any]) -> DeviceIntent:
        try:
            return self._state.begin(reference, action, desired, self._session())
        finally:
            self._schedule()
            self.notify()

    def confirm(self, intent: DeviceIntent, result: Mapping[str, Any]) -> bool:
        self._state.synchronize(self._session())
        confirmed = self._state.confirm(intent, result, now=self._hass.loop.time(), observed_at=dt_util.utcnow().timestamp())
        self._schedule()
        return confirmed

    def fail(self, intent: DeviceIntent) -> None:
        self._state.fail(intent)
        self._schedule()
        self.notify()

    def view(self, reference: str) -> dict[str, Any]:
        before = self._state.revision
        result = self._state.view(reference, self._session(), now=self._hass.loop.time())
        self._schedule()
        if before != self._state.revision and self._pending_notify is None and not self._closing():
            self._pending_notify = self._hass.loop.call_soon(self._notify_after_read)
        return result

    @callback
    def _notify_after_read(self) -> None:
        self._pending_notify = None
        self.notify()

    def reconcile(self, snapshot: Mapping[str, Any], entry_id: str, installation_id: str) -> None:
        self._state.reconcile_aliases(snapshot, entry_id, installation_id, self._session(), observed_at=dt_util.utcnow().timestamp())
        self._schedule()

    @callback
    def notify(self) -> None:
        if self._closing():
            return
        try:
            self._notify()
        except Exception:
            _LOGGER.error("Could not publish device management observations")

    def _schedule(self) -> None:
        deadline = None if self._closing() else self._state.next_expiry()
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
        self._state.expire(now=self._hass.loop.time())
        self._schedule()
        self.notify()

    def close(self) -> None:
        if self._pending_notify is not None:
            self._pending_notify.cancel()
            self._pending_notify = None
        if self._timer is not None:
            self._timer.cancel()
            self._timer = None
        self._state.clear()
