"""Entry-scoped private visit packets; the dialogue owns acceptance/readback."""

from collections.abc import Callable
from typing import Protocol

from .management import ManagementContext
from .protected_visits import (
    VisitCapacity, VisitRequest, VisitRoster, VisitVerification, VisitWriteAccepted,
)

VisitProviderResult = VisitRoster | VisitCapacity | VisitWriteAccepted


class VisitRepository(Protocol):
    async def visit_request(
        self, context: ManagementContext, request: VisitRequest,
        guard: Callable[[], None],
    ) -> VisitProviderResult: ...

    async def visit_send_sms(
        self, context: ManagementContext, request: VisitRequest,
        verification: VisitVerification, choice: object, guard: Callable[[], None],
    ) -> None: ...

    async def visit_verify(
        self, context: ManagementContext, request: VisitRequest,
        verification: VisitVerification, code: object, guard: Callable[[], None],
    ) -> VisitProviderResult: ...
