"""One on-demand terminal read with acknowledged request-bound ordinary SMS.

Generated with ha-integration@aurora-smart-home v1.1.0
https://github.com/tonylofgren/aurora-smart-home
"""

from __future__ import annotations

from collections.abc import Callable
import re

from .management import ManagementContext, ManagementError
from .trusted_terminals import TerminalRequest, TerminalRoster, TerminalScope, TerminalVerification, TerminalVerificationRequired
from .trusted_terminals_port import TerminalsRepository


class TerminalDialogue:
    """Release all private metadata and proof on any terminal outcome or close."""

    def __init__(self, scope: TerminalScope) -> None:
        if not isinstance(scope, TerminalScope):
            raise ManagementError("Open a new private terminal form")
        self.scope = scope
        self.state = "new"
        self.busy = False
        self.roster: TerminalRoster | None = None
        self.pending: TerminalRequest | None = None
        self.verification: TerminalVerification | None = None

    def require_live(self) -> None:
        if self.state == "closed":
            raise ManagementError("Open a new private terminal form")

    def close(self) -> None:
        if self.verification is not None:
            self.verification.close()
        self.pending = self.verification = self.roster = None
        self.state = "closed"

    async def execute(self, command: str, context: ManagementContext, repository: TerminalsRepository,
                      guard: Callable[[], None], value: object = None) -> None:
        self.require_live()
        if self.busy:
            raise ManagementError("Another private terminal step is already in progress")
        reading = command == "read" and self.state == "new" and value is None
        sending = command == "send" and self.state == "phone" and self.verification is not None and isinstance(value, str) and value in self.verification.choices
        verifying = command == "verify" and self.state == "code" and isinstance(value, str) and re.fullmatch(r"[0-9]{6,8}", value) is not None
        if not (reading or sending or verifying):
            raise ManagementError("Use the current private terminal step")
        self.busy = True
        try:
            guard()
            if reading:
                self.pending = TerminalRequest(self.scope)
            packet = self.pending
            assert packet is not None
            try:
                if reading:
                    result: object = await repository.terminal_request(context, packet, guard)
                elif sending:
                    assert self.verification is not None
                    await repository.terminal_send_sms(context, packet, self.verification, value, guard)
                    result = None
                else:
                    assert self.verification is not None
                    result = await repository.terminal_verify(context, packet, self.verification, value, guard)
            except TerminalVerificationRequired as challenge:
                proof = challenge.verification
                try:
                    guard()
                    self.require_live()
                    if not reading or not isinstance(proof, TerminalVerification) or proof._request is not packet:
                        raise ManagementError("The private terminal inventory is unavailable")
                    self.verification, self.state = proof, "phone"
                    return
                except BaseException:
                    proof.close()
                    raise
            guard()
            self.require_live()
            if sending:
                assert self.verification is not None
                if not self.verification.sms_acknowledged:
                    raise ManagementError("Verisure did not acknowledge SMS delivery")
                self.state = "code"
                return
            if not isinstance(result, TerminalRoster) or self.pending is not packet:
                raise ManagementError("The private terminal inventory is unavailable")
            if self.verification is not None:
                self.verification.close()
            self.verification = self.pending = None
            self.roster, self.state = result, "view"
        except BaseException:
            self.close()
            raise
        finally:
            self.busy = False
            value = None
