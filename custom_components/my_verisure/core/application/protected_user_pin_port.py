"""Private semantic PIN transport; no ordinary service or automation endpoint.

Generated with ha-integration@aurora-smart-home v1.1.0
https://github.com/tonylofgren/aurora-smart-home
"""

from collections.abc import Callable
from typing import Protocol

from .management import ManagementContext
from .protected_user_pin import PinUserCollection, UserPinRequest, UserPinVerification
from .user_pin import PinStatus, UserPinDispatch

PinProviderResult = PinUserCollection | UserPinDispatch | PinStatus


class UserPinRepository(Protocol):
    """The entry's paced authenticated client implements this private port."""

    async def user_pin_request(self, context: ManagementContext, request: UserPinRequest,
                               guard: Callable[[], None]) -> PinProviderResult: ...

    async def user_pin_send_sms(self, context: ManagementContext, request: UserPinRequest,
                               verification: UserPinVerification, choice: object,
                               guard: Callable[[], None]) -> None: ...

    async def user_pin_verify(self, context: ManagementContext, request: UserPinRequest,
                             verification: UserPinVerification, code: object,
                             guard: Callable[[], None]) -> PinProviderResult: ...
