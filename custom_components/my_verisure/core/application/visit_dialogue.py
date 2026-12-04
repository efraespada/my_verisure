"""Private field visits: explicit review, fresh admission and one accepted write."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable, Mapping
import re
from time import monotonic
from typing import Any

from .exceptions import MyVerisureAuthenticationError, MyVerisureServiceBlockedError
from .maintenance import CANCELLATION_REASONS, appointment_date, appointment_reference
from .management import ManagementAction, ManagementContext, ManagementError
from .protected_visits import (
    VisitCapacity, VisitChange, VisitInterventionRequired, VisitRequest, VisitRoster,
    VisitScope, VisitSnapshot, VisitVerification, VisitVerificationRequired,
    VisitWriteAccepted,
)
from .protected_visits_port import VisitRepository

_UNCONFIRMED = "The private maintenance result requires reconciliation"


class VisitDialogue:
    """Human waiting releases the entry lock but retains the original deadline.

    The coordinator supplies a fresh owner guard and shared serialization. Each
    failed packet owns its own proof. Opening/choosing/reviewing never books.
    """

    def __init__(self, scope: VisitScope, *, clock: Callable[[], float] = monotonic) -> None:
        if not isinstance(scope, VisitScope):
            raise ManagementError("Open a new private maintenance form")
        self.scope, self._clock = scope, clock
        self.state, self.reason = "new", ""
        self.busy = self.accepted = self.confirmed = self.changed = False
        self.collection: VisitRoster | None = None
        self.selected: VisitSnapshot | None = None
        self.capacity: VisitCapacity | None = None
        self.draft: dict[str, Any] | None = None
        self.edit: VisitChange | None = None
        self.pending: VisitRequest | None = None
        self.verification: VisitVerification | None = None
        self._held_write: tuple[VisitRequest, VisitVerification] | None = None

    @property
    def requires_write_code(self) -> bool:
        """Nested proof needs the separately acknowledged original write code too."""
        return self._held_write is not None

    def require_live(self) -> None:
        if self.state in ("confirmed", "unconfirmed", "intervention_required", "closed"):
            raise ManagementError("Open a new private maintenance form")

    def _finish(self, state: str, reason: str = "") -> None:
        if self.verification is not None:
            self.verification.close()
        if self._held_write is not None:
            self._held_write[1].close()
        self.collection = self.selected = self.capacity = self.draft = None
        self.edit = self.pending = self.verification = None
        self._held_write = None
        self.state, self.reason = state, reason

    def close(self) -> None:
        self._finish("closed")

    def _fail(self) -> None:
        state = "closed" if self.state == "closed" else "unconfirmed"
        self._finish(state, self.reason or ("readback_unconfirmed" if self.accepted else "operation_unconfirmed"))

    def _visit(self, value: object) -> VisitSnapshot:
        if self.collection is None or not isinstance(value, str):
            raise ManagementError("Select one observed maintenance visit")
        selected = self.collection.find(value)
        if selected is None or selected.revision(self.scope.installation_id) is None:
            raise ManagementError("Select one readable eligible maintenance visit")
        return selected

    def offers(self) -> tuple[tuple[str, str], ...]:
        if self.capacity is None:
            return ()
        return (*(self.capacity.high or ()), *(self.capacity.low or ()))

    def _validate(self, command: str, value: object) -> object:
        self.require_live()
        if self.busy:
            raise ManagementError("Another private maintenance step is already in progress")
        if command == "read" and self.state in ("new", "view") and value is None:
            return VisitRequest(self.scope, "read")
        if command == "back" and self.state in ("slots", "review") and value is None:
            return None
        if command in ("capacity", "prepare_cancel") and self.state == "view" and self.scope.can_manage:
            fields = {"visit", "date_from"} if command == "capacity" else {"visit", "reason"}
            if not isinstance(value, Mapping) or set(value) != fields:
                raise ManagementError("Select one maintenance visit and its requested action")
            selected = self._visit(value["visit"])
            if command == "capacity":
                return VisitRequest(self.scope, "capacity", original=selected, date_from=appointment_date(value["date_from"]))
            if not isinstance(value["reason"], str) or value["reason"] not in CANCELLATION_REASONS:
                raise ManagementError("Choose a supported cancellation reason")
            return selected, {"reason": value["reason"]}
        if command == "prepare_schedule" and self.state == "slots":
            if isinstance(value, str) and re.fullmatch(r"0|[1-9][0-9]{0,2}", value) and int(value) < len(self.offers()):
                visit_date, slot = self.offers()[int(value)]
                return {"date": visit_date, "slot": slot}
        if command == "confirm" and self.state == "review" and value is True:
            assert self.selected is not None and self.draft is not None
            action = ManagementAction.CANCEL_MAINTENANCE if "reason" in self.draft else ManagementAction.SCHEDULE_MAINTENANCE
            return VisitChange.create(self.scope, self.selected, action, {
                "appointment_ref": appointment_reference(self.scope.installation_id, self.selected.identity),
                "expected_revision": self.selected.revision(self.scope.installation_id),
                "confirm": True, **self.draft,
            })
        if command == "send" and self.state == "phone" and self.verification is not None:
            if isinstance(value, str) and value in self.verification.choices:
                return None
        if command == "verify" and self.state == "code":
            if self.requires_write_code:
                if (
                    isinstance(value, Mapping) and set(value) == {"code", "write_code"}
                    and all(isinstance(value[key], str) and re.fullmatch(r"[0-9]{6,8}", value[key]) for key in value)
                ):
                    return value["code"], value["write_code"]
            elif isinstance(value, str) and re.fullmatch(r"[0-9]{6,8}", value):
                return value, value if self.pending is not None and self.pending.phase == "write" else None
        raise ManagementError("Use the current private maintenance step")

    def _write_or_restore(self, current: VisitSnapshot, capacity: VisitCapacity | None) -> VisitRequest | None:
        assert self.edit is not None
        fields = self.edit.variables(self.scope, current, capacity)
        if self._held_write is not None:
            original, verification = self._held_write
            if fields != original.variables:
                raise ManagementError(_UNCONFIRMED)
            self.pending, self.verification = original, verification
            self._held_write = None
            # This state is internal to the current execute call: the caller
            # supplied both private inputs before the fresh read finished.
            self.state = "code"
            return None
        return VisitRequest(self.scope, "write", self.edit, current, capacity)

    def _accept(self, packet: VisitRequest, result: object) -> VisitRequest | None:
        if (
            self.pending is not packet
            or not isinstance(result, (VisitRoster, VisitCapacity, VisitWriteAccepted))
            or result.scope is not self.scope
        ):
            raise ManagementError(_UNCONFIRMED)
        if self.verification is not None:
            self.verification.close()
        self.pending = self.verification = None
        if packet.phase == "write":
            if not isinstance(result, VisitWriteAccepted) or self.accepted:
                raise ManagementError(_UNCONFIRMED)
            self.accepted = True
            return VisitRequest(self.scope, "readback", self.edit)
        if packet.phase in ("capacity", "preflight_slots"):
            if not isinstance(result, VisitCapacity) or packet.original is None:
                raise ManagementError(_UNCONFIRMED)
            if (
                result.original != packet.original
                or result.date_from != packet.variables["dateFrom"]
            ):
                raise ManagementError(_UNCONFIRMED)
            if packet.phase == "capacity":
                self.selected, self.capacity, self.state = packet.original, result, "slots"
                return None
            try:
                return self._write_or_restore(packet.original, result)
            except ManagementError:
                self.reason = "conflict"
                raise
        if not isinstance(result, VisitRoster):
            raise ManagementError(_UNCONFIRMED)
        if packet.phase == "read":
            self.collection, self.state = result, "view"
            return None
        assert self.edit is not None
        selected = result.find(self.edit.original.identity)
        if packet.phase == "preflight":
            try:
                current = self.edit.validate(selected)
            except ManagementError:
                self.reason = "conflict"
                raise
            if self.edit.matches(current):
                self.confirmed = True
                self._finish("confirmed")
                return None
            if self.edit.action is ManagementAction.SCHEDULE_MAINTENANCE:
                return VisitRequest(self.scope, "preflight_slots", self.edit, current)
            return self._write_or_restore(current, None)
        if not self.accepted or not self.edit.matches(selected):
            raise ManagementError(_UNCONFIRMED)
        self.confirmed = self.changed = True
        self._finish("confirmed")
        return None

    def _challenge(self, error: VisitVerificationRequired, guard: Callable[[], None]) -> None:
        try:
            guard()
            if self.pending is None or not isinstance(error.verification, VisitVerification):
                raise ManagementError(_UNCONFIRMED)
            error.verification.require_request(self.pending, now=self._clock())
        except BaseException:
            error.verification.close()
            raise
        self.verification, self.state = error.verification, "phone"

    async def _drive(
        self, packet: VisitRequest | None, context: ManagementContext, port: VisitRepository,
        guard: Callable[[], None], before_write: Callable[[VisitRequest], Awaitable[None]],
    ) -> None:
        while packet is not None:
            guard()
            self.pending = packet
            if packet.phase == "write":
                if self.accepted:
                    raise ManagementError(_UNCONFIRMED)
                await before_write(packet)
                guard()
            try:
                result = await port.visit_request(context, packet, guard)
            except VisitVerificationRequired as error:
                self._challenge(error, guard)
                return
            guard()
            packet = self._accept(packet, result)

    async def execute(
        self, command: str, context: ManagementContext, port: VisitRepository,
        guard: Callable[[], None], before_write: Callable[[VisitRequest], Awaitable[None]],
        value: object = None,
    ) -> None:
        prepared = self._validate(command, value)
        read_code = write_code = None
        self.busy = True
        try:
            guard()
            if command in ("read", "capacity"):
                assert isinstance(prepared, VisitRequest)
                await self._drive(prepared, context, port, guard, before_write)
            elif command == "back":
                self.selected = self.capacity = self.draft = None
                self.state = "view"
            elif command == "prepare_schedule":
                assert isinstance(prepared, dict)
                self.draft, self.state = prepared, "review"
            elif command == "prepare_cancel":
                assert isinstance(prepared, tuple)
                self.selected, self.draft = prepared
                self.state = "review"
            elif command == "confirm":
                assert isinstance(prepared, VisitChange)
                self.edit, self.collection, self.capacity, self.draft = prepared, None, None, None
                await self._drive(VisitRequest(self.scope, "preflight", prepared), context, port, guard, before_write)
            else:
                packet, verification = self.pending, self.verification
                assert packet is not None and verification is not None
                if command == "send":
                    await port.visit_send_sms(context, packet, verification, value, guard)
                    guard()
                    if not verification.sms_acknowledged:
                        raise ManagementError(_UNCONFIRMED)
                    self.state = "code"
                else:
                    assert isinstance(prepared, tuple)
                    read_code, write_code = prepared
                    if packet.phase == "write":
                        self._held_write = packet, verification
                        self.pending = self.verification = None
                        await self._drive(VisitRequest(self.scope, "preflight", self.edit), context, port, guard, before_write)
                        if self.state != "code" or self.pending is not packet:
                            return
                        await self._verify_write(packet, verification, write_code, context, port, guard, before_write)
                    else:
                        result = await port.visit_verify(context, packet, verification, read_code, guard)
                        guard()
                        await self._drive(self._accept(packet, result), context, port, guard, before_write)
                        if self.state == "code" and self.pending is not None and self.pending.phase == "write":
                            assert self.verification is not None
                            await self._verify_write(self.pending, self.verification, write_code, context, port, guard, before_write)
        except VisitInterventionRequired:
            self._finish("intervention_required", "official_app_required")
            raise
        except VisitVerificationRequired as error:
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
            value = prepared = read_code = write_code = None
            self.busy = False

    async def _verify_write(
        self, packet: VisitRequest, verification: VisitVerification, code: object,
        context: ManagementContext, port: VisitRepository, guard: Callable[[], None],
        before_write: Callable[[VisitRequest], Awaitable[None]],
    ) -> None:
        try:
            if code is None or self.accepted:
                raise ManagementError(_UNCONFIRMED)
            await before_write(packet)
            guard()
            result = await port.visit_verify(context, packet, verification, code, guard)
            guard()
            await self._drive(self._accept(packet, result), context, port, guard, before_write)
        finally:
            code = None
