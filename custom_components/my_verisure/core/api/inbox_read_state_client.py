"""Change one reviewed inbox message over the fixed, paced management wire.

Generated with ha-integration@aurora-smart-home v1.1.0
https://github.com/tonylofgren/aurora-smart-home
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass
from time import monotonic
from typing import Any

from ..application.exceptions import MyVerisureError
from ..application.inbox_read_state import InboxReadRequest, InboxReadVerification, inbox_change_target
from ..application.management import ManagementError
from ..application.management_access import ManagementVerificationRequired
from ..application.private_history import inbox_page
from . import management_queries as q
from .private_operation_response import ordinary_otp_metadata, private_result

_UNCONFIRMED = "Check the inbox message before trying again"
_CLOSED = "Open a new private inbox review"
_OPERATION_SECONDS = 65


@dataclass(frozen=True, repr=False)
class InboxReadReceipt:
    """Always follows acceptance. A missing page means acceptance only."""

    page: dict[str, Any] | None


class InboxReadStateClient:
    """Keep consent, ordinary SMS and recovery in the one-shot private dialogue."""

    def __init__(
        self, wire: Callable[..., Awaitable[object]], request: InboxReadRequest,
        guard: Callable[[], None], clock: Callable[[], float] = monotonic,
    ) -> None:
        self._wire = wire
        self._request = request
        self._guard = guard
        self._clock = clock
        self._verification: InboxReadVerification | None = None
        self._stage = "review"
        self._accepted = False

    @property
    def choices(self) -> dict[str, str]:
        verification = self._verification
        if self._stage != "choose" or verification is None:
            return {}
        try:
            self._guard()
            verification.require_request(self._request, now=self._clock())
            return verification.choices
        except MyVerisureError:
            self.close()
            raise

    def close(self) -> None:
        self._stage = "closed"
        if self._verification is not None:
            self._verification.close()
            self._verification = None

    def _begin(self, stage: str) -> None:
        if self._stage != stage:
            raise ManagementError(_CLOSED)
        self._stage = "busy"

    def _check(self) -> None:
        if self._stage != "busy":
            raise ManagementError(_CLOSED)
        self._guard()
        self._request.scope.require_time(self._clock())

    async def _call(
        self, query: q.Query, values: Mapping[str, Any], *, security: str | None = None,
    ) -> object:
        self._check()
        payload = await self._wire(
            query, values, security=security, guard=self._check, deadline=self._request.scope.deadline,
        )
        self._check()
        return payload

    @staticmethod
    def _challenge(payload: object, query: q.Query) -> Mapping[str, Any] | None:
        if isinstance(payload, Mapping):
            proof = ordinary_otp_metadata(payload, query.root)
            if proof is not None and proof.get("auth-code") == "10001":
                return proof
        return None

    @staticmethod
    def _acknowledged(payload: object, query: q.Query) -> bool:
        result = private_result(payload, query.root, _UNCONFIRMED)
        return isinstance(result, Mapping) and result.get("res") == "OK"

    async def _read(self) -> object:
        payload = await self._call(q.INBOX, self._request.page.variables())
        if self._challenge(payload, q.INBOX) is not None:
            raise ManagementVerificationRequired(sms=False)
        return private_result(payload, q.INBOX.root, _UNCONFIRMED)

    async def _apply(self, security: str | None) -> InboxReadReceipt | None:
        request = self._request
        before = await self._read()
        change = inbox_change_target(before, request, unread=request.expected_unread)
        payload = await self._call(q.SET_INBOX_READ_STATE, change.variables(), security=security)
        if (proof := self._challenge(payload, q.SET_INBOX_READ_STATE)) is not None:
            if security is not None:
                raise ManagementError(_UNCONFIRMED)
            kind = proof.get("auth-type")
            if not isinstance(kind, str) or kind.upper() != "OTP":
                raise ManagementVerificationRequired(sms=False)
            self._verification = InboxReadVerification.open(request, proof, now=self._clock())
            self._stage = "choose"
            return None
        if not self._acknowledged(payload, q.SET_INBOX_READ_STATE):
            raise ManagementError(_UNCONFIRMED)
        self._accepted = True
        try:
            after = await self._read()
            inbox_change_target(after, request, unread=request.desired_unread)
            return InboxReadReceipt(inbox_page(after, request.page, request.scope.installation))
        except MyVerisureError:
            return InboxReadReceipt(None)

    async def _timed_apply(self, security: str | None) -> InboxReadReceipt | None:
        try:
            async with asyncio.timeout(_OPERATION_SECONDS):
                return await self._apply(security)
        except TimeoutError:
            if self._accepted:
                return InboxReadReceipt(None)
            raise ManagementError(_UNCONFIRMED) from None

    async def submit(self) -> InboxReadReceipt | None:
        """Validate one reviewed baseline before sending an unprotected packet."""
        self._begin("review")
        try:
            return await self._timed_apply(None)
        finally:
            if self._stage != "choose":
                self.close()

    async def send_sms(self, choice: object) -> None:
        """Use only the selected destination for the existing mutation challenge."""
        self._begin("choose")
        verification = self._verification
        assert verification is not None
        try:
            async with asyncio.timeout(_OPERATION_SECONDS):
                values = verification.start_send(self._request, choice, now=self._clock())
                reply = await self._call(q.SEND_KEY_RENAME_SMS, values)
                if not self._acknowledged(reply, q.SEND_KEY_RENAME_SMS):
                    raise ManagementError(_UNCONFIRMED)
                verification.mark_sent(self._request, now=self._clock())
                self._stage = "sent"
        except TimeoutError:
            raise ManagementError(_UNCONFIRMED) from None
        finally:
            if self._stage != "sent":
                self.close()

    async def verify(self, code: object) -> InboxReadReceipt:
        """Repeat preflight and submit the originally challenged packet once."""
        self._begin("sent")
        verification = self._verification
        assert verification is not None
        try:
            security = verification.start_confirmation(self._request, code, now=self._clock())
            receipt = await self._timed_apply(security)
            assert receipt is not None
            return receipt
        finally:
            self.close()
