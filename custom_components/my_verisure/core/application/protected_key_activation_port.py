"""Private physical key activation transport port.

Generated with ha-integration@aurora-smart-home v1.1.0
https://github.com/tonylofgren/aurora-smart-home
"""

from collections.abc import Callable
from typing import Protocol

from .management import ManagementContext
from .protected_key_activation import (
    KeyActivationBaseline, KeyActivationRequest, KeyActivationResult, KeyActivationScope, KeyActivationSms,
)


class KeyActivationRepository(Protocol):
    """Reuse the entry's authenticated provider and request gate."""

    async def key_activation_review(self, context: ManagementContext, scope: KeyActivationScope,
                                    key_ref: object, guard: Callable[[], None]) -> KeyActivationBaseline: ...

    async def key_activation_apply(self, context: ManagementContext, request: KeyActivationRequest,
                                   guard: Callable[[], None]) -> KeyActivationResult: ...

    async def key_activation_send_sms(self, context: ManagementContext, request: KeyActivationRequest,
                                      verification: KeyActivationSms, choice: object,
                                      guard: Callable[[], None]) -> None: ...

    async def key_activation_verify(self, context: ManagementContext, request: KeyActivationRequest,
                                    verification: KeyActivationSms, code: object,
                                    guard: Callable[[], None]) -> KeyActivationResult: ...
