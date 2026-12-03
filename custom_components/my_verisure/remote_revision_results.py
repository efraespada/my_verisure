"""Volatile native and panel observations of the last remote inspection."""

import asyncio
from collections.abc import Callable
from datetime import date
import logging
from typing import Any
from uuid import uuid4

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import device_registry as dr
from homeassistant.util import dt as dt_util

from .core.application.management import ManagementError
from .core.application.remote_revision import RemoteRevisionScope, report_date_is_recent, revision_date, validate_revision_result
from .core.const import DOMAIN

_LOGGER = logging.getLogger(__name__)


@callback
def remote_revision_device_enabled(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    device = dr.async_get(hass).async_get_device_by_identifier((DOMAIN, entry.entry_id), entry.entry_id)
    return device is not None and not device.disabled


class RemoteRevisionResults:
    """Keep the original scope and one local expiry without polling Verisure."""

    def __init__(
        self, hass: HomeAssistant, scope: Callable[[], RemoteRevisionScope | None], notify: Callable[[], None],
    ) -> None:
        self._hass, self._scope, self._notify = hass, scope, notify
        self._current: RemoteRevisionScope | None = None
        self._pending: RemoteRevisionScope | None = None
        self._timer: asyncio.TimerHandle | None = None
        self._state = "unknown"
        self._date: str | None = None
        self._received: float | None = None
        self._report_read: tuple[date, str] | None = None
        self._closed = False

    def _reset(self, state: str) -> None:
        if self._timer is not None:
            self._timer.cancel()
            self._timer = None
        self._state, self._pending, self._date, self._received = state, None, None, None
        self._report_read = None

    def _synchronize(self) -> RemoteRevisionScope | None:
        scope = None if self._closed else self._scope()
        if scope != self._current:
            self._current = scope
            self._reset("unknown")
        return scope

    def begin(self) -> RemoteRevisionScope:
        scope = self._synchronize()
        if scope is None or self._pending is not None:
            raise ManagementError("Current remote inspection date is unavailable")
        self._reset("pending")
        self._pending = scope
        self._publish()
        return scope

    def confirm(self, scope: RemoteRevisionScope, result: object) -> float:
        if self._synchronize() != scope or self._pending is not scope:
            raise ManagementError("Remote inspection date no longer matches the current installation")
        self._date = validate_revision_result(result)
        observed = revision_date(self._date)
        self._report_read = (observed, uuid4().hex) if observed is not None else None
        received = self._received = dt_util.utcnow().timestamp()
        self._state, self._pending = "confirmed", None
        self._timer = self._hass.loop.call_later(300, self._expire)
        self._publish()
        return received

    def fail(self, scope: RemoteRevisionScope) -> None:
        self._synchronize()
        if self._pending is scope:
            self._reset("unconfirmed")
            self._publish()

    def view(self) -> dict[str, Any]:
        if self._synchronize() is None:
            return {}
        return {"state": self._state, "date": self._date, "observed_at": self._received}

    def report(self) -> tuple[RemoteRevisionScope, date, str] | None:
        scope = self._synchronize()
        if scope is None or self._timer is None or self._timer.when() <= self._hass.loop.time() or self._report_read is None:
            return None
        observed, reference = self._report_read
        if not report_date_is_recent(observed, dt_util.now().date()):
            return None
        return scope, observed, reference

    @callback
    def _expire(self) -> None:
        self._timer = None
        self._reset("stale")
        self._publish()

    def _publish(self) -> None:
        try:
            self._notify()
        except Exception:
            _LOGGER.error("Could not publish the remote inspection observation")

    def close(self) -> None:
        self._closed = True
        self._synchronize()
