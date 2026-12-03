"""Private native codeword forms own their words, verification and expiring scope.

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

from .core.application.codewords_dialogue import CodewordsDialogue
from .core.application.exceptions import MyVerisureServiceBlockedError
from .core.application.management import ManagementError
from .core.application.protected_codewords import CodewordEdit

if TYPE_CHECKING:
    from .coordinator import MyVerisureDataUpdateCoordinator


def _private_word(value: str | None) -> str:
    if value is None:
        return "—"
    quoted = json.dumps(value, ensure_ascii=False)
    return "".join("\\" + ch if ch in r"\`*_{}[]()#+-.!<>|~:/" else ch for ch in quoted)


class CodewordsConfigFlow:
    """One private form; the entry's shared application runner owns provider I/O."""

    def __init__(self, hass: HomeAssistant, coordinator: MyVerisureDataUpdateCoordinator, show_form: Callable[..., ConfigFlowResult], abort: Callable[..., ConfigFlowResult], on_expired: Callable[[], None]) -> None:
        self._hass, self._coordinator = hass, coordinator
        self._show_form, self._abort, self._on_expired = show_form, abort, on_expired
        self._dialogue: CodewordsDialogue | None = None
        self._timer: asyncio.TimerHandle | None = None
        self._close_handle: asyncio.Handle | None = None
        self._ended = self._busy = False

        @callback
        def changed() -> None:
            if coordinator.config_entry.state is not ConfigEntryState.LOADED and self._close_handle is None:
                self._close_handle = self._hass.loop.call_soon(self._expire)
        self._unsubscribe: Callable[[], None] | None = coordinator.config_entry.async_on_state_change(changed)

    @callback
    def close(self) -> None:
        self._ended = True
        if self._dialogue is not None:
            self._dialogue.close()
            self._coordinator.release_codewords_scope(self._dialogue.scope)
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

    @callback
    def _expire(self) -> None:
        self._close_handle = None
        self.close()
        self._on_expired()

    def _end(self, reason: str) -> ConfigFlowResult:
        self.close()
        return self._abort(reason=reason)

    def _render(self, errors: dict[str, str] | None = None) -> ConfigFlowResult:
        dialogue = self._dialogue
        if dialogue is None:
            return self._end("codewords_expired")
        schema: dict[Any, Any] = {}
        placeholders: dict[str, str] = {}
        if dialogue.state == "view":
            if dialogue.mode == "read":
                assert dialogue.snapshot is not None
                step = "codewords_view"
                placeholders = {key: _private_word(word) for key, word in dialogue.snapshot.values().items()}
            else:
                step = "codewords_change"
                schema = {
                    probatio.Required("word_kind"): SelectSelector(SelectSelectorConfig(options=["securitas", "customer", "coercion"], translation_key="codeword_kind", mode=SelectSelectorMode.DROPDOWN)),
                    probatio.Required("word_value"): TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD)),
                    probatio.Required("word_repeat"): TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD)),
                    probatio.Required("word_confirm", default=False): bool,
                }
        elif dialogue.state in ("phone", "code"):
            assert dialogue.pending is not None and dialogue.verification is not None
            phase = dialogue.pending.phase
            if dialogue.state == "phone":
                step = f"codewords_{phase}_phone"
                options: list[SelectOptionDict] = [{"value": value, "label": label} for value, label in dialogue.verification.choices.items()]
                schema = {probatio.Required("phone_id"): SelectSelector(SelectSelectorConfig(options=options, mode=SelectSelectorMode.DROPDOWN))}
            else:
                step = "codewords_write_resume" if dialogue.previous_write_sms else f"codewords_{phase}_verify"
                schema = {probatio.Required("otp_code"): TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD))}
        elif dialogue.state == "confirmed":
            return self._end("codewords_verified")
        else:
            return self._end("codewords_unconfirmed")
        return self._show_form(step_id=step, data_schema=probatio.Schema(schema), description_placeholders=placeholders, errors=errors or {})

    async def _run(self, command: str, value: object = None) -> ConfigFlowResult:
        dialogue = self._dialogue
        assert dialogue is not None
        self._busy = True
        try:
            await self._coordinator.async_codewords_dialogue(dialogue, command, value)
            if self._ended:
                return self._end("codewords_expired")
            self._coordinator.require_codewords_scope(dialogue.scope)
        except MyVerisureServiceBlockedError:
            return self._end("codewords_paused_after_write" if dialogue.accepted else "codewords_paused")
        except asyncio.CancelledError:
            self.close()
            raise
        except Exception:
            reason = "codewords_expired" if self._ended else "codewords_conflict" if dialogue.reason == "conflict" else "codewords_readback_unconfirmed" if dialogue.accepted else "codewords_unconfirmed"
            return self._end(reason)
        finally:
            value = None
            self._busy = False
        return self._render()

    async def async_step(self, coordinator: MyVerisureDataUpdateCoordinator, command: str, user_input: Mapping[str, Any] | None, *, mode: str | None = None) -> ConfigFlowResult:
        if self._busy:
            raise ManagementError("Another private codeword step is already in progress")
        if self._ended or coordinator is not self._coordinator:
            return self._end("codewords_expired")
        try:
            if self._dialogue is None:
                if user_input is not None or mode not in ("read", "change"):
                    return self._end("codewords_expired")
                self._dialogue = CodewordsDialogue(coordinator.open_codewords_scope(), mode)
                self._timer = self._hass.loop.call_at(self._dialogue.scope.deadline, self._expire)
                return await self._run("read")
            coordinator.require_codewords_scope(self._dialogue.scope)
        except Exception:
            return self._end("codewords_expired")
        dialogue = self._dialogue
        expected = {"change": "view", "view": "view", "send": "phone", "verify": "code"}.get(command)
        if dialogue.state != expected or command == "view" and dialogue.mode != "read" or command == "change" and dialogue.mode != "change":
            return self._end("codewords_expired")
        if user_input is None:
            return self._render()
        if command == "view":
            return self._end("codewords_closed" if user_input == {} else "codewords_expired")
        try:
            if not isinstance(user_input, Mapping):
                raise ManagementError("Invalid private form")
            if command == "change":
                if set(user_input) != {"word_kind", "word_value", "word_repeat", "word_confirm"} or user_input["word_repeat"] != user_input["word_value"]:
                    raise ManagementError("Invalid private form")
                CodewordEdit.prepare(dialogue.snapshot, user_input["word_kind"], user_input["word_value"])
                if user_input["word_confirm"] is not True:
                    return self._render({"word_confirm": "codewords_confirm_required"})
                value: object = {"kind": user_input["word_kind"], "word": user_input["word_value"]}
            elif command == "send":
                if set(user_input) != {"phone_id"} or dialogue.verification is None or user_input["phone_id"] not in dialogue.verification.choices:
                    raise ManagementError("Invalid private form")
                value = user_input["phone_id"]
            else:
                if set(user_input) != {"otp_code"} or not isinstance(user_input["otp_code"], str) or re.fullmatch(r"[0-9]{6,8}", user_input["otp_code"]) is None:
                    raise ManagementError("Invalid private form")
                value = user_input["otp_code"]
        except (ManagementError, TypeError):
            return self._render({"base": "codewords_input_invalid"})
        return await self._run(command, value)
