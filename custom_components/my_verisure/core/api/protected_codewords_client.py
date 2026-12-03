"""Fixed private codeword requests over the entry's paced authenticated transport.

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
from ..application.protected_codewords import (
    CodewordRequest, CodewordsSnapshot, CodewordVerification,
    CodewordVerificationRequired, CodewordWriteAccepted,
)
from . import management_queries as q

_UNCONFIRMED = "The private codeword result requires reconciliation"


def _challenge(payload: Mapping[str, Any], root: str) -> Mapping[str, Any] | None:
    errors = payload.get("errors")
    if not isinstance(errors, list) or len(errors) != 1 or payload.get("data") != {root: None}:
        return None
    error = errors[0]
    if (not isinstance(error, Mapping) or error.get("path", [root]) != [root]
        or error.get("name") != "SecurityError" and error.get("message") != "Unauthorized"):
        return None
    metadata = error.get("data")
    return metadata if isinstance(metadata, Mapping) else None


class ProtectedCodewordsClient:
    """No automatic retries, SMS or readback; the private dialogue owns each step."""

    def __init__(self, wire: Callable[..., Awaitable[object]], clock: Callable[[], float] = monotonic) -> None:
        self._wire, self._clock = wire, clock

    def _guard(self, request: CodewordRequest, guard: Callable[[], None]) -> None:
        guard()
        now = self._clock()
        if not request.scope.opened_at <= now < request.scope.deadline:
            raise ManagementError(_UNCONFIRMED)

    async def _call(self, request: CodewordRequest, query: q.Query, values: Mapping[str, Any], guard: Callable[[], None], security: str | None = None) -> object:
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
        if not isinstance(payload, Mapping) or "errors" in payload or not isinstance(data := payload.get("data"), Mapping) or set(data) != {root} or not isinstance(result := data[root], Mapping):
            raise ManagementError(_UNCONFIRMED)
        return result

    async def request(self, request: CodewordRequest, guard: Callable[[], None]) -> CodewordsSnapshot | CodewordWriteAccepted:
        return await self._request(request, guard, None)

    async def _request(self, request: CodewordRequest, guard: Callable[[], None], security: str | None) -> CodewordsSnapshot | CodewordWriteAccepted:
        query = q.SET_CODEWORD if request.phase == "write" else q.CODEWORDS
        payload = await self._call(request, query, request.variables, guard, security)
        if isinstance(payload, Mapping) and "errors" in payload and security is None:
            metadata = _challenge(payload, request.root)
            if metadata is not None:
                raise CodewordVerificationRequired(CodewordVerification.open(request, metadata, now=self._clock()))
        result = self._result(payload, request.root)
        if request.phase != "write":
            return CodewordsSnapshot.parse(result)
        if result.get("res") != "OK":
            raise ManagementError(_UNCONFIRMED)
        return CodewordWriteAccepted()

    async def send_sms(self, request: CodewordRequest, verification: CodewordVerification, choice: object, guard: Callable[[], None]) -> None:
        try:
            values = verification.start_send(request, choice, now=self._clock())
            payload = await self._call(request, q.SEND_KEY_RENAME_SMS, values, guard)
            if self._result(payload, q.SEND_KEY_RENAME_SMS.root).get("res") != "OK":
                raise ManagementError(_UNCONFIRMED)
            verification.mark_sent(request, now=self._clock())
        except BaseException:
            verification.close()
            raise

    async def verify(self, request: CodewordRequest, verification: CodewordVerification, code: object, guard: Callable[[], None]) -> CodewordsSnapshot | CodewordWriteAccepted:
        security: str | None = verification.start_confirmation(request, code, now=self._clock())
        try:
            return await self._request(request, guard, security)
        finally:
            security = None
            verification.close()
