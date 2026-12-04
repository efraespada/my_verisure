"""Private battery reads over the entry-scoped paced transport.

Generated with ha-integration@aurora-smart-home v1.1.0
https://github.com/tonylofgren/aurora-smart-home
"""

from collections.abc import Callable
from typing import Protocol

from .management import ManagementContext
from .protected_batteries import BatteryDelivery, BatteryHistory, BatteryRequest, BatteryRoster, BatteryVerification

BatteryResult = BatteryRoster | BatteryDelivery | BatteryHistory


class BatteryRepository(Protocol):
    async def battery_request(self, context: ManagementContext, request: BatteryRequest,
                              guard: Callable[[], None]) -> BatteryResult: ...

    async def battery_send_sms(self, context: ManagementContext, request: BatteryRequest,
                               verification: BatteryVerification, choice: object,
                               guard: Callable[[], None]) -> None: ...

    async def battery_verify(self, context: ManagementContext, request: BatteryRequest,
                             verification: BatteryVerification, code: object,
                             guard: Callable[[], None]) -> BatteryResult: ...
