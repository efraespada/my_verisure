"""Private credential operations have no ordinary service or automation port.

Generated with ha-integration@aurora-smart-home v1.1.0
https://github.com/tonylofgren/aurora-smart-home
"""

from collections.abc import Callable
from typing import Protocol

from .management import ManagementContext
from .protected_codewords import (
    CodewordRequest, CodewordsSnapshot, CodewordVerification, CodewordWriteAccepted,
)


class CodewordsRepository(Protocol):
    """The trusted HA private-flow adapter supplies the current authority guard."""

    async def codeword_request(self, context: ManagementContext, request: CodewordRequest, guard: Callable[[], None]) -> CodewordsSnapshot | CodewordWriteAccepted: ...

    async def codeword_send_sms(self, context: ManagementContext, request: CodewordRequest, verification: CodewordVerification, choice: object, guard: Callable[[], None]) -> None: ...

    async def codeword_verify(self, context: ManagementContext, request: CodewordRequest, verification: CodewordVerification, code: object, guard: Callable[[], None]) -> CodewordsSnapshot | CodewordWriteAccepted: ...
