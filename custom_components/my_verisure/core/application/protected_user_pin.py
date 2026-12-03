"""Private PIN leases and fixed request identities for both observed protocols.

Generated with ha-integration@aurora-smart-home v1.1.0
https://github.com/tonylofgren/aurora-smart-home
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum
from hashlib import sha256
import json
from typing import Any
from uuid import uuid4

from .legacy_user_pin import LegacyUserPinChange, LegacyUserPinSnapshot
from .management import ManagementContext, ManagementError, PARTITION_PANELS
from .private_sms import PrivateRequest, RequestSmsVerification, private_time
from .user_pin import UserPinChange, UserPinDispatch, UserPinSnapshot, pin_poll_delay

_EXPIRED = "Open a new private user PIN form"
PinSnapshot = UserPinSnapshot | LegacyUserPinSnapshot
PinChange = UserPinChange | LegacyUserPinChange


class PinProtocol(StrEnum):
    """The resolved app rollout selects a contract, never actor permission."""

    DEFAULT = "edit_user"
    DEVICES = "user_devices"

    @classmethod
    def from_rollout(cls, selected: object) -> PinProtocol:
        if type(selected) is not bool:
            raise ManagementError("Resolve the PIN protocol before opening its private form")
        return cls.DEVICES if selected else cls.DEFAULT


def user_pin_available(context: object) -> bool:
    """Require a typed current owner context; HA resolves role and freshness."""
    return bool(
        isinstance(context, ManagementContext)
        and isinstance(context.installation_id, str) and context.installation_id.strip()
        and len(context.installation_id) <= 128 and context.installation_id.isprintable()
        and isinstance(context.panel, str) and context.panel in PARTITION_PANELS
        and isinstance(context.capabilities, str) and context.capabilities.strip()
        and len(context.capabilities) <= 16384 and isinstance(context.services, Mapping)
    )


def _binding(context: object, session: object, protocol: object, generation: object) -> str:
    if (not user_pin_available(context) or not isinstance(protocol, PinProtocol)
            or not isinstance(session, str) or not session.strip() or len(session) > 16384
            or type(generation) is not int or not 0 <= generation <= 10**9):
        raise ManagementError(_EXPIRED)
    assert isinstance(context, ManagementContext)
    return sha256(json.dumps([context.installation_id, context.panel,
                             context.capabilities, session, protocol.value, generation]).encode()).hexdigest()


@dataclass(frozen=True, repr=False)
class UserPinScope:
    """No raw session is stored; protocol changes invalidate the original lease."""

    binding: str
    instance: str
    opened_at: float
    deadline: float
    protocol: PinProtocol
    revision: int = 0

    @classmethod
    def open(cls, context: object, session: object, protocol: PinProtocol,
             *, now: float, generation: object) -> UserPinScope:
        current = private_time(now, _EXPIRED)
        binding = _binding(context, session, protocol, generation)
        assert isinstance(generation, int)
        return cls(binding, uuid4().hex, current, current + 300, protocol, generation)

    def require(self, context: object, session: object, protocol: PinProtocol,
                *, now: float, generation: object) -> None:
        if (not self.opened_at <= private_time(now, _EXPIRED) < self.deadline
                or self.protocol is not protocol or self.revision != generation
                or self.binding != _binding(context, session, protocol, generation)):
            raise ManagementError(_EXPIRED)

    def require_context(self, context: object, session: object) -> None:
        """Match the actual transport installation, protocol, session and capabilities."""
        if self.binding != _binding(context, session, self.protocol, self.revision):
            raise ManagementError(_EXPIRED)


class UserPinAuthority:
    """Bound the entry's active private forms and invalidate competing changes."""

    def __init__(self) -> None:
        self.generation = 0
        self._active: dict[str, tuple[str, float, float]] = {}
        self._claim: tuple[str, str, int] | None = None

    def _purge(self, now: float) -> None:
        for instance, (_, _, deadline) in tuple(self._active.items()):
            if now >= deadline:
                del self._active[instance]
                if self._claim is not None and self._claim[0] == instance:
                    self._claim = None

    def open(self, context: object, session: object, protocol: PinProtocol, *, now: float) -> UserPinScope:
        self._purge(private_time(now, _EXPIRED))
        if len(self._active) >= 64:
            raise ManagementError("Close an existing private user PIN form")
        scope = UserPinScope.open(context, session, protocol, now=now, generation=self.generation)
        self._active[scope.instance] = (scope.binding, scope.opened_at, scope.deadline)
        return scope

    def _owns(self, scope: UserPinScope) -> bool:
        return self._claim is not None and self._claim[:2] == (scope.instance, scope.binding)

    def require(self, scope: object, context: object, session: object,
                protocol: PinProtocol, *, now: float) -> None:
        if not isinstance(scope, UserPinScope):
            raise ManagementError(_EXPIRED)
        self._purge(private_time(now, _EXPIRED))
        if self._active.get(scope.instance) != (scope.binding, scope.opened_at, scope.deadline):
            raise ManagementError(_EXPIRED)
        generation = self._claim[2] if self._owns(scope) and self._claim is not None else self.generation
        scope.require(context, session, protocol, now=now, generation=generation)

    def claim(self, scope: UserPinScope, context: object, session: object,
              protocol: PinProtocol, *, now: float) -> None:
        self.require(scope, context, session, protocol, now=now)
        if self._owns(scope):
            return
        if self.generation >= 10**9:
            raise ManagementError(_EXPIRED)
        self._claim = (scope.instance, scope.binding, self.generation)
        self.generation += 1

    def release(self, scope: UserPinScope) -> None:
        if self._active.get(scope.instance) == (scope.binding, scope.opened_at, scope.deadline):
            del self._active[scope.instance]
        if self._owns(scope):
            self._claim = None


