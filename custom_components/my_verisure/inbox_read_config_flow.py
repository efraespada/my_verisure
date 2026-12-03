"""Private administrator confirmation of one inbox message's read state.

Generated with ha-integration@aurora-smart-home v1.1.0
https://github.com/tonylofgren/aurora-smart-home
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from time import monotonic
from typing import Any, TYPE_CHECKING

from homeassistant.auth import EVENT_USER_REMOVED
from homeassistant.auth.models import User
from homeassistant.config_entries import ConfigFlowResult
from homeassistant.core import Event, callback
from homeassistant.helpers import selector
import probatio

from .core.application.exceptions import MyVerisureError, MyVerisureServiceBlockedError
from .core.application.inbox_read_state import InboxSelection
from .core.application.management import ManagementError
from .core.application.management_access import ManagementVerificationRequired
from .core.application.otp_code_policy import is_valid_otp_code
from .history_management_entities import inbox_installation_available
from .private_history_results import InboxReview

if TYPE_CHECKING:
    from .coordinator import MyVerisureDataUpdateCoordinator

_READ = "inbox_mark_read"
_UNREAD = "inbox_mark_unread"
_PHONE = "inbox_read_phone"
_VERIFY = "inbox_read_verify"
_MARKDOWN = str.maketrans({character: "\\" + character for character in r"\`*_{}[]()#+-.!<>|~:/"})


class InboxReadConfigFlow:
    """Keep the original receipt and SMS ownership outside configuration data."""

    def __init__(
        self, coordinator: MyVerisureDataUpdateCoordinator, user: User, selection: InboxSelection,
        show_form: Callable[..., ConfigFlowResult], abort: Callable[..., ConfigFlowResult], expire: Callable[[], None],
    ) -> None:
        self._coordinator, self._user, self._selection = coordinator, user, selection
        self._show_form, self._abort, self._expire = show_form, abort, expire
        self._review: InboxReview | None = None
        self._step = ""
        self._phones: dict[str, str] = {}
        self._timer: asyncio.TimerHandle | None = None
        self._stop_user_listener: Callable[[], None] | None = None
        self._busy = False

    def _guard_user(self) -> None:
        if not self._user.is_active or not self._user.is_admin or not inbox_installation_available(self._coordinator):
            raise ManagementError("The private inbox is unavailable")

    def start(self) -> ConfigFlowResult:
        try:
            self._guard_user()
            review = self._review = self._coordinator.open_inbox_review(self._selection)
        except ManagementError:
            return self._end("inbox_read_unavailable")
        review.abort_flow = self._expire
        self._step = _UNREAD if review.request.desired_unread else _READ
        remaining = max(0, review.request.scope.deadline - monotonic())
        self._timer = self._coordinator.hass.loop.call_later(remaining, self._expire)
        self._stop_user_listener = self._coordinator.hass.bus.async_listen(EVENT_USER_REMOVED, self._user_removed)
        return self._render(review)

    @callback
    def _user_removed(self, event: Event) -> None:
        if event.data.get("user_id") == self._user.id:
            self.close()
            self._expire()

    def close(self) -> None:
        if self._timer is not None:
            self._timer.cancel()
            self._timer = None
        if self._stop_user_listener is not None:
            self._stop_user_listener()
            self._stop_user_listener = None
        if self._review is not None:
            self._review.abort_flow = None
            self._coordinator.release_inbox_review(self._review)
            self._review = None
        self._phones.clear()

    def _end(self, reason: str) -> ConfigFlowResult:
        self.close()
        return self._abort(reason=reason)

    def _render(self, review: InboxReview, errors: dict[str, str] | None = None) -> ConfigFlowResult:
        fields: dict[Any, Any]
        placeholders: dict[str, str] = {}
        if self._step in (_READ, _UNREAD):
            fields = {probatio.Required("inbox_confirm", default=False): bool}
            placeholders = {"message": review.title, "date": review.occurred_at,
                            "message_markdown": review.title.translate(_MARKDOWN),
                            "date_markdown": review.occurred_at.translate(_MARKDOWN)}
        elif self._step == _PHONE:
            fields = {probatio.Required("phone_id"): selector.SelectSelector(selector.SelectSelectorConfig(
                options=[selector.SelectOptionDict(value=key, label=label) for key, label in self._phones.items()],
                mode=selector.SelectSelectorMode.DROPDOWN,
            ))}
        else:
            fields = {probatio.Required("otp_code"): selector.TextSelector(selector.TextSelectorConfig(
                type=selector.TextSelectorType.PASSWORD,
            ))}
        return self._show_form(step_id=self._step, data_schema=probatio.Schema(fields),
                               description_placeholders=placeholders, errors=errors)

    async def step(self, step: str, values: dict[str, Any] | None) -> ConfigFlowResult:
        review = self._review
        if review is None:
            return self._end("inbox_read_expired")
        try:
            self._guard_user()
            self._coordinator.require_inbox_review(review)
        except ManagementError:
            return self._end("inbox_read_unavailable")
        if self._busy:
            return self._render(review, {"base": "inbox_busy"})
        if step != self._step:
            return self._end("inbox_read_expired")
        self._busy = True
        try:
            if values is None:
                return self._render(review)
            if step in (_READ, _UNREAD):
                if values != {"inbox_confirm": True} or values["inbox_confirm"] is not True:
                    return self._render(review, {"inbox_confirm": "inbox_confirm_required"})
                result = await self._coordinator.async_inbox_read_step(review, "apply", self._guard_user)
                if result is None:
                    dialogue = review.dialogue
                    assert dialogue is not None
                    self._phones = dialogue.choices
                    self._step = _PHONE
                    return self._render(review)
            elif step == _PHONE:
                await self._coordinator.async_inbox_read_step(review, "send", self._guard_user, values.get("phone_id"))
                self._phones.clear()
                self._step = _VERIFY
                return self._render(review)
            else:
                if not is_valid_otp_code(values.get("otp_code")):
                    return self._render(review, {"otp_code": "otp_invalid"})
                result = await self._coordinator.async_inbox_read_step(review, "verify", self._guard_user, values["otp_code"])
            return self._end("inbox_read_saved" if result is not None and result.page is not None else "inbox_read_accepted")
        except ManagementVerificationRequired:
            return self._end("inbox_read_intervention")
        except MyVerisureServiceBlockedError:
            return self._end("inbox_read_paused")
        except MyVerisureError:
            return self._end("inbox_read_sms_unconfirmed" if step == _PHONE else "inbox_read_unconfirmed")
        finally:
            self._busy = False
