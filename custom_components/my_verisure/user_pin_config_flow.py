"""Private user/PIN presentation with entry-owned expiry and explicit review.

Generated with ha-integration@aurora-smart-home v1.1.0
https://github.com/tonylofgren/aurora-smart-home
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable, Mapping
import json
import re
from typing import Any, TYPE_CHECKING

from homeassistant.config_entries import ConfigEntryState, ConfigFlowResult
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.selector import SelectOptionDict, SelectSelector, SelectSelectorConfig, SelectSelectorMode, TextSelector, TextSelectorConfig, TextSelectorType
import probatio

from .core.application.exceptions import MyVerisureServiceBlockedError
from .core.application.legacy_user_pin import LegacyUserPinSnapshot
from .core.application.management import ManagementError
from .core.application.protected_user_pin import PinSnapshot
from .core.application.user_pin import derive_user_pin_duress
from .core.application.user_pin_dialogue import UserPinDialogue

if TYPE_CHECKING:
    from .coordinator import MyVerisureDataUpdateCoordinator


# The pending owner decision concerns unreadable-value confirmation. Do not
# expose a change surface merely because its transport has synthetic acceptance.
PIN_CHANGE_CONFIRMATION_APPROVED = False


def _literal(value: object) -> str:
    quoted = json.dumps(value, ensure_ascii=False, separators=(",", ":"))
    return "".join("\\" + ch if ch in r"\`*_{}[]()#+-.!<>|~:/" else ch for ch in quoted)


class UserPinConfigFlow:
    """One private roster/selection, with a separately gated prepared edit flow."""

    def __init__(self, hass: HomeAssistant, coordinator: MyVerisureDataUpdateCoordinator,
                 show_form: Callable[..., ConfigFlowResult], abort: Callable[..., ConfigFlowResult],
                 on_expired: Callable[[], None], changes_enabled: Callable[[], bool]) -> None:
        self._hass, self._coordinator = hass, coordinator
        self._show_form, self._abort, self._on_expired = show_form, abort, on_expired
        self._changes_enabled = changes_enabled
        self._dialogue: UserPinDialogue | None = None
        self._timer: asyncio.TimerHandle | None = None
        self._close_handle: asyncio.Handle | None = None
        self._ended = self._busy = False
        self._selected: PinSnapshot | None = None
        self._review: dict[str, str] | None = None
        self._page = "select"

        @callback
        def changed() -> None:
            if coordinator.config_entry.state is not ConfigEntryState.LOADED and self._close_handle is None:
                self._close_handle = self._hass.loop.call_soon(self._expire)
        self._unsubscribe: Callable[[], None] | None = coordinator.config_entry.async_on_state_change(changed)

        @callback
        def updated() -> None:
            if self._dialogue is None:
                return
            try:
                coordinator.require_user_pin_scope(self._dialogue.scope)
            except ManagementError:
                if self._close_handle is None:
                    self._close_handle = self._hass.loop.call_soon(self._expire)
        self._unsubscribe_update: Callable[[], None] | None = coordinator.async_add_listener(updated)

    @callback
    def close(self) -> None:
        self._ended = True
        self._selected = self._review = None
        if self._dialogue is not None:
            self._dialogue.close()
            self._coordinator.release_user_pin_scope(self._dialogue.scope)
            self._dialogue = None
        if self._timer is not None:
            self._timer.cancel()
            self._timer = None
        if self._close_handle is not None:
            self._close_handle.cancel()
            self._close_handle = None
        if self._unsubscribe is not None:
            self._unsubscribe()
            self._unsubscribe = None
        if self._unsubscribe_update is not None:
            self._unsubscribe_update()
            self._unsubscribe_update = None

    @callback
    def _expire(self) -> None:
        self._close_handle = None
        self.close()
        self._on_expired()

    def _end(self, reason: str) -> ConfigFlowResult:
        self.close()
        return self._abort(reason=reason)

    def _target(self):
        assert self._selected is not None
        return self._selected.target if isinstance(self._selected, LegacyUserPinSnapshot) else self._selected

    def _render(self, errors: dict[str, str] | None = None) -> ConfigFlowResult:
        d = self._dialogue
        if d is None:
            return self._end("user_pin_expired")
        schema: dict[Any, Any] = {}
        placeholders: dict[str, str] = {}
        if d.state == "view":
            step = "user_pin_" + self._page
            if self._page == "select":
                assert d.collection is not None
                if not d.collection.users:
                    return self._end("user_pin_empty")
                options: list[SelectOptionDict] = []
                for index, user in enumerate(d.collection.users):
                    target = user.target if isinstance(user, LegacyUserPinSnapshot) else user
                    # The ordinal keeps duplicate/empty labels unambiguous. Only
                    # its local index, never a provider identity, enters form data.
                    label = f"{index + 1} · {json.dumps(target.alias, ensure_ascii=False)}"
                    options.append({"value": str(index), "label": label})
                schema = {probatio.Required("user_ref"): SelectSelector(SelectSelectorConfig(options=options, mode=SelectSelectorMode.DROPDOWN))}
            elif self._page == "view":
                target = self._target()
                placeholders = {"alias": _literal(target.alias), "role": _literal(target.role),
                    "has_pin": _literal(target.has_pin), "app_access": _literal(target.app_access),
                    "assignments": _literal(target.assignment_count)}
            elif self._page == "edit":
                schema = {probatio.Required(field): TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD))
                          for field in ("pin_value", "pin_repeat")}
            else:
                assert self._review is not None
                placeholders = {"alias": _literal(self._target().alias),
                                "duress": _literal(derive_user_pin_duress(self._review["pin"]))}
                schema = {probatio.Required("pin_confirm", default=False): bool}
        elif d.state in ("phone", "code"):
            assert d.pending is not None and d.verification is not None
            if d.state == "phone":
                step = f"user_pin_{d.pending.phase}_phone"
                options = [{"value": value, "label": label} for value, label in d.verification.choices.items()]
                schema = {probatio.Required("phone_id"): SelectSelector(SelectSelectorConfig(options=options, mode=SelectSelectorMode.DROPDOWN))}
            else:
                step = "user_pin_write_resume" if d.previous_write_sms else f"user_pin_{d.pending.phase}_verify"
                schema = {probatio.Required("otp_code"): TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD))}
        elif d.state == "operation_confirmed":
            return self._end("user_pin_operation_confirmed")
        else:
            return self._end("user_pin_unconfirmed")
        return self._show_form(step_id=step, data_schema=probatio.Schema(schema), description_placeholders=placeholders, errors=errors or {})

    async def _run(self, command: str, value: object = None) -> ConfigFlowResult:
        d = self._dialogue
        assert d is not None
        self._busy = True
        try:
            await self._coordinator.async_user_pin_dialogue(d, command, value)
            if self._ended:
                return self._end("user_pin_expired")
            self._coordinator.require_user_pin_scope(d.scope)
        except MyVerisureServiceBlockedError:
            return self._end("user_pin_paused_after_write" if d.accepted else "user_pin_paused")
        except asyncio.CancelledError:
            self.close()
            raise
        except Exception:
            reason = ("user_pin_expired" if self._ended else "user_pin_conflict" if d.reason == "conflict"
                      else "user_pin_readback_unconfirmed" if d.operation_completed
                      else "user_pin_operation_unconfirmed" if d.accepted else "user_pin_unconfirmed")
            return self._end(reason)
        finally:
            value = None
            self._busy = False
        return self._render()

    async def async_step(self, coordinator: MyVerisureDataUpdateCoordinator, command: str,
                         user_input: Mapping[str, Any] | None, *, mode: str | None = None) -> ConfigFlowResult:
        if self._busy:
            raise ManagementError("Another private user PIN step is already in progress")
        if self._ended or coordinator is not self._coordinator:
            return self._end("user_pin_expired")
        try:
            if self._dialogue is None:
                if user_input is not None or mode not in ("read", "change"):
                    return self._end("user_pin_expired")
                if mode == "change" and self._changes_enabled() is not True:
                    return self._end("user_pin_changes_unavailable")
                self._dialogue = UserPinDialogue(coordinator.open_user_pin_scope(), mode)
                self._timer = self._hass.loop.call_at(self._dialogue.scope.deadline, self._expire)
                return await self._run("read")
            coordinator.require_user_pin_scope(self._dialogue.scope)
            if self._dialogue.mode == "change" and self._changes_enabled() is not True:
                return self._end("user_pin_changes_unavailable")
        except Exception:
            return self._end("user_pin_expired")
        d = self._dialogue
        expected = {"select": "view", "view": "view", "edit": "view", "review": "view", "send": "phone", "verify": "code"}.get(command)
        if d.state != expected or command in ("select", "view", "edit", "review") and self._page != command:
            return self._end("user_pin_expired")
        if user_input is None:
            return self._render()
        if command == "view":
            return self._end("user_pin_closed" if user_input == {} else "user_pin_expired")
        try:
            if not isinstance(user_input, Mapping):
                raise ManagementError("Invalid private form")
            if command == "select":
                if set(user_input) != {"user_ref"} or not isinstance(user_input["user_ref"], str) or re.fullmatch(r"(?:0|[1-9][0-9]{0,2})", user_input["user_ref"]) is None:
                    raise ManagementError("Invalid private form")
                assert d.collection is not None
                index = int(user_input["user_ref"])
                if index >= len(d.collection.users):
                    raise ManagementError("Invalid private form")
                selected = d.collection.users[index]
                if d.mode == "change" and not selected.editable:
                    raise ManagementError("Invalid private form")
                self._selected = selected
                self._page = "edit" if d.mode == "change" else "view"
                return self._render()
            if command == "edit":
                if set(user_input) != {"pin_value", "pin_repeat"} or user_input["pin_value"] != user_input["pin_repeat"]:
                    raise ManagementError("Invalid private form")
                derive_user_pin_duress(user_input["pin_value"])
                self._review = {"user": self._target().user_id, "pin": user_input["pin_value"]}
                self._page = "review"
                return self._render()
            if command == "review":
                if set(user_input) != {"pin_confirm"}:
                    raise ManagementError("Invalid private form")
                if user_input["pin_confirm"] is not True:
                    return self._render({"pin_confirm": "user_pin_confirm_required"})
                value: object = self._review
                self._review = self._selected = None
                command = "change"
            elif command == "send":
                if set(user_input) != {"phone_id"} or d.verification is None or user_input["phone_id"] not in d.verification.choices:
                    raise ManagementError("Invalid private form")
                value = user_input["phone_id"]
            else:
                if set(user_input) != {"otp_code"} or not isinstance(user_input["otp_code"], str) or re.fullmatch(r"[0-9]{6,8}", user_input["otp_code"]) is None:
                    raise ManagementError("Invalid private form")
                value = user_input["otp_code"]
        except (ManagementError, TypeError):
            return self._render({"base": "user_pin_input_invalid"})
        return await self._run(command, value)
