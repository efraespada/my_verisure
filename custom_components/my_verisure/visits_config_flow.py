"""Private native/panel field visits, with explicit review and phase-owned SMS."""

from __future__ import annotations

import asyncio
from collections.abc import Callable, Mapping
import json
import re
from typing import Any, TYPE_CHECKING

from homeassistant.config_entries import ConfigEntryState, ConfigFlowResult
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.selector import (
    BooleanSelector, DateSelector, SelectOptionDict, SelectSelector,
    SelectSelectorConfig, SelectSelectorMode, TextSelector, TextSelectorConfig,
    TextSelectorType,
)
import probatio

from .core.application.exceptions import MyVerisureServiceBlockedError
from .core.application.maintenance import CANCELLATION_REASONS, appointment_date
from .core.application.management import ManagementError
from .core.application.protected_visits import VisitInterventionRequired, VisitSnapshot
from .core.application.visit_dialogue import VisitDialogue

if TYPE_CHECKING:
    from .coordinator import MyVerisureDataUpdateCoordinator


def _literal(value: object) -> str:
    quoted = json.dumps(value, ensure_ascii=False, separators=(",", ":"))
    return "".join("\\" + ch if ch in r"\`*_{}[]()#+-.!<>|~:/" else ch for ch in quoted)


def _select(options: list[SelectOptionDict]) -> SelectSelector:
    return SelectSelector(SelectSelectorConfig(options=options, mode=SelectSelectorMode.DROPDOWN))


