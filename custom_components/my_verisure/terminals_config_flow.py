"""Private terminal inventory with entry-owned expiry and literal selection.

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
from .core.application.management import ManagementError
from .core.application.trusted_terminals import TerminalRecord, TerminalInterventionRequired
from .core.application.terminal_dialogue import TerminalDialogue

if TYPE_CHECKING:
    from .coordinator import MyVerisureDataUpdateCoordinator


def _literal(value: object) -> str:
    quoted = json.dumps(value, ensure_ascii=False, separators=(",", ":"))
    return "".join("\\" + ch if ch in r"\`*_{}[]()#+-.!<>|~:/" else ch for ch in quoted)


class TerminalsConfigFlow:
    """One on-demand roster, local ordinal selection and exact-request SMS."""

    def __init__(self, hass: HomeAssistant, coordinator: MyVerisureDataUpdateCoordinator,
                 show_form: Callable[..., ConfigFlowResult], abort: Callable[..., ConfigFlowResult],
                 on_expired: Callable[[], None]) -> None:
        self._hass, self._coordinator = hass, coordinator
        self._show_form, self._abort, self._on_expired = show_form, abort, on_expired
        self._dialogue: TerminalDialogue | None = None
        self._timer: asyncio.TimerHandle | None = None
        self._close_handle: asyncio.Handle | None = None
        self._ended = self._busy = False
        self._selected: TerminalRecord | None = None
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
                coordinator.require_terminal_scope(self._dialogue.scope)
            except ManagementError:
                if self._close_handle is None:
                    self._close_handle = self._hass.loop.call_soon(self._expire)
        self._unsubscribe_update: Callable[[], None] | None = coordinator.async_add_listener(updated)

    @callback
    def close(self) -> None:
        self._ended = True
        self._selected = None
        if self._dialogue is not None:
            self._dialogue.close()
            self._coordinator.release_terminal_scope(self._dialogue.scope)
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

    def _render(self, errors: dict[str, str] | None = None) -> ConfigFlowResult:
        d = self._dialogue
        if d is None:
            return self._end('terminals_expired')
        schema: dict[Any, Any] = {}
        placeholders: dict[str, str] = {}
        if d.state == 'view':
            assert d.roster is not None
            if d.roster.devices is None:
                return self._end('terminals_unknown')
            if not d.roster.devices:
                return self._end('terminals_empty')
            step = 'terminals_' + self._page
            if self._page == 'select':
                options: list[SelectOptionDict] = [{'value':str(i),'label':f'{i+1} · {json.dumps(record.details()["alias"], ensure_ascii=False)}'} for i,record in enumerate(d.roster.devices)]
                schema = {probatio.Required('terminal_ref'):SelectSelector(SelectSelectorConfig(options=options,mode=SelectSelectorMode.DROPDOWN))}
            else:
                assert self._selected is not None
                placeholders = {key:_literal(value) for key,value in self._selected.details().items()}
        elif d.state in ('phone','code'):
            assert d.verification is not None
            if d.state == 'phone':
                step = 'terminals_read_phone'
                options = [{'value':value,'label':label} for value,label in d.verification.choices.items()]
                schema = {probatio.Required('phone_id'):SelectSelector(SelectSelectorConfig(options=options,mode=SelectSelectorMode.DROPDOWN))}
            else:
                step = 'terminals_read_verify'
                schema = {probatio.Required('otp_code'):TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD))}
        else:
            return self._end('terminals_unconfirmed')
        return self._show_form(step_id=step,data_schema=probatio.Schema(schema),description_placeholders=placeholders,errors=errors or {})

    async def _run(self, command: str, value: object = None) -> ConfigFlowResult:
        d = self._dialogue
        assert d is not None
        self._busy = True
        try:
            await self._coordinator.async_terminal_dialogue(d,command,value)
            if self._ended:
                return self._end('terminals_expired')
            self._coordinator.require_terminal_scope(d.scope)
        except TerminalInterventionRequired:
            return self._end('terminals_intervention_required')
        except MyVerisureServiceBlockedError:
            return self._end('terminals_paused')
        except asyncio.CancelledError:
            self.close()
            raise
        except Exception:
            return self._end('terminals_expired' if self._ended else 'terminals_unconfirmed')
        finally:
            self._busy = False
            value = None
        return self._render()

    async def async_step(self, coordinator: MyVerisureDataUpdateCoordinator, command: str, user_input: Mapping[str, Any] | None) -> ConfigFlowResult:
        if self._busy:
            raise ManagementError('Another private terminal step is already in progress')
        if self._ended or coordinator is not self._coordinator:
            return self._end('terminals_expired')
        try:
            if self._dialogue is None:
                if command != 'read' or user_input is not None:
                    return self._end('terminals_expired')
                self._dialogue = TerminalDialogue(coordinator.open_terminal_scope())
                self._timer = self._hass.loop.call_at(self._dialogue.scope.deadline,self._expire)
                return await self._run('read')
            coordinator.require_terminal_scope(self._dialogue.scope)
        except Exception:
            return self._end('terminals_expired')
        d = self._dialogue
        expected = {'select':'view','view':'view','send':'phone','verify':'code'}.get(command)
        if d.state != expected or command in ('select','view') and command != self._page:
            return self._end('terminals_expired')
        if user_input is None:
            return self._render()
        if command == 'view':
            return self._end('terminals_closed' if user_input == {} else 'terminals_expired')
        try:
            if not isinstance(user_input,Mapping):
                raise ManagementError('Invalid private form')
            if command == 'select':
                index = user_input.get('terminal_ref')
                assert d.roster is not None and d.roster.devices is not None
                if set(user_input) != {'terminal_ref'} or not isinstance(index,str) or re.fullmatch(r'0|[1-9][0-9]{0,2}',index) is None or int(index) >= len(d.roster.devices):
                    raise ManagementError('Invalid private form')
                self._selected = d.roster.devices[int(index)]
                self._page = 'view'
                return self._render()
            if command == 'send':
                if set(user_input) != {'phone_id'} or d.verification is None or not isinstance(user_input['phone_id'],str) or user_input['phone_id'] not in d.verification.choices:
                    raise ManagementError('Invalid private form')
                value: object = user_input['phone_id']
            else:
                if set(user_input) != {'otp_code'} or not isinstance(user_input['otp_code'],str) or re.fullmatch(r'[0-9]{6,8}',user_input['otp_code']) is None:
                    raise ManagementError('Invalid private form')
                value = user_input['otp_code']
        except ManagementError:
            return self._render({'base':'terminals_input_invalid'})
        return await self._run(command,value)
