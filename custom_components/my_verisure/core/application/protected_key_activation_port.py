"""Private physical key edit transport port.

Generated with ha-integration@aurora-smart-home v1.1.0
https://github.com/tonylofgren/aurora-smart-home
"""

from collections.abc import Callable
from typing import Protocol

from .key_assignment import KeyAssignmentRequest, KeyAssignmentResult, KeyAssignmentReview, KeyAssignmentSms
from .key_activity import KeyActivityPage
from .management import ManagementContext
from typing import Any
from .protected_key_activation import (
    KeyActivationBaseline, KeyActivationRequest, KeyActivationResult, KeyActivationScope, KeyActivationSms,
)


class ProtectedKeyRepository(Protocol):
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

    async def key_assignment_review(self, context: ManagementContext, scope: KeyActivationScope,
                                    key_ref: object, guard: Callable[[], None]) -> KeyAssignmentReview: ...

    async def key_assignment_apply(self, context: ManagementContext, request: KeyAssignmentRequest,
                                   guard: Callable[[], None]) -> KeyAssignmentResult: ...

    async def key_assignment_send_sms(self, context: ManagementContext, request: KeyAssignmentRequest,
                                      verification: KeyAssignmentSms, choice: object,
                                      guard: Callable[[], None]) -> None: ...

    async def key_assignment_verify(self, context: ManagementContext, request: KeyAssignmentRequest,
                                    verification: KeyAssignmentSms, code: object,
                                    guard: Callable[[], None]) -> KeyAssignmentResult: ...

    async def key_activity(self, context: ManagementContext, scope: KeyActivationScope, key_ref: str,
                           page: KeyActivityPage, guard: Callable[[], None]) -> dict[str, Any]: ...