class VisitsConfigFlow:
    """One registered lifetime and private roster, selected only by local ordinal."""

    def __init__(
        self, hass: HomeAssistant, coordinator: MyVerisureDataUpdateCoordinator,
        show_form: Callable[..., ConfigFlowResult], abort: Callable[..., ConfigFlowResult],
        on_expired: Callable[[], None],
    ) -> None:
        self._hass, self._coordinator = hass, coordinator
        self._show_form, self._abort, self._on_expired = show_form, abort, on_expired
        self._dialogue: VisitDialogue | None = None
        self._selected: VisitSnapshot | None = None
        self._page = "select"
        self._ended = self._busy = False
        self._timer: asyncio.TimerHandle | None = None
        self._close_handle: asyncio.Handle | None = None

        @callback
        def changed() -> None:
            if coordinator.config_entry.state is not ConfigEntryState.LOADED and self._close_handle is None:
                self._close_handle = self._hass.loop.call_soon(self._expire)
        self._unsubscribe: Callable[[], None] | None = coordinator.config_entry.async_on_state_change(changed)

        @callback
        def updated() -> None:
            if self._dialogue is not None:
                try:
                    coordinator.require_visit_scope(self._dialogue.scope)
                except ManagementError:
                    if self._close_handle is None:
                        self._close_handle = self._hass.loop.call_soon(self._expire)
        self._unsubscribe_update: Callable[[], None] | None = coordinator.async_add_listener(updated)
        self._unsubscribe_scope: Callable[[], None] | None = coordinator.async_add_visit_scope_listener(updated)

    @callback
    def close(self) -> None:
        self._ended = True
        self._selected = None
        if self._dialogue is not None:
            self._dialogue.close()
            self._coordinator.release_visit_scope(self._dialogue.scope)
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
        if self._unsubscribe_scope is not None:
            self._unsubscribe_scope()
            self._unsubscribe_scope = None

    @callback
    def _expire(self) -> None:
        self._close_handle = None
        self.close()
        self._on_expired()

    def _end(self, reason: str) -> ConfigFlowResult:
        self.close()
        return self._abort(reason=reason)

    def _actions(self) -> list[str]:
        actions = ["back", "close"]
        d = self._dialogue
        if d is not None and d.scope.can_manage and self._selected is not None and self._selected.revision(d.scope.installation_id) is not None:
            actions.insert(0, "slots")
            if not self._selected.unscheduled:
                actions.insert(1, "cancel")
        return actions

    def _render(self, errors: dict[str, str] | None = None) -> ConfigFlowResult:
        d = self._dialogue
        if d is None:
            return self._end("visits_expired")
        schema: dict[Any, Any] = {}
        placeholders: dict[str, str] = {"can_manage": _literal(d.scope.can_manage)}
        if d.state == "confirmed":
            return self._end("visits_confirmed" if d.changed else "visits_unchanged")
        if d.state == "view":
            assert d.collection is not None
            if d.collection.visits is None:
                return self._end("visits_unknown")
            if not d.collection.visits:
                return self._end("visits_empty")
            step = "visits_" + self._page
            if self._page == "select":
                options: list[SelectOptionDict] = [
                    {"value": str(i), "label": f'{i + 1} · {json.dumps(visit.details(), ensure_ascii=False)}'}
                    for i, visit in enumerate(d.collection.visits)
                ]
                schema = {probatio.Required("visit_ref"): _select(options)}
            elif self._page == "view":
                assert self._selected is not None
                placeholders["details"] = _literal(self._selected.details())
                schema = {probatio.Required("visit_action"): SelectSelector(SelectSelectorConfig(
                    options=self._actions(), mode=SelectSelectorMode.DROPDOWN,
                    translation_key="visits_action",
                ))}
            elif self._page == "date":
                schema = {probatio.Required("date_from"): DateSelector()}
            else:
                schema = {probatio.Required("reason"): SelectSelector(SelectSelectorConfig(
                    options=list(CANCELLATION_REASONS), mode=SelectSelectorMode.DROPDOWN,
                    translation_key="visits_cancellation_reason",
                ))}
        elif d.state == "slots":
            assert d.capacity is not None
            if not d.offers():
                return self._end("visits_no_slots" if d.capacity.complete else "visits_slots_unknown")
            step = "visits_slots"
            placeholders["complete"] = _literal(d.capacity.complete)
            schema = {probatio.Required("slot_ref"): _select([
                {"value": str(i), "label": f"{i + 1} · {visit_date} · {slot}"}
                for i, (visit_date, slot) in enumerate(d.offers())
            ])}
        elif d.state == "review":
            assert d.selected is not None and d.draft is not None
            step = "visits_review"
            placeholders.update(details=_literal(d.selected.details()), change=_literal(d.draft))
            schema = {probatio.Required("confirm", default=False): BooleanSelector()}
        elif d.state in ("phone", "code"):
            assert d.verification is not None
            placeholders["original_write_ack"] = _literal(d.requires_write_code)
            if d.state == "phone":
                step = "visits_readback_phone" if d.accepted else "visits_phone"
                schema = {probatio.Required("phone_id"): _select([
                    {"value": value, "label": label} for value, label in d.verification.choices.items()
                ])}
            else:
                step = "visits_nested_verify" if d.requires_write_code else "visits_readback_verify" if d.accepted else "visits_verify"
                schema = {probatio.Required("otp_code"): TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD))}
                if d.requires_write_code:
                    schema[probatio.Required("write_otp_code")] = TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD))
        else:
            return self._end("visits_unconfirmed")
        return self._show_form(step_id=step, data_schema=probatio.Schema(schema), description_placeholders=placeholders, errors=errors or {})

    async def _run(self, command: str, value: object = None) -> ConfigFlowResult:
        d = self._dialogue
        assert d is not None
        self._busy = True
        try:
            await self._coordinator.async_visit_dialogue(d, command, value)
            if self._ended:
                return self._end("visits_readback_unconfirmed" if d.accepted else "visits_expired")
            self._coordinator.require_visit_scope(d.scope)
        except VisitInterventionRequired:
            return self._end("visits_readback_intervention_required" if d.accepted else "visits_intervention_required")
        except MyVerisureServiceBlockedError:
            return self._end("visits_readback_paused" if d.accepted else "visits_paused")
        except asyncio.CancelledError:
            self.close()
            raise
        except Exception:
            reason = "visits_readback_unconfirmed" if d.accepted else "visits_conflict" if d.reason == "conflict" else "visits_expired" if self._ended else "visits_unconfirmed"
            return self._end(reason)
        finally:
            self._busy = False
            value = None
        return self._render()

    async def async_step(
        self, coordinator: MyVerisureDataUpdateCoordinator, command: str,
        user_input: Mapping[str, Any] | None,
    ) -> ConfigFlowResult:
        if self._busy:
            raise ManagementError("Another private maintenance step is already in progress")
        if self._ended or coordinator is not self._coordinator:
            return self._end("visits_expired")
        try:
            if self._dialogue is None:
                if command != "read" or user_input is not None:
                    return self._end("visits_expired")
                self._dialogue = VisitDialogue(coordinator.open_visit_scope(), clock=self._hass.loop.time)
                self._timer = self._hass.loop.call_at(self._dialogue.scope.deadline, self._expire)
                return await self._run("read")
            coordinator.require_visit_scope(self._dialogue.scope)
        except Exception:
            return self._end("visits_expired")
        d = self._dialogue
        expected = {"select": "view", "view": "view", "date": "view", "cancel": "view", "slots": "slots", "review": "review", "send": "phone", "verify": "code"}.get(command)
        if d.state != expected or d.state == "view" and command != self._page:
            return self._end("visits_expired")
        if user_input is None:
            return self._render()
        if not isinstance(user_input, Mapping):
            return self._render({"base": "visits_input_invalid"})
        try:
            if command == "select":
                assert d.collection is not None and d.collection.visits is not None
                index = user_input.get("visit_ref")
                if set(user_input) != {"visit_ref"} or not isinstance(index, str) or re.fullmatch(r"0|[1-9][0-9]{0,2}", index) is None or int(index) >= len(d.collection.visits):
                    raise ManagementError("Invalid private form")
                self._selected = d.collection.visits[int(index)]
                self._page = "view"
                return self._render()
            if command == "view":
                if set(user_input) != {"visit_action"} or not isinstance(user_input["visit_action"], str) or user_input["visit_action"] not in self._actions():
                    raise ManagementError("Invalid private form")
                action = user_input["visit_action"]
                if action == "close":
                    return self._end("visits_closed")
                self._page = "select" if action == "back" else "date" if action == "slots" else "cancel"
                return self._render()
            if command == "date":
                if set(user_input) != {"date_from"} or self._selected is None:
                    raise ManagementError("Invalid private form")
                value: object = {"visit": self._selected.identity, "date_from": appointment_date(user_input["date_from"])}
                action = "capacity"
            elif command == "cancel":
                if set(user_input) != {"reason"} or self._selected is None or not isinstance(user_input["reason"], str) or user_input["reason"] not in CANCELLATION_REASONS:
                    raise ManagementError("Invalid private form")
                action, value = "prepare_cancel", {"visit": self._selected.identity, "reason": user_input["reason"]}
            elif command == "slots":
                index = user_input.get("slot_ref")
                if set(user_input) != {"slot_ref"} or not isinstance(index, str) or re.fullmatch(r"0|[1-9][0-9]{0,2}", index) is None or int(index) >= len(d.offers()):
                    raise ManagementError("Invalid private form")
                action, value = "prepare_schedule", index
            elif command == "review":
                if set(user_input) != {"confirm"} or user_input["confirm"] is not True:
                    raise ManagementError("Invalid private form")
                action, value = "confirm", True
            elif command == "send":
                if set(user_input) != {"phone_id"} or d.verification is None or not isinstance(user_input["phone_id"], str) or user_input["phone_id"] not in d.verification.choices:
                    raise ManagementError("Invalid private form")
                action, value = "send", user_input["phone_id"]
            else:
                fields = {"otp_code", "write_otp_code"} if d.requires_write_code else {"otp_code"}
                if set(user_input) != fields or any(not isinstance(user_input[key], str) or re.fullmatch(r"[0-9]{6,8}", user_input[key]) is None for key in fields):
                    raise ManagementError("Invalid private form")
                action = "verify"
                value = {"code": user_input["otp_code"], "write_code": user_input["write_otp_code"]} if d.requires_write_code else user_input["otp_code"]
        except ManagementError:
            return self._render({"base": "visits_input_invalid"})
        try:
            return await self._run(action, value)
        finally:
            value = user_input = None
