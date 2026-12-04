"""Private HA selection, review and SMS for one physical key assignment.

Generated with ha-integration@aurora-smart-home v1.1.0
https://github.com/tonylofgren/aurora-smart-home
"""

from __future__ import annotations

import asyncio
from collections import Counter
from collections.abc import Callable
import json
from time import monotonic
from typing import Any, TYPE_CHECKING

import probatio
from homeassistant.config_entries import ConfigFlowResult
from homeassistant.core import callback
from homeassistant.helpers.selector import SelectOptionDict, SelectSelector, SelectSelectorConfig, SelectSelectorMode, TextSelector, TextSelectorConfig, TextSelectorType

from .core.application.exceptions import MyVerisureError, MyVerisureServiceBlockedError
from .core.application.key_assignment import (
    KeyAssignmentRequest, KeyAssignmentReview, KeyAssignmentSms, KeyAssignmentVerificationRequired,
)
from .core.application.management import ManagementError
from .core.application.otp_code_policy import is_valid_otp_code
from .core.application.protected_key_activation import KeyActivationScope
from .keyring import key_assignment_device_allowed, key_device_identity

if TYPE_CHECKING:
    from .coordinator import MyVerisureDataUpdateCoordinator

_SELECT = "key_assignment_user"
_REVIEW = "key_assignment_review"
_PHONE = "key_assignment_phone"
_VERIFY = "key_assignment_verify"
_ROLES = {
    "OWNER": ("Owner", "Propietario"), "ADMIN": ("Administrator", "Administrador"),
    "RESTRICTED": ("Restricted", "Restringido"),
}


def _choice_label(alias: str | None, role: str | None, language: int) -> str | None:
    if not alias or not alias.strip() or role not in _ROLES:
        return None
    return f"{alias.strip()} · {_ROLES[role][language]}"


def _select_field(values: dict[str, str]) -> SelectSelector:
    options: list[SelectOptionDict] = [{"value": ref, "label": label} for ref, label in values.items()]
    return SelectSelector(SelectSelectorConfig(options=options, mode=SelectSelectorMode.DROPDOWN))


def _literal(value: str) -> str:
    return "".join("\\" + ch if ch in r"\`*_{}[]()#+-.!<>|~:/" else ch for ch in value)


