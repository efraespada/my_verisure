"""One fixed field-visit packet over the entry's paced authenticated transport."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable, Mapping
from time import monotonic
from typing import Any

from ..application.exceptions import (
    MyVerisureAuthenticationError, MyVerisureServiceBlockedError,
)
from ..application.management import ManagementError
from ..application.private_sms import private_time
from ..application.protected_visits import (
    VisitCapacity, VisitInterventionRequired, VisitRequest, VisitRoster,
    VisitVerification, VisitVerificationRequired, VisitWriteAccepted,
)
from ..application.protected_visits_port import VisitProviderResult
from . import management_queries as q
from .private_operation_response import ordinary_otp_metadata, private_result

_UNCONFIRMED = "The private maintenance result requires reconciliation"
_QUERIES = {
    "xSListAppointment": q.MAINTENANCE,
    "xSAppointmentCapacity": q.MAINTENANCE_SLOTS,
    "xSScheduleAppointment": q.SCHEDULE_MAINTENANCE,
    "xSCancelAppointment": q.CANCEL_MAINTENANCE,
}


class ProtectedVisitsClient:
    def __init__(
        self, wire: Callable[..., Awaitable[object]],
        clock: Callable[[], float] = monotonic,
    ) -> None:
        self._wire, self._clock = wire, clock

    def _guard(self, request: VisitRequest, guard: Callable[[], None]) -> None:
        guard()
        if not isinstance(request, VisitRequest):
            raise ManagementError(_UNCONFIRMED)
        now = private_time(self._clock(), _UNCONFIRMED)
        if not request.scope.opened_at <= now < request.scope.deadline:
            raise ManagementError(_UNCONFIRMED)

    async def _call(
        self, request: VisitRequest, query: q.Query, values: Mapping[str, Any],
        guard: Callable[[], None], security: str | None = None,
    ) -> object:
        try:
            self._guard(request, guard)
            result = await self._wire(
                query, values, security=security,
                deadline=request.scope.deadline, guard=guard,
            )
            self._guard(request, guard)
            return result
        except (
            MyVerisureAuthenticationError, MyVerisureServiceBlockedError,
            asyncio.CancelledError,
        ):
            raise
        except Exception:
            raise ManagementError(_UNCONFIRMED) from None

    async def request(
        self, request: VisitRequest, guard: Callable[[], None],
    ) -> VisitProviderResult:
        return await self._request(request, guard, None)

    async def _request(
        self, request: VisitRequest, guard: Callable[[], None], security: str | None,
    ) -> VisitProviderResult:
        if not isinstance(request, VisitRequest):
            raise ManagementError(_UNCONFIRMED)
        values = request.variables
        payload = await self._call(request, _QUERIES[request.root], values, guard, security)
        if isinstance(payload, Mapping) and "errors" in payload and security is None:
            metadata = ordinary_otp_metadata(payload, request.root)
            if metadata is not None:
                kind = metadata.get("auth-type")
                if (
                    isinstance(kind, str) and kind.upper() in ("OTP-DEVICE", "OTP-BIOMET")
                    and metadata.get("auth-code") == "10001"
                ):
                    raise VisitInterventionRequired("Continue maintenance verification in the official app")
                raise VisitVerificationRequired(
                    VisitVerification.open(request, metadata, now=self._clock()),
                )
        result = private_result(payload, request.root, _UNCONFIRMED)
        if request.phase == "write":
            if not isinstance(result, Mapping) or result.get("res") != "OK":
                raise ManagementError(_UNCONFIRMED)
            return VisitWriteAccepted(request.scope)
        if request.phase in ("capacity", "preflight_slots"):
            assert request.original is not None
            return VisitCapacity.parse(request.scope, request.original, values["dateFrom"], result)
        return VisitRoster.parse(request.scope, result)

    async def send_sms(
        self, request: VisitRequest, verification: VisitVerification,
        choice: object, guard: Callable[[], None],
    ) -> None:
        if not isinstance(verification, VisitVerification):
            raise ManagementError(_UNCONFIRMED)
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

    async def verify(
        self, request: VisitRequest, verification: VisitVerification,
        code: object, guard: Callable[[], None],
    ) -> VisitProviderResult:
        if not isinstance(verification, VisitVerification):
            raise ManagementError(_UNCONFIRMED)
        security: str | None = verification.start_confirmation(request, code, now=self._clock())
        try:
            return await self._request(request, guard, security)
        finally:
            security = None
            verification.close()
