"""Private codeword workflow; accepted writes can proceed only to readback.

Generated with ha-integration@aurora-smart-home v1.1.0
https://github.com/tonylofgren/aurora-smart-home
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable, Mapping
import re

from .exceptions import MyVerisureAuthenticationError, MyVerisureServiceBlockedError
from .management import ManagementContext, ManagementError
from .protected_codewords import (
    CodewordEdit, CodewordRequest, CodewordsScope, CodewordsSnapshot,
    CodewordVerification, CodewordVerificationRequired, CodewordWriteAccepted,
)
from .protected_codewords_port import CodewordsRepository

_UNCONFIRMED = "The private codeword result requires reconciliation"


class CodewordsDialogue:
    """One private intent, no persisted words and no automatic write replay."""

    def __init__(self, scope: CodewordsScope, mode: str) -> None:
        if not isinstance(scope, CodewordsScope) or not isinstance(mode, str) or mode not in ("read", "change"):
            raise ManagementError("Open a new private codeword form")
        self.scope, self.mode = scope, mode
        self.state, self.reason = "new", ""
        self.accepted = self.busy = False
        self.snapshot: CodewordsSnapshot | None = None
        self.edit: CodewordEdit | None = None
        self.pending: CodewordRequest | None = None
        self.verification: CodewordVerification | None = None
        self._held_write: tuple[CodewordRequest, CodewordVerification] | None = None
        self._preflight_ticket: CodewordRequest | None = None

    @property
    def previous_write_sms(self) -> bool:
        return self.state == "code" and self.pending is not None and self._preflight_ticket is self.pending

    def require_live(self) -> None:
        if self.state in ("confirmed", "unconfirmed", "closed"):
            raise ManagementError("Open a new private codeword form")

    def _finish(self, state: str, reason: str = "") -> None:
        if self.verification is not None:
            self.verification.close()
        if self._held_write is not None:
            self._held_write[1].close()
        self.snapshot = self.edit = self.pending = self.verification = None
        self._held_write = self._preflight_ticket = None
        self.state, self.reason = state, reason

    def close(self) -> None:
        self._finish("closed")

    def _fail(self) -> None:
        state = "closed" if self.state == "closed" else "unconfirmed"
        self._finish(state, self.reason or ("readback_unconfirmed" if self.accepted else "unconfirmed"))

    def _validate(self, command: str, value: object) -> CodewordEdit | None:
        self.require_live()
        if self.busy:
            raise ManagementError("Another private codeword step is already in progress")
        if command == "read" and self.state == "new" and value is None:
            return None
        if command == "change" and self.mode == "change" and self.state == "view":
            if not isinstance(value, Mapping) or set(value) != {"kind", "word"}:
                raise ManagementError("Choose one codeword to change")
            return CodewordEdit.prepare(self.snapshot, value["kind"], value["word"])
        if command == "send" and self.state == "phone" and self.verification is not None:
            if isinstance(value, str) and value in self.verification.choices:
                return None
        if command == "verify" and self.state == "code" and isinstance(value, str) and re.fullmatch(r"[0-9]{6,8}", value) is not None:
            return None
        raise ManagementError("Use the current private codeword step")

    def _accept(self, packet: CodewordRequest, result: object) -> CodewordRequest | None:
        if self.pending is not packet:
            raise ManagementError(_UNCONFIRMED)
        if self.verification is not None:
            self.verification.close()
        self.verification, self.pending = None, None
        if packet.phase == "write":
            if not isinstance(result, CodewordWriteAccepted):
                raise ManagementError(_UNCONFIRMED)
            self.accepted = True
            return CodewordRequest(self.scope, "readback", self.edit)
        if not isinstance(result, CodewordsSnapshot):
            raise ManagementError(_UNCONFIRMED)
        if packet.phase == "read":
            self.snapshot, self.state = result, "view"
            return None
        assert self.edit is not None
        if packet.phase == "preflight":
            try:
                patch = self.edit.mutation_input(result)
            except ManagementError:
                self.reason = "conflict"
                raise
            if self._held_write is not None:
                self.pending, self.verification = self._held_write
                self._held_write = None
                self._preflight_ticket, self.state = self.pending, "code"
                return None
            if patch:
                return CodewordRequest(self.scope, "write", self.edit, result)
        elif not self.edit.confirmed(result):
            raise ManagementError(_UNCONFIRMED)
        self._finish("confirmed")
        return None

    async def _drive(self, packet: CodewordRequest | None, context: ManagementContext, port: CodewordsRepository, guard: Callable[[], None], before_write: Callable[[CodewordRequest], Awaitable[None]]) -> None:
        while packet is not None:
            guard()
            self.pending = packet
            if packet.phase == "write":
                await before_write(packet)
                guard()
            try:
                result = await port.codeword_request(context, packet, guard)
            except CodewordVerificationRequired as error:
                try:
                    guard()
                except BaseException:
                    error.verification.close()
                    raise
                self.verification, self.state = error.verification, "phone"
                return
            guard()
            packet = self._accept(packet, result)

    async def execute(self, command: str, context: ManagementContext, port: CodewordsRepository, guard: Callable[[], None], before_write: Callable[[CodewordRequest], Awaitable[None]], value: object = None) -> None:
        edit = self._validate(command, value)
        self.busy = True
        try:
            guard()
            if command == "read":
                await self._drive(CodewordRequest(self.scope, "read"), context, port, guard, before_write)
            elif command == "change":
                self.edit = edit
                await self._drive(CodewordRequest(self.scope, "preflight", edit), context, port, guard, before_write)
            else:
                packet, verification = self.pending, self.verification
                assert packet is not None and verification is not None
                if command == "send":
                    await port.codeword_send_sms(context, packet, verification, value, guard)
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
                            preflight = CodewordRequest(self.scope, "preflight", self.edit)
                            try:
                                original = await port.codeword_request(context, preflight, guard)
                            except CodewordVerificationRequired as error:
                                try:
                                    guard()
                                except BaseException:
                                    error.verification.close()
                                    raise
                                self._held_write = packet, verification
                                self.pending, self.verification, self.state = preflight, error.verification, "phone"
                                return
                            guard()
                            try:
                                self.edit.mutation_input(original)
                            except ManagementError:
                                self.reason = "conflict"
                                raise
                        await before_write(packet)
                        guard()
                    result = await port.codeword_verify(context, packet, verification, value, guard)
                    guard()
                    await self._drive(self._accept(packet, result), context, port, guard, before_write)
        except CodewordVerificationRequired as error:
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
