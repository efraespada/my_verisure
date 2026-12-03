"""Fixed private PIN protocol requests over an injected entry-scoped transport.

Generated with ha-integration@aurora-smart-home v1.1.0
https://github.com/tonylofgren/aurora-smart-home
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable, Mapping
from time import monotonic

from ..application.exceptions import MyVerisureAuthenticationError, MyVerisureServiceBlockedError
from ..application.management import ManagementError
from ..application.private_sms import private_time
from ..application.protected_user_pin import (
    PinProtocol, PinUserCollection, UserPinRequest, UserPinVerification,
    UserPinVerificationRequired,
)
from ..application.protected_user_pin_port import PinProviderResult
from ..application.user_pin import PinStatus, UserPinDispatch
from . import management_queries as q
from .private_operation_response import ordinary_otp_metadata, private_result

_UNCONFIRMED = "The private user PIN result requires reconciliation"


class ProtectedUserPinClient:
    """One fixed packet at a time; application code owns preflight/poll/readback."""

    def __init__(self, wire: Callable[..., Awaitable[object]], clock: Callable[[], float] = monotonic) -> None:
        self._wire, self._clock = wire, clock

    def _guard(self, request: UserPinRequest, guard: Callable[[], None]) -> None:
        guard()
        if not isinstance(request, UserPinRequest):
            raise ManagementError(_UNCONFIRMED)
        now = private_time(self._clock(), _UNCONFIRMED)
        if not request.scope.opened_at <= now < request.scope.deadline:
            raise ManagementError(_UNCONFIRMED)

    async def _call(self, request: UserPinRequest, query: q.Query,
                    values: Mapping, guard: Callable[[], None], security: str | None = None) -> object:
        try:
            self._guard(request, guard)
            result = await self._wire(query, values, security=security,
                                      deadline=request.scope.deadline, guard=guard)
            self._guard(request, guard)
            return result
        except (MyVerisureAuthenticationError, MyVerisureServiceBlockedError, asyncio.CancelledError):
            raise
        except Exception:
            raise ManagementError(_UNCONFIRMED) from None

    async def request(self, request: UserPinRequest, guard: Callable[[], None]) -> PinProviderResult:
        return await self._request(request, guard, None)

    async def _request(self, request: UserPinRequest, guard: Callable[[], None],
                       security: str | None) -> PinProviderResult:
        if not isinstance(request, UserPinRequest):
            raise ManagementError(_UNCONFIRMED)
        modern = request.scope.protocol is PinProtocol.DEVICES
        if request.phase == "write":
            query = q.SET_USER_PIN if modern else q.SET_LEGACY_USER_PIN
        elif request.phase == "status":
            query = q.USER_PIN_STATUS if modern else q.LEGACY_USER_PIN_STATUS
        else:
            query = q.PIN_USERS if modern else q.LEGACY_PIN_USERS
        payload = await self._call(request, query, request.variables, guard, security)
        if isinstance(payload, Mapping) and "errors" in payload and security is None:
            metadata = ordinary_otp_metadata(payload, request.root)
            if metadata is not None:
                raise UserPinVerificationRequired(UserPinVerification.open(request, metadata, now=self._clock()))
        result = private_result(payload, request.root, _UNCONFIRMED)
        if request.phase == "write":
            return UserPinDispatch.parse(result)
        if request.phase == "status":
            return PinStatus.parse(result)
        return PinUserCollection.parse(request.scope.protocol, result)

    async def send_sms(self, request: UserPinRequest, verification: UserPinVerification,
                       choice: object, guard: Callable[[], None]) -> None:
        try:
            values = verification.start_send(request, choice, now=self._clock())
            payload = await self._call(request, q.SEND_KEY_RENAME_SMS, values, guard)
            result = private_result(payload, q.SEND_KEY_RENAME_SMS.root, _UNCONFIRMED)
            if not isinstance(result, Mapping) or result.get("res") != "OK":
                raise ManagementError(_UNCONFIRMED)
            verification.mark_sent(request, now=self._clock())
        except BaseException:
            verification.close()
            raise

    async def verify(self, request: UserPinRequest, verification: UserPinVerification,
                     code: object, guard: Callable[[], None]) -> PinProviderResult:
        security: str | None = verification.start_confirmation(request, code, now=self._clock())
        try:
            return await self._request(request, guard, security)
        finally:
            security = None
            verification.close()
