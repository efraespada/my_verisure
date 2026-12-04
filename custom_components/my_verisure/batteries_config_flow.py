"""Private native/panel battery observations; no physical action surface.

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

from .core.application.battery_dialogue import BatteryDialogue
from .core.application.exceptions import MyVerisureServiceBlockedError
from .core.application.management import ManagementError
from .core.application.protected_batteries import BatteryDelivery, BatteryHistory, BatteryInterventionRequired

if TYPE_CHECKING:
    from .coordinator import MyVerisureDataUpdateCoordinator


def _literal(value: object) -> str:
    quoted = json.dumps(value, ensure_ascii=False, separators=(',', ':'))
    return ''.join('\\' + ch if ch in r'\`*_{}[]()#+-.!<>|~:/' else ch for ch in quoted)


def _action(options: list[str]) -> SelectSelector:
    return SelectSelector(SelectSelectorConfig(options=options, mode=SelectSelectorMode.DROPDOWN, translation_key='batteries_action'))


class BatteriesConfigFlow:
    def __init__(self, hass: HomeAssistant, coordinator: MyVerisureDataUpdateCoordinator,
                 show_form: Callable[..., ConfigFlowResult], abort: Callable[..., ConfigFlowResult], on_expired: Callable[[], None]) -> None:
        self._hass, self._coordinator = hass, coordinator
        self._show_form, self._abort, self._on_expired = show_form, abort, on_expired
        self._dialogue: BatteryDialogue | None = None
        self._page = 'overview'
        self._ended = self._busy = False
        self._timer: asyncio.TimerHandle | None = None
        self._close_handle: asyncio.Handle | None = None

        @callback
        def changed() -> None:
            if coordinator.config_entry.state is not ConfigEntryState.LOADED and self._close_handle is None:
                self._close_handle = hass.loop.call_soon(self._expire)
        self._unsubscribe: Callable[[], None] | None = coordinator.config_entry.async_on_state_change(changed)

        @callback
        def updated() -> None:
            if self._dialogue is not None:
                try:
                    coordinator.require_battery_scope(self._dialogue.scope)
                except ManagementError:
                    if self._close_handle is None:
                        self._close_handle = hass.loop.call_soon(self._expire)
        self._unsubscribe_update: Callable[[], None] | None = coordinator.async_add_listener(updated)

    @callback
    def close(self) -> None:
        self._ended = True
        if self._dialogue is not None:
            self._dialogue.close()
            self._coordinator.release_battery_scope(self._dialogue.scope)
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

    def _actions(self) -> list[str]:
        d = self._dialogue
        if d is None:
            return []
        if d.state == 'list':
            return (['select'] if d.collection is not None and d.collection.tasks else []) + ['refresh', 'close']
        return (['delivery', 'history'] if d.state == 'view' and d.collection is not None and d.collection.eligible(d.selected) else []) + ['back', 'close']

    def _render(self, errors: dict[str, str] | None = None) -> ConfigFlowResult:
        d = self._dialogue
        if d is None:
            return self._end('batteries_expired')
        placeholders: dict[str, str] = {}
        schema: dict[Any, Any]
        if d.state == 'list':
            assert d.collection is not None
            if self._page == 'select':
                assert d.collection.tasks
                options: list[SelectOptionDict] = [
                    {'value': str(i), 'label': f'{i+1} · {json.dumps(row.details(), ensure_ascii=False)}'}
                    for i, row in enumerate(d.collection.tasks)
                ]
                schema = {probatio.Required('task_ref'): SelectSelector(SelectSelectorConfig(options=options, mode=SelectSelectorMode.DROPDOWN))}
                step = 'batteries_select'
            else:
                placeholders['summary'] = _literal({'digital_count': None if d.collection.tasks is None else len(d.collection.tasks), 'non_digital_count': d.collection.non_digital_count})
                schema = {probatio.Required('battery_action'): _action(self._actions())}
                step = 'batteries_overview'
        elif d.state in ('view', 'delivery', 'history'):
            step = 'batteries_' + d.state
            if d.state == 'view':
                assert d.selected is not None
                details: object = d.selected.details()
                placeholders['state_name'] = _literal(d.selected.state_name)
                placeholders['tracking_available'] = _literal(d.collection is not None and d.collection.eligible(d.selected))
            elif isinstance(d.observation, BatteryDelivery):
                details = d.observation.details()
            else:
                assert isinstance(d.observation, BatteryHistory)
                details = None if d.observation.events is None else [v.details() for v in d.observation.events]
            placeholders['details'] = _literal(details)
            schema = {probatio.Required('battery_action'): _action(self._actions())}
        elif d.state in ('phone', 'code'):
            assert d.verification is not None and d.pending is not None
            placeholders['original_read_ack'] = _literal(d.requires_resource_code)
            placeholders['read_kind'] = _literal(d.pending.phase if d.pending.phase in ('delivery', 'history') else 'overview')
            if d.state == 'phone':
                step = 'batteries_phone'
                phones: list[SelectOptionDict] = [
                    {'value': k, 'label': v} for k, v in d.verification.choices.items()
                ]
                schema = {probatio.Required('phone_id'): SelectSelector(SelectSelectorConfig(options=phones, mode=SelectSelectorMode.DROPDOWN))}
            else:
                if not d.verification.sms_acknowledged:
                    return self._end('batteries_unavailable')
                step = 'batteries_nested_verify' if d.requires_resource_code else 'batteries_verify'
                schema = {probatio.Required('otp_code'): TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD))}
                if d.requires_resource_code:
                    schema[probatio.Required('resource_otp_code')] = TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD))
        else:
            return self._end('batteries_unavailable')
        return self._show_form(step_id=step, data_schema=probatio.Schema(schema), errors=errors or {}, description_placeholders=placeholders)

    async def _run(self, command: str, value: object = None) -> ConfigFlowResult:
        assert self._dialogue is not None
        self._busy = True
        try:
            await self._coordinator.async_battery_dialogue(self._dialogue, command, value)
            if self._ended:
                return self._end('batteries_expired')
            if self._dialogue.state == 'list':
                self._page = 'overview'
        except BatteryInterventionRequired:
            return self._end('batteries_official_app_required')
        except MyVerisureServiceBlockedError:
            return self._end('batteries_paused')
        except asyncio.CancelledError:
            self.close()
            raise
        except Exception:
            return self._end('batteries_expired' if self._ended else 'batteries_unavailable')
        finally:
            value = None
            self._busy = False
        return self._render()

    async def async_step(self, coordinator: MyVerisureDataUpdateCoordinator, command: str,
                         user_input: Mapping[str, Any] | None) -> ConfigFlowResult:
        if self._busy:
            raise ManagementError('Another private battery step is already in progress')
        if self._ended or coordinator is not self._coordinator:
            return self._end('batteries_expired')
        try:
            if self._dialogue is None:
                if command != 'read' or user_input is not None:
                    return self._end('batteries_expired')
                self._dialogue = BatteryDialogue(coordinator.open_battery_scope(), clock=self._hass.loop.time)
                self._timer = self._hass.loop.call_at(self._dialogue.scope.deadline, self._expire)
                return await self._run('read')
            coordinator.require_battery_scope(self._dialogue.scope)
        except Exception:
            return self._end('batteries_expired')
        d = self._dialogue
        expected = {'overview':'list','select':'list','view':'view','delivery':'delivery','history':'history','send':'phone','verify':'code'}.get(command)
        if d.state != expected or d.state == 'list' and command != self._page:
            return self._end('batteries_expired')
        if user_input is None:
            return self._render()
        if not isinstance(user_input, Mapping):
            return self._render({'base':'batteries_input_invalid'})
        value: object = None
        try:
            if command == 'select':
                index = user_input.get('task_ref')
                if set(user_input) != {'task_ref'} or not isinstance(index, str) or re.fullmatch(r'0|[1-9][0-9]{0,2}', index) is None or d.collection is None or d.collection.tasks is None or int(index) >= len(d.collection.tasks):
                    raise ManagementError('Invalid private form')
                action, value = 'select', index
            elif command in ('overview','view','delivery','history'):
                if set(user_input) != {'battery_action'} or not isinstance(user_input['battery_action'], str) or user_input['battery_action'] not in self._actions():
                    raise ManagementError('Invalid private form')
                action = user_input['battery_action']
                if action == 'close':
                    return self._end('batteries_closed')
                if action == 'select':
                    self._page = 'select'
                    return self._render()
                action, value = ('read' if action == 'refresh' else action), None
            elif command == 'send':
                if set(user_input) != {'phone_id'} or d.verification is None or not isinstance(user_input['phone_id'], str) or user_input['phone_id'] not in d.verification.choices:
                    raise ManagementError('Invalid private form')
                action, value = 'send', user_input['phone_id']
            else:
                fields = {'otp_code','resource_otp_code'} if d.requires_resource_code else {'otp_code'}
                if set(user_input) != fields or any(not isinstance(user_input[k], str) or re.fullmatch(r'[0-9]{6,8}', user_input[k]) is None for k in fields):
                    raise ManagementError('Invalid private form')
                action, value = 'verify', {'code': user_input['otp_code'], 'resource_code': user_input['resource_otp_code']} if d.requires_resource_code else user_input['otp_code']
        except ManagementError:
            return self._render({'base':'batteries_input_invalid'})
        try:
            return await self._run(action, value)
        finally:
            value = user_input = None
