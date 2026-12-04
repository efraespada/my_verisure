"""Private read-only terminal provider boundary, absent from ordinary services.

Generated with ha-integration@aurora-smart-home v1.1.0
https://github.com/tonylofgren/aurora-smart-home
"""

from collections.abc import Callable
from typing import Protocol

from .management import ManagementContext
from .trusted_terminals import TerminalRequest, TerminalRoster, TerminalVerification


class TerminalsRepository(Protocol):
    """The trusted interactive adapter supplies current entry/session authority."""

    async def terminal_request(self, context: ManagementContext, request: TerminalRequest, guard: Callable[[], None]) -> TerminalRoster: ...

    async def terminal_send_sms(self, context: ManagementContext, request: TerminalRequest, verification: TerminalVerification, choice: object, guard: Callable[[], None]) -> None: ...

    async def terminal_verify(self, context: ManagementContext, request: TerminalRequest, verification: TerminalVerification, code: object, guard: Callable[[], None]) -> TerminalRoster: ...