@dataclass(frozen=True, repr=False)
class PinUserCollection:
    """Explicit private users, with bounded memory and one unambiguous ID each."""

    protocol: PinProtocol
    users: tuple[PinSnapshot, ...]

    def __post_init__(self) -> None:
        if not isinstance(self.protocol, PinProtocol) or type(self.users) is not tuple or len(self.users) > 256:
            raise ManagementError(_EXPIRED)
        expected = UserPinSnapshot if self.protocol is PinProtocol.DEVICES else LegacyUserPinSnapshot
        if any(not isinstance(user, expected) for user in self.users):
            raise ManagementError(_EXPIRED)
        identities = [user.target.user_id if isinstance(user, LegacyUserPinSnapshot)
                      else user.user_id for user in self.users]
        if (len(set(identities)) != len(identities)
                or sum(user.retained_bytes for user in self.users
                       if isinstance(user, LegacyUserPinSnapshot)) > 1024**2):
            raise ManagementError(_EXPIRED)

    @classmethod
    def parse(cls, protocol: PinProtocol, value: object) -> PinUserCollection:
        if not isinstance(protocol, PinProtocol) or not isinstance(value, list) or len(value) > 256:
            raise ManagementError(_EXPIRED)
        model = UserPinSnapshot if protocol is PinProtocol.DEVICES else LegacyUserPinSnapshot
        return cls(protocol, tuple(model.parse(row) for row in value))

    def find(self, identity: object) -> PinSnapshot:
        if isinstance(identity, str) and identity.strip():
            for user in self.users:
                current = user.target if isinstance(user, LegacyUserPinSnapshot) else user
                if current.user_id == identity:
                    return user
        raise ManagementError(_EXPIRED)


@dataclass(frozen=True, repr=False)
class UserPinRequest(PrivateRequest):
    """Every query, write and reference poll owns a separate challenge identity."""

    scope: UserPinScope
    phase: str
    edit: PinChange | None = None
    current: PinSnapshot | None = None
    status: UserPinStatusLease | None = None
    counter: int = 0

    def __post_init__(self) -> None:
        if (not isinstance(self.scope, UserPinScope) or not isinstance(self.scope.protocol, PinProtocol)
                or not isinstance(self.phase, str)
                or self.phase not in ("read", "preflight", "write", "status", "readback")):
            raise ManagementError(_EXPIRED)
        expected = UserPinChange if self.scope.protocol is PinProtocol.DEVICES else LegacyUserPinChange
        if (self.edit is not None if self.phase == "read" else not isinstance(self.edit, expected)):
            raise ManagementError(_EXPIRED)
        if self.phase == "write":
            assert self.edit is not None
            self.edit.variables(self.current)
        elif self.current is not None:
            raise ManagementError(_EXPIRED)
        if self.phase == "status":
            if (not isinstance(self.status, UserPinStatusLease)
                    or self.status.write.scope is not self.scope or self.status.write.edit is not self.edit):
                raise ManagementError(_EXPIRED)
            pin_poll_delay(self.counter)
        elif self.status is not None or type(self.counter) is not int or self.counter != 0:
            raise ManagementError(_EXPIRED)

    @property
    def root(self) -> str:
        modern = self.scope.protocol is PinProtocol.DEVICES
        if self.phase == "write":
            return "xSUpdateUserDevices" if modern else "xSEditUser"
        if self.phase == "status":
            return "xSUpdateUserDevicesStatus" if modern else "xSEditUserStatus"
        return "xSUsers"

    @property
    def variables(self) -> dict[str, Any]:
        if self.phase == "write":
            assert self.edit is not None
            return self.edit.variables(self.current)
        if self.phase == "status":
            assert self.status is not None
            fields: dict[str, Any] = {"referenceId": self.status.dispatch.reference_id}
            if self.scope.protocol is PinProtocol.DEFAULT:
                fields["counter"] = self.counter
            return fields
        return {}


@dataclass(frozen=True, repr=False)
class UserPinStatusLease:
    """A returned reference belongs only to its exact scoped write intent."""

    write: UserPinRequest
    dispatch: UserPinDispatch

    def __post_init__(self) -> None:
        if (not isinstance(self.write, UserPinRequest) or self.write.phase != "write"
                or not isinstance(self.dispatch, UserPinDispatch)
                or self.dispatch.operation_completed or self.dispatch.reference_id is None):
            raise ManagementError(_EXPIRED)


class UserPinVerification(RequestSmsVerification):
    """Never admit a codeword or other operation to this PIN challenge."""

    request_type = UserPinRequest
    context_name = "user PIN"


class UserPinVerificationRequired(ManagementError):
    """Private ordinary-OTP continuation, without service/automation admission."""

    def __init__(self, verification: UserPinVerification) -> None:
        super().__init__("Verisure requires SMS for this private user PIN request")
        self.verification = verification
