"""Fixed private terminal reads over the entry's paced authenticated transport.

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
from ..application.trusted_terminals import (
    TerminalRequest, TerminalRoster, TerminalVerification, TerminalVerificationRequired, TerminalInterventionRequired,
)
from . import management_queries as q
from .private_operation_response import ordinary_otp_metadata as _challenge, private_result

_UNCONFIRMED = "The private terminal inventory is unavailable"


class TrustedTerminalsClient:
    """No automatic retries, SMS or readback; the private dialogue owns each step."""

    def __init__(self, wire: Callable[..., Awaitable[object]], clock: Callable[[], float] = monotonic) -> None:
        self._wire, self._clock = wire, clock

    def _guard(self, request: TerminalRequest, guard: Callable[[], None]) -> None:
        guard()
        if not isinstance(request, TerminalRequest):
            raise ManagementError(_UNCONFIRMED)
        now = self._clock()
        if not request.scope.opened_at <= now < request.scope.deadline:
            raise ManagementError(_UNCONFIRMED)

    async def _call(self, request: TerminalRequest, query: q.Query, values: Mapping[str, Any], guard: Callable[[], None], security: str | None = None) -> object:
        try:
            self._guard(request, guard)
            result = await self._wire(query, values, security=security, deadline=request.scope.deadline, guard=guard)
            self._guard(request, guard)
            return result
        except (MyVerisureAuthenticationError, MyVerisureServiceBlockedError, asyncio.CancelledError):
            raise
        except Exception:
            raise ManagementError(_UNCONFIRMED) from None

    @staticmethod
    def _result(payload: object, root: str) -> Mapping[str, Any]:
        result = private_result(payload, root, _UNCONFIRMED)
        if not isinstance(result, Mapping):
            raise ManagementError(_UNCONFIRMED)
        return result

    async def request(self, request: TerminalRequest, guard: Callable[[], None]) -> TerminalRoster:
        return await self._request(request, guard, None)

    async def _request(self, request: TerminalRequest, guard: Callable[[], None], security: str | None) -> TerminalRoster:
        if not isinstance(request, TerminalRequest):
            raise ManagementError(_UNCONFIRMED)
        query = q.TRUSTED_TERMINALS
        payload = await self._call(request, query, request.variables, guard, security)
        if isinstance(payload, Mapping) and "errors" in payload and security is None:
            metadata = _challenge(payload, request.root)
            if metadata is not None:
                kind = metadata.get("auth-type")
                if isinstance(kind, str) and kind.upper() in ("OTP-DEVICE", "OTP-BIOMET") and metadata.get("auth-code") == "10001":
                    raise TerminalInterventionRequired("Continue terminal verification in the official app")
                raise TerminalVerificationRequired(TerminalVerification.open(request, metadata, now=self._clock()))
        result = self._result(payload, request.root)
        return TerminalRoster.parse(result)

    async def send_sms(self, request: TerminalRequest, verification: TerminalVerification, choice: object, guard: Callable[[], None]) -> None:
        try:
            values = verification.start_send(request, choice, now=self._clock())
            payload = await self._call(request, q.SEND_KEY_RENAME_SMS, values, guard)
            if self._result(payload, q.SEND_KEY_RENAME_SMS.root).get("res") != "OK":
                raise ManagementError(_UNCONFIRMED)
            verification.mark_sent(request, now=self._clock())
        except BaseException:
            verification.close()
            raise

    async def verify(self, request: TerminalRequest, verification: TerminalVerification, code: object, guard: Callable[[], None]) -> TerminalRoster:
        security: str | None = verification.start_confirmation(request, code, now=self._clock())
        try:
            return await self._request(request, guard, security)
        finally:
            security = None
            verification.close()
