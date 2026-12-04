"""Entry-owned Home Status observation and a single local expiry timer.

Generated with ha-integration@aurora-smart-home v1.1.0
https://github.com/tonylofgren/aurora-smart-home
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable
import logging
from typing import Any

from homeassistant.core import HomeAssistant, callback
from homeassistant.util import dt as dt_util

from .core.application.contact_states import ContactReadScope, validate_contact_states
from .core.application.management import ManagementError

_LOGGER = logging.getLogger(__name__)
_EXPIRES = 300


class ContactResults:
    """Keep the contact snapshot volatile and current for the original scope."""

    def __init__(
        self, hass: HomeAssistant, scope: Callable[[], ContactReadScope | None], notify: Callable[[], None],
    ) -> None:
        self._hass, self._scope, self._notify = hass, scope, notify
        self._current: ContactReadScope | None = None
        self._timer: asyncio.TimerHandle | None = None
        self._status = "unknown"
        self._observed_at: float | None = None
        self._contacts: dict[str, dict[str, Any]] = {}
        self._closed = False

    def _reset(self, status: str) -> None:
        if self._timer is not None:
            self._timer.cancel()
            self._timer = None
        self._status, self._observed_at = status, None
        self._contacts.clear()

    def _synchronize(self) -> ContactReadScope | None:
        scope = None if self._closed else self._scope()
        if scope != self._current:
            self._current = scope
            self._reset("unknown")
        return scope

    def begin(self) -> ContactReadScope:
        scope = self._synchronize()
        if scope is None or self._status == "pending":
            raise ManagementError("Current contact status is unavailable")
        self._reset("pending")
        self._publish()
        return scope

    def confirm(self, scope: ContactReadScope, result: object) -> float:
        if self._synchronize() != scope or self._status != "pending":
            raise ManagementError("Contact status no longer matches the current installation")
        self._contacts = validate_contact_states(result, scope)
        received = self._observed_at = dt_util.utcnow().timestamp()
        self._status = "confirmed"
        self._timer = self._hass.loop.call_later(_EXPIRES, self._expire)
        self._publish()
        return received

    def fail(self, scope: ContactReadScope) -> None:
        if self._synchronize() == scope and self._status == "pending":
            self._reset("unconfirmed")
            self._publish()

    def view(self) -> dict[str, Any]:
        scope = self._synchronize()
        targets = scope.targets if scope is not None else ()
        contacts = {
            target.reference: dict(self._contacts.get(target.reference, {"open": None, "reported_at": None}))
            for target in targets
        }
        return {"state": self._status, "observed_at": self._observed_at, "contacts": contacts}

    @callback
    def _expire(self) -> None:
        self._timer = None
        self._reset("stale")
        self._publish()

    def _publish(self) -> None:
        try:
            self._notify()
        except Exception:
            _LOGGER.error("Could not publish contact observations")

    def close(self) -> None:
        self._closed = True
        self._synchronize()
