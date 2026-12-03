"""Private battery reads with fresh source admission around SMS waiting.

Generated with ha-integration@aurora-smart-home v1.1.0
https://github.com/tonylofgren/aurora-smart-home
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable, Mapping
import re
from time import monotonic

from .exceptions import MyVerisureAuthenticationError, MyVerisureServiceBlockedError
from .management import ManagementContext, ManagementError
from .protected_batteries import (
    BatteryDelivery, BatteryHistory, BatteryInterventionRequired, BatteryRequest,
    BatteryRoster, BatteryScope, BatterySnapshot, BatteryVerification, BatteryVerificationRequired,
)
from .protected_batteries_port import BatteryRepository

_UNAVAILABLE = 'The private battery observation is unavailable'


class BatteryDialogue:
    def __init__(self, scope: BatteryScope, *, clock: Callable[[], float] = monotonic) -> None:
        if not isinstance(scope, BatteryScope):
            raise ManagementError('Open a new private battery form')
        self.scope, self._clock = scope, clock
        self.state, self.busy = 'new', False
        self.collection: BatteryRoster | None = None
        self.selected: BatterySnapshot | None = None
        self.observation: BatteryDelivery | BatteryHistory | None = None
        self.pending: BatteryRequest | None = None
        self.verification: BatteryVerification | None = None
        self._held_read: tuple[BatteryRequest, BatteryVerification] | None = None

    @property
    def requires_resource_code(self) -> bool:
        return self._held_read is not None

    def require_live(self) -> None:
        if self.state in ('closed', 'unavailable', 'intervention_required'):
            raise ManagementError('Open a new private battery form')

    def _finish(self, state: str) -> None:
        if self.verification is not None:
            self.verification.close()
        if self._held_read is not None:
            self._held_read[1].close()
        self.collection = self.selected = self.observation = None
        self.pending = self.verification = self._held_read = None
        self.state = state

    def close(self) -> None:
        self._finish('closed')

    def _validate(self, command: str, value: object) -> object:
        self.require_live()
        if self.busy:
            raise ManagementError('Another private battery step is already in progress')
        if command == 'read' and self.state in ('new', 'list', 'view', 'delivery', 'history') and value is None:
            return BatteryRequest(self.scope, 'list')
        if command == 'select' and self.state == 'list' and self.collection is not None and self.collection.tasks is not None:
            if isinstance(value, str) and re.fullmatch(r'0|[1-9][0-9]{0,2}', value) and int(value) < len(self.collection.tasks):
                return self.collection.tasks[int(value)]
        if command == 'back' and self.state in ('view', 'delivery', 'history') and value is None:
            return None
        if command in ('delivery', 'history') and self.state == 'view' and value is None and self.collection is not None and self.collection.eligible(self.selected):
            return BatteryRequest(self.scope, 'check', self.selected, command)
        if command == 'send' and self.state == 'phone' and self.verification is not None:
            if isinstance(value, str) and value in self.verification.choices:
                return None
        if command == 'verify' and self.state == 'code':
            if self.requires_resource_code:
                if isinstance(value, Mapping) and set(value) == {'code', 'resource_code'} and all(isinstance(value[k], str) and re.fullmatch(r'[0-9]{6,8}', value[k]) for k in value):
                    return value['code'], value['resource_code']
            elif isinstance(value, str) and re.fullmatch(r'[0-9]{6,8}', value):
                return value, value if self.pending is not None and self.pending.phase in ('delivery', 'history') else None
        raise ManagementError('Use the current private battery step')

    def _accept(self, packet: BatteryRequest, result: object) -> BatteryRequest | None:
        if self.pending is not packet or not isinstance(result, (BatteryRoster, BatteryDelivery, BatteryHistory)) or result.scope is not self.scope:
            raise ManagementError(_UNAVAILABLE)
        if self.verification is not None:
            self.verification.close()
        self.pending = self.verification = None
        if packet.phase in ('list', 'check', 'recheck'):
            if not isinstance(result, BatteryRoster):
                raise ManagementError(_UNAVAILABLE)
            self.collection = result
            if packet.phase == 'list':
                self.selected = self.observation = None
                self.state = 'list'
                return None
            assert packet.original is not None
            selected = result.find(str(packet.original.identity))
            if not result.eligible(selected):
                raise ManagementError(_UNAVAILABLE)
            assert isinstance(selected, BatterySnapshot)
            self.selected = selected
            if packet.phase == 'recheck':
                if self._held_read is None:
                    raise ManagementError(_UNAVAILABLE)
                original, proof = self._held_read
                if original.phase != packet.target or original.variables != {'maintenanceId': selected.identity}:
                    raise ManagementError(_UNAVAILABLE)
                self._held_read = None
                self.pending, self.verification, self.state = original, proof, 'code'
                return None
            return BatteryRequest(self.scope, str(packet.target), selected)
        expected = BatteryDelivery if packet.phase == 'delivery' else BatteryHistory
        if not isinstance(result, expected) or packet.original is None or result.identity != packet.original.identity:
            raise ManagementError(_UNAVAILABLE)
        assert isinstance(result, (BatteryDelivery, BatteryHistory))
        self.observation, self.state = result, packet.phase
        return None

    def _challenge(self, error: BatteryVerificationRequired, guard: Callable[[], None]) -> None:
        try:
            guard()
            if self.pending is None or not isinstance(error.verification, BatteryVerification):
                raise ManagementError(_UNAVAILABLE)
            error.verification.require_request(self.pending, now=self._clock())
        except BaseException:
            error.verification.close()
            raise
        self.verification, self.state = error.verification, 'phone'

    async def _drive(self, packet: BatteryRequest | None, context: ManagementContext,
                     port: BatteryRepository, guard: Callable[[], None]) -> None:
        while packet is not None:
            guard()
            self.pending = packet
            try:
                result = await port.battery_request(context, packet, guard)
            except BatteryVerificationRequired as error:
                self._challenge(error, guard)
                return
            guard()
            packet = self._accept(packet, result)

    async def _replay(self, code: object, context: ManagementContext, port: BatteryRepository,
                      guard: Callable[[], None]) -> None:
        packet, proof = self.pending, self.verification
        if code is None or packet is None or proof is None or packet.phase not in ('delivery', 'history'):
            raise ManagementError(_UNAVAILABLE)
        try:
            result = await port.battery_verify(context, packet, proof, code, guard)
            guard()
            self._accept(packet, result)
        finally:
            code = None

    async def execute(self, command: str, context: ManagementContext, port: BatteryRepository,
                      guard: Callable[[], None], value: object = None) -> None:
        prepared = self._validate(command, value)
        read_code = resource_code = None
        self.busy = True
        try:
            guard()
            if command in ('read', 'delivery', 'history'):
                assert isinstance(prepared, BatteryRequest)
                self.observation = None
                await self._drive(prepared, context, port, guard)
            elif command == 'select':
                assert isinstance(prepared, BatterySnapshot)
                self.selected, self.state = prepared, 'view'
            elif command == 'back':
                self.selected = self.observation = None
                self.state = 'list'
            else:
                packet, proof = self.pending, self.verification
                assert packet is not None and proof is not None
                if command == 'send':
                    await port.battery_send_sms(context, packet, proof, value, guard)
                    guard()
                    if not proof.sms_acknowledged:
                        raise ManagementError(_UNAVAILABLE)
                    self.state = 'code'
                else:
                    assert isinstance(prepared, tuple)
                    read_code, resource_code = prepared
                    if packet.phase in ('delivery', 'history'):
                        self._held_read = packet, proof
                        self.verification = None
                        await self._drive(BatteryRequest(self.scope, 'recheck', packet.original, packet.phase), context, port, guard)
                    else:
                        result = await port.battery_verify(context, packet, proof, read_code, guard)
                        guard()
                        await self._drive(self._accept(packet, result), context, port, guard)
                    if self.state == 'code' and self.pending is not None and self.pending.phase in ('delivery', 'history'):
                        await self._replay(resource_code, context, port, guard)
        except BatteryInterventionRequired:
            self._finish('intervention_required')
            raise
        except BatteryVerificationRequired as error:
            error.verification.close()
            self._finish('unavailable')
            raise ManagementError(_UNAVAILABLE) from None
        except (MyVerisureAuthenticationError, MyVerisureServiceBlockedError, asyncio.CancelledError):
            self._finish('closed' if self.state == 'closed' else 'unavailable')
            raise
        except Exception:
            self._finish('closed' if self.state == 'closed' else 'unavailable')
            raise ManagementError(_UNAVAILABLE) from None
        finally:
            prepared = value = read_code = resource_code = None
            self.busy = False
