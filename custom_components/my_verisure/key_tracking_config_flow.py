"""Private key tracking review and stage-specific SMS forms for Home Assistant."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
import json
from time import monotonic
from typing import Any, TYPE_CHECKING

import probatio
from homeassistant.config_entries import ConfigFlowResult
from homeassistant.core import callback
from homeassistant.helpers.selector import SelectOptionDict, SelectSelector, SelectSelectorConfig, SelectSelectorMode, TextSelector, TextSelectorConfig, TextSelectorType

from .core.application.exceptions import MyVerisureError, MyVerisureServiceBlockedError
from .core.application.key_tracking import KeyTrackingBaseline, KeyTrackingRequest, KeyTrackingSms, KeyTrackingVerificationRequired
from .core.application.management import ManagementError
from .core.application.otp_code_policy import is_valid_otp_code
from .core.application.protected_key_activation import KeyActivationScope
from .keyring import key_device_identity, key_tracking_device_allowed

if TYPE_CHECKING:
    from .coordinator import MyVerisureDataUpdateCoordinator

_REVIEW = "key_tracking_review"
_PHONE = "key_tracking_phone"
_VERIFY = "key_tracking_verify"
_FOLLOWUP_PHONE = "key_tracking_followup_phone"
_FOLLOWUP_VERIFY = "key_tracking_followup_verify"


class KeyTrackingConfigFlow:
    """One key, changed settings and one private code entry per requested stage."""

    def __init__(self, coordinator: MyVerisureDataUpdateCoordinator, device_id: str,
                 show_form: Callable[..., ConfigFlowResult], abort: Callable[..., ConfigFlowResult],
                 expire: Callable[[], None]) -> None:
        self._coordinator = coordinator
        self._device_id = device_id
        self._show_form, self._abort, self._expire = show_form, abort, expire
        self._scope: KeyActivationScope | None = None
        self._baseline: KeyTrackingBaseline | None = None
        self._request: KeyTrackingRequest | None = None
        self._proof: KeyTrackingSms | None = None
        self._identity: str | None = None
        self._timer: asyncio.TimerHandle | None = None
        self._step = _REVIEW
        self._busy = False

    def _guard_device(self) -> None:
        coordinator = self._coordinator
        if self._identity is None or self._identity != key_device_identity(coordinator.hass, coordinator.config_entry, self._device_id):
            raise ManagementError("The reviewed Keyring device is no longer available")

    @callback
    def close(self) -> None:
        if self._timer is not None:
            self._timer.cancel()
            self._timer = None
        if self._proof is not None:
            self._proof.close()
            self._proof = None
        if self._scope is not None:
            self._coordinator.release_key_activation_scope(self._scope)
            self._scope = None
        self._baseline = None
        self._request = None
        self._identity = None

    def _end(self, reason: str) -> ConfigFlowResult:
        self.close()
        return self._abort(reason=reason)

    async def start(self) -> ConfigFlowResult:
        coordinator = self._coordinator
        if not key_tracking_device_allowed(coordinator, self._device_id):
            return self._end("key_tracking_unavailable")
        self._identity = key_device_identity(coordinator.hass, coordinator.config_entry, self._device_id)
        try:
            self._guard_device()
            assert self._identity is not None
            scope = self._scope = coordinator.open_key_tracking_scope()
            self._timer = coordinator.hass.loop.call_later(max(0, scope.deadline - monotonic()), self._expire)
            self._baseline = await coordinator.async_key_tracking_review(scope, self._identity, self._guard_device)
            settings = self._baseline.settings
            if not settings.known or scope.partitioned and not settings.controlled:
                return self._end("key_tracking_unavailable")
        except MyVerisureServiceBlockedError:
            return self._end("key_tracking_paused")
        except MyVerisureError:
            return self._end("key_tracking_unavailable")
        return self._render()

    def _render(self, errors: dict[str, str] | None = None) -> ConfigFlowResult:
        placeholders: dict[str, str] = {}
        fields: dict[Any, Any]
        if self._step == _REVIEW:
            assert self._baseline is not None
            observation = self._baseline
            settings = observation.settings
            key = observation.alias or observation.reference[:8]
            literal = "".join("\\" + ch if ch in r"\`*_{}[]()#+-.!<>|~:/" else ch for ch in key)
            placeholders = {"key": literal, "snapshot": json.dumps([key, settings.controlled, settings.email, settings.push], ensure_ascii=False)}
            fields = {
                probatio.Required("email", default=settings.email): bool,
                probatio.Required("push", default=settings.push): bool,
                probatio.Required("tracking_confirm", default=False): bool,
            }
            if not observation.scope.partitioned:
                fields = {probatio.Required("controlled", default=settings.controlled): bool, **fields}
        elif self._step in (_PHONE, _FOLLOWUP_PHONE):
            assert self._proof is not None
            options: list[SelectOptionDict] = [{"value": ref, "label": label} for ref, label in self._proof.choices.items()]
            fields = {probatio.Required("phone_id"): SelectSelector(SelectSelectorConfig(options=options, mode=SelectSelectorMode.DROPDOWN))}
        else:
            fields = {probatio.Required("otp_code"): TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD))}
        return self._show_form(step_id=self._step, data_schema=probatio.Schema(fields),
                               description_placeholders=placeholders, errors=errors or {})

    def _partial_or(self, alternative: str) -> str:
        if self._request is not None and self._request.known_result is not None:
            return "key_tracking_partial"
        return alternative

    async def step(self, step: str, values: dict[str, Any] | None) -> ConfigFlowResult:
        scope, baseline = self._scope, self._baseline
        if scope is None or baseline is None or self._step != step:
            return self._end(self._partial_or("key_tracking_expired"))
        coordinator = self._coordinator
        try:
            coordinator.require_key_tracking_scope(scope)
            self._guard_device()
        except ManagementError:
            return self._end(self._partial_or("key_tracking_expired"))
        if self._busy:
            return self._render({"base": "key_tracking_busy"})
        if values is None:
            return self._render()
        is_phone = step in (_PHONE, _FOLLOWUP_PHONE)
        self._busy = True
        try:
            request: KeyTrackingRequest | None
            if step == _REVIEW:
                if values.get("tracking_confirm") is not True:
                    return self._render({"tracking_confirm": "key_tracking_confirm_required"})
                edits = {field: value for field, value in values.items() if field != "tracking_confirm"}
                try:
                    request = self._request = KeyTrackingRequest.from_changes(baseline, edits, True)
                except ManagementError:
                    return self._render({"base": "key_tracking_invalid_settings"})
                result = await coordinator.async_key_tracking_step(request, "apply", self._guard_device)
            else:
                request, proof = self._request, self._proof
                assert request is not None and proof is not None
                if is_phone:
                    await coordinator.async_key_tracking_step(request, "send", self._guard_device, proof, values.get("phone_id"))
                    if not proof.sms_acknowledged:
                        return self._end(self._partial_or("key_tracking_sms_unconfirmed"))
                    self._step = _VERIFY if step == _PHONE else _FOLLOWUP_VERIFY
                    return self._render()
                if not is_valid_otp_code(values.get("otp_code")):
                    return self._render({"otp_code": "otp_invalid"})
                result = await coordinator.async_key_tracking_step(request, "verify", self._guard_device, proof, values["otp_code"])
            reason = "key_tracking_saved" if result is not None and result.confirmed else self._partial_or("key_tracking_unconfirmed")
            return self._end(reason)
        except KeyTrackingVerificationRequired as required:
            if self._scope is None:
                required.verification.close()
                return self._end("key_tracking_expired")
            self._proof = required.verification
            self._step = _PHONE if required.stage == "primary" else _FOLLOWUP_PHONE
            return self._render()
        except MyVerisureServiceBlockedError:
            return self._end(self._partial_or("key_tracking_paused"))
        except MyVerisureError:
            return self._end(self._partial_or("key_tracking_sms_unconfirmed" if is_phone else "key_tracking_unconfirmed"))
        finally:
            self._busy = False
