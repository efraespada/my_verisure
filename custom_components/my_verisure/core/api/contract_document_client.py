"""Use the fixed VDoc request through the installation's paced provider lane."""

import asyncio
from collections.abc import Awaitable, Callable, Mapping
from time import monotonic
from typing import Any

from ..application.contract_document import (
    CONTRACT_UNAVAILABLE, ContractRequest, ContractVerification, ContractVerificationRequired,
)
from ..application.management import ManagementError
from ..application.management_access import ManagementVerificationRequired
from ..application.private_pdf import private_pdf_contents
from . import management_queries as q
from .private_operation_response import ordinary_otp_metadata, private_result


class ContractDocumentClient:
    def __init__(self, wire: Callable[..., Awaitable[object]], clock: Callable[[], float] = monotonic) -> None:
        self._wire = wire
        self._clock = clock

    async def _call(
        self, request: ContractRequest, query: q.Query, values: Mapping[str, Any],
        guard: Callable[[], None], security: str | None = None,
    ) -> object:
        def current() -> None:
            guard()
            request.require_time(self._clock())

        current()
        try:
            async with asyncio.timeout(65):
                result = await self._wire(query, values, security=security, guard=current, deadline=request.scope.deadline)
        except TimeoutError:
            raise ManagementError(CONTRACT_UNAVAILABLE) from None
        current()
        return result

    async def read(
        self, request: ContractRequest, guard: Callable[[], None], security: str | None = None,
    ) -> bytes | None:
        query = q.VDOC_CONTRACT
        payload = await self._call(request, query, {}, guard, security)
        if security is None and isinstance(payload, Mapping):
            metadata = ordinary_otp_metadata(payload, query.root)
            if metadata and metadata.get("auth-code") == "10001":
                try:
                    proof = ContractVerification.open(request, metadata, now=self._clock())
                except ManagementError:
                    raise ManagementVerificationRequired(sms=False) from None
                raise ContractVerificationRequired(proof)
        value = private_result(payload, query.root, CONTRACT_UNAVAILABLE)
        if isinstance(value, Mapping) and "data" in value and value["data"] in (None, ""):
            return None
        return await asyncio.to_thread(private_pdf_contents, value, CONTRACT_UNAVAILABLE)

    async def send(
        self, request: ContractRequest, proof: ContractVerification, choice: str, guard: Callable[[], None],
    ) -> None:
        try:
            guard()
            values = proof.start_send(request, choice, now=self._clock())
            query = q.SEND_CONTRACT_SMS
            payload = await self._call(request, query, values, guard)
            value = private_result(payload, query.root, CONTRACT_UNAVAILABLE)
            if not isinstance(value, Mapping) or value.get("res") != "OK":
                raise ManagementError(CONTRACT_UNAVAILABLE)
            proof.mark_sent(request, now=self._clock())
        except BaseException:
            proof.close()
            raise

    async def verify(
        self, request: ContractRequest, proof: ContractVerification, code: str, guard: Callable[[], None],
    ) -> bytes | None:
        guard()
        security: str | None = proof.start_confirmation(request, code, now=self._clock())
        try:
            return await self.read(request, guard, security)
        finally:
            proof.close()
            security = None
