"""Private PIN operation completion, distinct from an unreadable secret value.

Generated with ha-integration@aurora-smart-home v1.1.0
https://github.com/tonylofgren/aurora-smart-home
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable, Mapping
import re
from time import monotonic
from typing import TypeVar, cast

from .exceptions import MyVerisureAuthenticationError, MyVerisureServiceBlockedError
from .legacy_user_pin import LegacyUserPinChange, LegacyUserPinSnapshot
from .management import ManagementContext, ManagementError
from .private_sms import private_time
from .protected_user_pin import (
    PinChange, PinProtocol, PinSnapshot, PinUserCollection, UserPinRequest, UserPinScope,
    UserPinStatusLease, UserPinVerification, UserPinVerificationRequired,
)
from .protected_user_pin_port import UserPinRepository
from .user_pin import PinStatus, UserPinChange, UserPinDispatch, UserPinSnapshot, pin_poll_delay

_UNCONFIRMED = "The private user PIN result requires reconciliation"
_T = TypeVar("_T")


class UserPinDialogue:
    """One fixed PIN intent; no automatic replay after provider acceptance.

    The application owns the status budget and exact packet continuations. The
    entry adapter owns authority, shared serialization and transport pacing.
    Human SMS waiting consumes the original scope lifetime, not active polling
    time. Closing drops all references to the roster, edit and challenge.
    """

    def __init__(self, scope: UserPinScope, mode: str, *,
                 clock: Callable[[], float] = monotonic,
                 sleep: Callable[[float], Awaitable[None]] = asyncio.sleep) -> None:
        if not isinstance(scope, UserPinScope) or not isinstance(mode, str) or mode not in ("read", "change"):
            raise ManagementError("Open a new private user PIN form")
        self.scope, self.mode = scope, mode
        self.state, self.reason = "new", ""
        self.accepted = self.operation_completed = self.preservation_checked = self.busy = False
        self.collection: PinUserCollection | None = None
        self.edit: PinChange | None = None
        self.pending: UserPinRequest | None = None
        self.verification: UserPinVerification | None = None
        self._held_write: tuple[UserPinRequest, UserPinVerification] | None = None
        self._preflight_ticket: UserPinRequest | None = None
        self._status: UserPinStatusLease | None = None
        self.status_attempts = 0
        self._status_remaining = 65.0
        self._clock, self._sleep = clock, sleep

    @property
    def previous_write_sms(self) -> bool:
        return self.state == "code" and self.pending is not None and self._preflight_ticket is self.pending

    def require_live(self) -> None:
        if self.state in ("operation_confirmed", "unconfirmed", "closed"):
            raise ManagementError("Open a new private user PIN form")

    def _finish(self, state: str, reason: str = "") -> None:
        if self.verification is not None:
            self.verification.close()
        if self._held_write is not None:
            self._held_write[1].close()
        self.collection = self.edit = self.pending = self.verification = None
        self._held_write = self._preflight_ticket = self._status = None
        self.state, self.reason = state, reason

    def close(self) -> None:
        self._finish("closed")

    def _fail(self) -> None:
        state = "closed" if self.state == "closed" else "unconfirmed"
        self._finish(state, self.reason or ("readback_unconfirmed" if self.operation_completed else "operation_unconfirmed"))

    def _validate(self, command: str, value: object) -> PinChange | None:
        self.require_live()
        if self.busy:
            raise ManagementError("Another private user PIN step is already in progress")
        if command == "read" and self.state == "new" and value is None:
            return None
        if command == "change" and self.mode == "change" and self.state == "view":
            if not isinstance(value, Mapping) or set(value) != {"user", "pin"} or self.collection is None:
                raise ManagementError("Choose one eligible user PIN")
            original = self.collection.find(value["user"])
            if self.scope.protocol is PinProtocol.DEVICES:
                return UserPinChange(cast(UserPinSnapshot, original), value["pin"], True)
            return LegacyUserPinChange(cast(LegacyUserPinSnapshot, original), value["pin"], False)
        if command == "send" and self.state == "phone" and self.verification is not None:
            if isinstance(value, str) and value in self.verification.choices:
                return None
        if command == "verify" and self.state == "code" and isinstance(value, str) and re.fullmatch(r"[0-9]{6,8}", value) is not None:
            return None
        raise ManagementError("Use the current private user PIN step")

    def _selected(self, users: PinUserCollection) -> PinSnapshot:
        assert self.edit is not None
        identity = (self.edit.original.target.user_id if isinstance(self.edit, LegacyUserPinChange)
                    else self.edit.original.user_id)
        return users.find(identity)

    def _next_status(self, counter: int) -> UserPinRequest:
        if self.status_attempts >= 24:
            raise ManagementError(_UNCONFIRMED)
        return UserPinRequest(self.scope, "status", self.edit, status=self._status, counter=counter)

    def _accept(self, packet: UserPinRequest, result: object) -> UserPinRequest | None:
        if self.pending is not packet:
            raise ManagementError(_UNCONFIRMED)
        if self.verification is not None:
            self.verification.close()
        self.verification, self.pending = None, None
        if packet.phase == "write":
            if not isinstance(result, UserPinDispatch):
                raise ManagementError(_UNCONFIRMED)
            self.accepted = True
            if not result.operation_completed:
                self._status = UserPinStatusLease(packet, result)
                return self._next_status(1)
            self.operation_completed = True
            return UserPinRequest(self.scope, "readback", self.edit)
        if packet.phase == "status":
            if result is PinStatus.WAITING:
                return self._next_status(packet.counter + 1)
            if result is not PinStatus.COMPLETED:
                raise ManagementError(_UNCONFIRMED)
            self.operation_completed = True
            return UserPinRequest(self.scope, "readback", self.edit)
        if not isinstance(result, PinUserCollection) or result.protocol is not self.scope.protocol:
            raise ManagementError(_UNCONFIRMED)
        if packet.phase == "read":
            self.collection, self.state = result, "view"
            return None
        assert self.edit is not None
        if packet.phase == "preflight":
            try:
                current = self._selected(result)
                self.edit.variables(current)
            except ManagementError:
                self.reason = "conflict"
                raise
            if self._held_write is not None:
                self.pending, self.verification = self._held_write
                self._held_write = None
                self._preflight_ticket, self.state = self.pending, "code"
                return None
            return UserPinRequest(self.scope, "write", self.edit, current)
        if not self.operation_completed or not self.edit.preservation_matches(self._selected(result)):
            raise ManagementError(_UNCONFIRMED)
        self.preservation_checked = True
        self._finish("operation_confirmed")
        return None

    async def _budgeted(self, work: Callable[[], Awaitable[_T]], guard: Callable[[], None]) -> _T:
        """Count active status transport and delays, including challenged attempts."""
        guard()
        if self._status_remaining <= 0:
            raise ManagementError(_UNCONFIRMED)
        started = private_time(self._clock(), _UNCONFIRMED)
        try:
            async with asyncio.timeout(self._status_remaining):
                result = await work()
        finally:
            finished = private_time(self._clock(), _UNCONFIRMED)
            if finished < started:
                raise ManagementError(_UNCONFIRMED)
            self._status_remaining -= finished - started
        guard()
        if self._status_remaining <= 0:
            raise ManagementError(_UNCONFIRMED)
        return result

    async def _request(self, packet: UserPinRequest, work: Callable[[], Awaitable[_T]], guard: Callable[[], None]) -> _T:
        if packet.phase != "status":
            return await work()
        if self.status_attempts >= 24:
            raise ManagementError(_UNCONFIRMED)
        self.status_attempts += 1
        return await self._budgeted(work, guard)

    def _challenge(self, error: UserPinVerificationRequired, guard: Callable[[], None]) -> None:
        try:
            guard()
            if self.pending is None or self.pending.phase == "status" and (self.status_attempts >= 24 or self._status_remaining <= 0):
                raise ManagementError(_UNCONFIRMED)
        except BaseException:
            error.verification.close()
            raise
        self.verification, self.state = error.verification, "phone"

    async def _drive(self, packet: UserPinRequest | None, context: ManagementContext, port: UserPinRepository,
                     guard: Callable[[], None], before_write: Callable[[UserPinRequest], Awaitable[None]]) -> None:
        while packet is not None:
            guard()
            self.pending = packet
            current_packet = packet
            if packet.phase == "write":
                await before_write(packet)
                guard()
            if packet.phase == "status":
                await self._budgeted(lambda: self._sleep(pin_poll_delay(current_packet.counter)), guard)
            try:
                result = await self._request(packet, lambda: port.user_pin_request(context, current_packet, guard), guard)
            except UserPinVerificationRequired as error:
                self._challenge(error, guard)
                return
            guard()
            packet = self._accept(packet, result)

    async def execute(self, command: str, context: ManagementContext, port: UserPinRepository,
                      guard: Callable[[], None], before_write: Callable[[UserPinRequest], Awaitable[None]], value: object = None) -> None:
        edit = self._validate(command, value)
        self.busy = True
        try:
            guard()
            if command == "read":
                await self._drive(UserPinRequest(self.scope, "read"), context, port, guard, before_write)
            elif command == "change":
                self.edit, self.collection = edit, None
                await self._drive(UserPinRequest(self.scope, "preflight", edit), context, port, guard, before_write)
            else:
                packet, verification = self.pending, self.verification
                assert packet is not None and verification is not None
                if command == "send":
                    await port.user_pin_send_sms(context, packet, verification, value, guard)
                    guard()
                    if not verification.sms_acknowledged:
                        raise ManagementError(_UNCONFIRMED)
                    self.state = "code"
                else:
                    if packet.phase == "write":
                        assert self.edit is not None
                        if self._preflight_ticket is packet:
                            self._preflight_ticket = None
                        else:
                            preflight = UserPinRequest(self.scope, "preflight", self.edit)
                            try:
                                original = await port.user_pin_request(context, preflight, guard)
                            except UserPinVerificationRequired as error:
                                self._held_write = packet, verification
                                self.pending = preflight
                                self._challenge(error, guard)
                                return
                            guard()
                            if not isinstance(original, PinUserCollection) or original.protocol is not self.scope.protocol:
                                raise ManagementError(_UNCONFIRMED)
                            try:
                                self.edit.variables(self._selected(original))
                            except ManagementError:
                                self.reason = "conflict"
                                raise
                        await before_write(packet)
                        guard()
                    result = await self._request(packet, lambda: port.user_pin_verify(context, packet, verification, value, guard), guard)
                    guard()
                    await self._drive(self._accept(packet, result), context, port, guard, before_write)
        except UserPinVerificationRequired as error:
            error.verification.close()
            self._fail()
            raise ManagementError(_UNCONFIRMED) from None
        except (MyVerisureAuthenticationError, MyVerisureServiceBlockedError, asyncio.CancelledError):
            self._fail()
            raise
        except Exception:
            self._fail()
            raise ManagementError(_UNCONFIRMED) from None
        finally:
            value = None
            self.busy = False
