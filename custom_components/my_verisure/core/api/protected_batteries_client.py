"""Fixed battery observation packets; no physical or shipping mutations.

Generated with ha-integration@aurora-smart-home v1.1.0
https://github.com/tonylofgren/aurora-smart-home
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable, Mapping
from time import monotonic
from typing import Any

from ..application.exceptions import MyVerisureAuthenticationError, MyVerisureServiceBlockedError
from ..application.management import ManagementError
from ..application.private_sms import private_time
from ..application.protected_batteries import (
    BatteryDelivery, BatteryHistory, BatteryInterventionRequired, BatteryRequest,
    BatteryRoster, BatteryVerification, BatteryVerificationRequired,
)
from ..application.protected_batteries_port import BatteryResult
from . import management_queries as q
from .private_operation_response import ordinary_otp_metadata, private_result

_UNAVAILABLE = 'The private battery observation is unavailable'
_QUERIES = {
    'xSDiyList': q.BATTERY_OVERVIEW,
    'xSDiyGetBatteriesTracking': q.BATTERY_DELIVERY,
    'xSDiyGetBatteriesTrackingDetails': q.BATTERY_DELIVERY_HISTORY,
}


class ProtectedBatteriesClient:
    def __init__(self, wire: Callable[..., Awaitable[object]], clock: Callable[[], float] = monotonic) -> None:
        self._wire, self._clock = wire, clock

    def _guard(self, request: BatteryRequest, guard: Callable[[], None]) -> None:
        guard()
        if not isinstance(request, BatteryRequest):
            raise ManagementError(_UNAVAILABLE)
        now = private_time(self._clock(), _UNAVAILABLE)
        if not request.scope.opened_at <= now < request.scope.deadline:
            raise ManagementError(_UNAVAILABLE)

    async def _call(self, request: BatteryRequest, query: q.Query, values: Mapping[str, Any],
                    guard: Callable[[], None], security: str | None = None) -> object:
        try:
            self._guard(request, guard)
            result = await self._wire(query, values, security=security, deadline=request.scope.deadline, guard=guard)
            self._guard(request, guard)
            return result
        except (MyVerisureAuthenticationError, MyVerisureServiceBlockedError, asyncio.CancelledError):
            raise
        except Exception:
            raise ManagementError(_UNAVAILABLE) from None

    async def request(self, request: BatteryRequest, guard: Callable[[], None]) -> BatteryResult:
        return await self._request(request, guard, None)

    async def _request(self, request: BatteryRequest, guard: Callable[[], None], security: str | None) -> BatteryResult:
        if not isinstance(request, BatteryRequest):
            raise ManagementError(_UNAVAILABLE)
        payload = await self._call(request, _QUERIES[request.root], request.variables, guard, security)
        if isinstance(payload, Mapping) and 'errors' in payload and security is None:
            metadata = ordinary_otp_metadata(payload, request.root)
            if metadata is not None and metadata.get('auth-code') == '10001':
                kind = metadata.get('auth-type')
                if not isinstance(kind, str) or kind.upper() != 'OTP':
                    raise BatteryInterventionRequired('Continue battery verification in the official app')
                raise BatteryVerificationRequired(BatteryVerification.open(request, metadata, now=self._clock()))
        result = private_result(payload, request.root, _UNAVAILABLE)
        if request.phase == 'delivery':
            return BatteryDelivery.parse(request, result)
        if request.phase == 'history':
            return BatteryHistory.parse(request, result)
        return BatteryRoster.parse(request.scope, result)

    async def send_sms(self, request: BatteryRequest, verification: BatteryVerification,
                       choice: object, guard: Callable[[], None]) -> None:
        if not isinstance(verification, BatteryVerification):
            raise ManagementError(_UNAVAILABLE)
        try:
            values = verification.start_send(request, choice, now=self._clock())
            payload = await self._call(request, q.SEND_KEY_RENAME_SMS, values, guard)
            result = private_result(payload, q.SEND_KEY_RENAME_SMS.root, _UNAVAILABLE)
            if not isinstance(result, Mapping) or result.get('res') != 'OK':
                raise ManagementError(_UNAVAILABLE)
            verification.mark_sent(request, now=self._clock())
        except BaseException:
            verification.close()
            raise

    async def verify(self, request: BatteryRequest, verification: BatteryVerification,
                     code: object, guard: Callable[[], None]) -> BatteryResult:
        if not isinstance(verification, BatteryVerification):
            raise ManagementError(_UNAVAILABLE)
        security: str | None = verification.start_confirmation(request, code, now=self._clock())
        try:
            return await self._request(request, guard, security)
        finally:
            security = code = None
            verification.close()
