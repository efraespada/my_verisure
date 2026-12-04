"""Entry-owned private history observations and local expiry, without provider polling.

Generated with ha-integration@aurora-smart-home v1.1.0
https://github.com/tonylofgren/aurora-smart-home
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable, Mapping
from dataclasses import dataclass
import logging
from typing import Any

from homeassistant.core import HomeAssistant, callback
from homeassistant.util import dt as dt_util

from .core.application.activity_photos import ActivityPhotoOrigin, ActivityPhotoSelection
from .core.application.management import ManagementAction, ManagementContext, ManagementError
from .core.application.inbox_read_state import InboxReadDialogue, InboxReadRequest, InboxSelection
from .core.application.private_history import ActivityPage, InboxPage
from .core.application.private_history_state import HistoryIntent, PrivateHistoryState

_LOGGER = logging.getLogger(__name__)


@dataclass(repr=False)
class InboxReview:
    """Entry-owned handles expose only the reviewed title and read state."""

    selection: InboxSelection
    request: InboxReadRequest
    title: str
    occurred_at: str
    dialogue: InboxReadDialogue | None = None
    abort_flow: Callable[[], None] | None = None

    def close(self) -> None:
        if self.dialogue is not None:
            self.dialogue.close()
            self.dialogue = None


class PrivateHistoryResults:
    """One local timer; never store the raw session returned by the scope port."""

    def __init__(self, hass: HomeAssistant, scope: Callable[[], tuple[ManagementContext | None, object]], notify: Callable[[], None], closing: Callable[[], bool]) -> None:
        self._hass, self._scope, self._notify, self._closing = hass, scope, notify, closing
        self._state = PrivateHistoryState()
        self._timer: asyncio.TimerHandle | None = None
        self._pending_notify: asyncio.Handle | None = None
        self._closed = False

    def _synchronize(self) -> tuple[ManagementContext | None, object]:
        scope = (None, None) if self._closed or self._closing() else self._scope()
        self._state.synchronize(*scope)
        return scope

    def begin(self, context: ManagementContext, action: ManagementAction, desired: Mapping[str, Any]) -> HistoryIntent:
        try:
            current, session = self._synchronize()
            if current != context:
                raise ManagementError("Private history scope is unavailable")
            return self._state.begin(context, session, action, desired, now=self._hass.loop.time())
        finally:
            self._schedule()
            self.notify()

    def confirm(self, token: HistoryIntent, result: Mapping[str, Any]) -> dict[str, Any] | None:
        self._synchronize()
        confirmed = self._state.confirm(token, result, now=self._hass.loop.time(), observed_at=dt_util.utcnow().timestamp())
        self._schedule()
        return confirmed

    def fail(self, token: HistoryIntent) -> None:
        self._synchronize()
        self._state.fail(token)
        self._schedule()
        self.notify()

    def inbox_message(self, selection: InboxSelection) -> tuple[InboxPage, dict[str, Any]]:
        self._synchronize()
        try:
            return self._state.inbox_message(selection, now=self._hass.loop.time())
        finally:
            self._schedule()

    def activity_photo(self, selection: ActivityPhotoSelection) -> ActivityPhotoOrigin:
        self._synchronize()
        try:
            return self._state.activity_photo(selection, now=self._hass.loop.time())
        finally:
            self._schedule()

    def activity_export(self, instance: str, receipt: int) -> ActivityPage:
        self._synchronize()
        try:
            return self._state.activity_export(instance, receipt, now=self._hass.loop.time())
        finally:
            self._schedule()

    def finish_inbox_change(self, request: InboxReadRequest, result: Mapping[str, Any] | None) -> None:
        context, session = self._synchronize()
        if context is None:
            return
        try:
            request.scope.require_context(context, session)
        except ManagementError:
            return
        page = request.page
        self._state.invalidate_inbox_change(page.category)
        if result is not None:
            try:
                token = self._state.begin(
                    context, session, ManagementAction.LIST_INBOX, {"category": page.category, "page": page.page},
                    now=self._hass.loop.time(),
                )
                self.confirm(token, result)
            except ManagementError:
                pass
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
            _LOGGER.error("Could not publish private history observations")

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
