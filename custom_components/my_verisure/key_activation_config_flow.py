"""Private HA review and SMS steps for one Keyring child device.

Generated with ha-integration@aurora-smart-home v1.1.0
https://github.com/tonylofgren/aurora-smart-home
"""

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
from .core.application.management import ManagementError
from .core.application.otp_code_policy import is_valid_otp_code
from .core.application.protected_key_activation import (
    KeyActivationBaseline, KeyActivationRequest, KeyActivationScope,
    KeyActivationSms, KeyActivationVerificationRequired,
)
from .keyring import key_activation_device_allowed, key_device_identity

if TYPE_CHECKING:
    from .coordinator import MyVerisureDataUpdateCoordinator

_PHONE_STEPS = {"key_activation_phone": "key_activation_verify",
                "key_activation_tracking_phone": "key_activation_tracking_verify"}
_CODE_STEPS = frozenset(_PHONE_STEPS.values())


class KeyActivationConfigFlow:
    """The native route and panel use the same flow and reviewed direction."""

    def __init__(self, coordinator: MyVerisureDataUpdateCoordinator, device_id: str,
                 show_form: Callable[..., ConfigFlowResult], abort: Callable[..., ConfigFlowResult],
                 expire: Callable[[], None]) -> None:
        self._coordinator = coordinator
        self._device_id = device_id
        self._show_form, self._abort, self._expire = show_form, abort, expire
        self._scope: KeyActivationScope | None = None
        self._baseline: KeyActivationBaseline | None = None
        self._request: KeyActivationRequest | None = None
        self._proof: KeyActivationSms | None = None
        self._identity: str | None = None
        self._timer: asyncio.TimerHandle | None = None
        self._busy = False
        self._step = ""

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

    def _incomplete(self, reason: str) -> ConfigFlowResult:
        result = self._request.known_result if self._request is not None else None
        if result is not None and result.confirmed_active is not None and result.tracking != "not_required":
            reason = "key_activation_tracking_unconfirmed"
        return self._end(reason)

    async def start(self) -> ConfigFlowResult:
        coordinator = self._coordinator
        if not key_activation_device_allowed(coordinator, self._device_id):
            return self._end("key_activation_unavailable")
        self._identity = key_device_identity(coordinator.hass, coordinator.config_entry, self._device_id)
        try:
            self._guard_device()
            assert self._identity is not None
            scope = self._scope = coordinator.open_key_activation_scope()
            self._timer = coordinator.hass.loop.call_later(max(0, scope.deadline - monotonic()), self._expire)
            baseline = await coordinator.async_key_activation_review(scope, self._identity, self._guard_device)
            # Validate the offered direction at review time as well as dispatch.
            request = KeyActivationRequest(scope, baseline, not baseline.active, True)
            self._baseline = baseline
            self._step = "key_activation_enable" if request.desired_active else "key_activation_disable"
        except MyVerisureServiceBlockedError:
            return self._end("key_activation_paused")
        except MyVerisureError:
            return self._end("key_activation_unavailable")
        return self._render()

    def _render(self, errors: dict[str, str] | None = None) -> ConfigFlowResult:
        placeholders: dict[str, str] = {}
        data: dict[Any, Any]
        if self._step in _PHONE_STEPS:
            assert self._proof is not None
            options: list[SelectOptionDict] = [{"value": ref, "label": label} for ref, label in self._proof.choices.items()]
            data = {probatio.Required("phone_id"): SelectSelector(SelectSelectorConfig(options=options, mode=SelectSelectorMode.DROPDOWN))}
        elif self._step in _CODE_STEPS:
            data = {probatio.Required("otp_code"): TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD))}
        else:
            assert self._baseline is not None
            alias = json.dumps(self._baseline.alias, ensure_ascii=False)
            literal = "".join("\\" + ch if ch in r"\`*_{}[]()#+-.!<>|~:/" else ch for ch in alias)
            placeholders = {"key_alias": alias, "key_alias_markdown": literal}
            data = {probatio.Required("key_activation_confirm", default=False): bool}
        return self._show_form(step_id=self._step, data_schema=probatio.Schema(data),
                               description_placeholders=placeholders, errors=errors or {})

    async def step(self, step: str, values: dict[str, Any] | None) -> ConfigFlowResult:
        scope, baseline = self._scope, self._baseline
        if scope is None or baseline is None or self._step != step:
            return self._incomplete("key_activation_expired")
        coordinator = self._coordinator
        try:
            coordinator.require_key_activation_scope(scope)
            self._guard_device()
        except ManagementError:
            return self._incomplete("key_activation_expired")
        if self._busy:
            return self._render({"base": "key_activation_busy"})
        if values is None:
            return self._render()
        self._busy = True
        try:
            if step in ("key_activation_enable", "key_activation_disable"):
                if values.get("key_activation_confirm") is not True:
                    return self._render({"key_activation_confirm": "key_activation_confirm_required"})
                request = self._request = KeyActivationRequest(scope, baseline, not baseline.active, True)
                result = await coordinator.async_key_activation_step(request, "apply", self._guard_device)
            else:
                assert self._request is not None and self._proof is not None
                request = self._request
                if step in _PHONE_STEPS:
                    await coordinator.async_key_activation_step(request, "send", self._guard_device, self._proof, values.get("phone_id"))
                    if not self._proof.sms_acknowledged:
                        return self._incomplete("key_activation_sms_unconfirmed")
                    self._step = _PHONE_STEPS[step]
                    return self._render()
                if not is_valid_otp_code(values.get("otp_code")):
                    return self._render({"otp_code": "otp_invalid"})
                result = await coordinator.async_key_activation_step(request, "verify", self._guard_device, self._proof, values["otp_code"])
            if (result is None or result.confirmed_active is not request.desired_active or not result.settings_preserved
                    or result.tracking not in ("not_required", "acknowledged")):
                return self._incomplete("key_activation_unconfirmed")
            return self._end("key_activation_enabled" if request.desired_active else "key_activation_disabled")
        except KeyActivationVerificationRequired as required:
            if self._scope is None:
                required.verification.close()
                return self._end("key_activation_expired")
            self._proof = required.verification
            self._step = "key_activation_tracking_phone" if required.stage == "tracking" else "key_activation_phone"
            return self._render()
        except MyVerisureServiceBlockedError:
            return self._incomplete("key_activation_paused")
        except MyVerisureError:
            return self._incomplete("key_activation_sms_unconfirmed" if step in _PHONE_STEPS else "key_activation_unconfirmed")
        finally:
            self._busy = False