class KeyAssignmentConfigFlow:
    """Keep the chosen destination and provider proof private to the HA flow."""

    def __init__(self, coordinator: MyVerisureDataUpdateCoordinator, device_id: str,
                 show_form: Callable[..., ConfigFlowResult], abort: Callable[..., ConfigFlowResult],
                 expire: Callable[[], None]) -> None:
        self._coordinator = coordinator
        self._device_id = device_id
        self._show_form, self._abort, self._expire = show_form, abort, expire
        self._scope: KeyActivationScope | None = None
        self._review: KeyAssignmentReview | None = None
        self._request: KeyAssignmentRequest | None = None
        self._proof: KeyAssignmentSms | None = None
        self._identity: str | None = None
        self._timer: asyncio.TimerHandle | None = None
        self._busy = False
        self._step = _SELECT
        self._choices: dict[str, str] = {}
        self._original_user: str | None = None
        self._destination: str | None = None
        self._destination_ref: str | None = None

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
        self._review = None
        self._request = None
        self._identity = None
        self._choices.clear()
        self._original_user = self._destination = self._destination_ref = None

    def _end(self, reason: str) -> ConfigFlowResult:
        self.close()
        return self._abort(reason=reason)

    def _prepare_labels(self, review: KeyAssignmentReview) -> None:
        language = int(self._coordinator.hass.config.language.split("-")[0] == "es")
        holder = review.user(review.key.owner)
        labels = [_choice_label(user.profile.alias, user.profile.role, language) for user in review.users]
        counts = Counter(label.casefold() for label in labels if label is not None)
        if holder is not None:
            current = _choice_label(holder.profile.alias, holder.profile.role, language)
            if current is None or counts[current.casefold()] != 1:
                raise ManagementError("The key holder is not identifiable in the private review")
            self._original_user = current
        self._choices = {
            ref: label for ref, alias, role in review.choices()
            if (label := _choice_label(alias, role, language)) is not None and counts[label.casefold()] == 1
        }

    async def start(self) -> ConfigFlowResult:
        coordinator = self._coordinator
        if not key_assignment_device_allowed(coordinator, self._device_id):
            return self._end("key_assignment_unavailable")
        self._identity = key_device_identity(coordinator.hass, coordinator.config_entry, self._device_id)
        try:
            self._guard_device()
            assert self._identity is not None
            scope = self._scope = coordinator.open_key_activation_scope()
            self._timer = coordinator.hass.loop.call_later(max(0, scope.deadline - monotonic()), self._expire)
            self._review = await coordinator.async_key_assignment_review(scope, self._identity, self._guard_device)
            self._prepare_labels(self._review)
        except MyVerisureServiceBlockedError:
            return self._end("key_assignment_paused")
        except MyVerisureError:
            return self._end("key_assignment_unavailable")
        if not self._choices:
            return self._end("key_assignment_no_users")
        return self._render()

    def _render(self, errors: dict[str, str] | None = None) -> ConfigFlowResult:
        placeholders: dict[str, str] = {}
        fields: dict[Any, Any]
        if self._step in (_SELECT, _REVIEW):
            assert self._review is not None
            key = self._review.key.label or self._review.key.reference[:8]
            placeholders = {
                "assignment": json.dumps([key, self._original_user, self._destination], ensure_ascii=False),
                "key": _literal(key), "current_user": _literal(self._original_user or "—"),
                "new_user": _literal(self._destination or "—"),
            }
        if self._step == _SELECT:
            fields = {probatio.Required("assignment_user"): _select_field(self._choices)}
        elif self._step == _REVIEW:
            fields = {probatio.Required("assignment_confirm", default=False): bool}
        elif self._step == _PHONE:
            assert self._proof is not None
            fields = {probatio.Required("phone_id"): _select_field(self._proof.choices)}
        else:
            fields = {probatio.Required("otp_code"): TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD))}
        return self._show_form(step_id=self._step, data_schema=probatio.Schema(fields),
                               description_placeholders=placeholders, errors=errors or {})

    async def step(self, step: str, values: dict[str, Any] | None) -> ConfigFlowResult:
        scope, review = self._scope, self._review
        if scope is None or review is None or self._step != step:
            return self._end("key_assignment_expired")
        coordinator = self._coordinator
        try:
            coordinator.require_key_activation_scope(scope)
            self._guard_device()
        except ManagementError:
            return self._end("key_assignment_expired")
        if self._busy:
            return self._render({"base": "key_assignment_busy"})
        if values is None:
            return self._render()
        if step == _SELECT:
            ref = values.get("assignment_user")
            if not isinstance(ref, str) or ref not in self._choices:
                return self._render({"assignment_user": "key_assignment_user_invalid"})
            self._destination = self._choices[ref]
            self._destination_ref = ref
            self._step = _REVIEW
            return self._render()
        self._busy = True
        try:
            request: KeyAssignmentRequest | None
            if step == _REVIEW:
                if values.get("assignment_confirm") is not True:
                    return self._render({"assignment_confirm": "key_assignment_confirm_required"})
                assert self._destination_ref is not None
                request = self._request = KeyAssignmentRequest(scope, review, self._destination_ref, True)
                result = await coordinator.async_key_assignment_step(request, "apply", self._guard_device)
            else:
                request, proof = self._request, self._proof
                assert request is not None and proof is not None
                if step == _PHONE:
                    await coordinator.async_key_assignment_step(request, "send", self._guard_device, proof, values.get("phone_id"))
                    if not proof.sms_acknowledged:
                        return self._end("key_assignment_sms_unconfirmed")
                    self._step = _VERIFY
                    return self._render()
                if not is_valid_otp_code(values.get("otp_code")):
                    return self._render({"otp_code": "otp_invalid"})
                result = await coordinator.async_key_assignment_step(request, "verify", self._guard_device, proof, values["otp_code"])
            return self._end("key_assignment_saved" if result is not None and result.confirmed else "key_assignment_unconfirmed")
        except KeyAssignmentVerificationRequired as required:
            if self._scope is None:
                required.verification.close()
                return self._end("key_assignment_expired")
            self._proof = required.verification
            self._step = _PHONE
            return self._render()
        except MyVerisureServiceBlockedError:
            return self._end("key_assignment_paused")
        except MyVerisureError:
            return self._end("key_assignment_sms_unconfirmed" if step == _PHONE else "key_assignment_unconfirmed")
        finally:
            self._busy = False
