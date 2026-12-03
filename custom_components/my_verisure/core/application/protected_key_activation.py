"""Private key activation review, session scope and exact-request SMS proof.

Generated with ha-integration@aurora-smart-home v1.1.0
https://github.com/tonylofgren/aurora-smart-home
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from hashlib import sha256
import json
import re
from typing import Literal

from .management import LEGACY_PANELS, PARTITION_PANELS, ManagementAction, ManagementContext, ManagementError
from .private_sms import PrivateRequest, RequestSmsVerification, private_time

_EXPIRED = "Open a new private key activation review"


def key_activation_followup(context: ManagementContext) -> bool | None:
    """Resolve the partitioned contract while the legacy tracking plan is unknown."""
    if context.panel in PARTITION_PANELS and context.supports(ManagementAction.LIST_KEYRING, None):
        return False
    return None


def key_activation_available(context: ManagementContext) -> bool:
    return key_activation_followup(context) is not None


def _binding(context: ManagementContext, session: object, legacy_tracking: object) -> str:
    if (
        not isinstance(context, ManagementContext)
        or not isinstance(context.installation_id, str) or not context.installation_id.strip()
        or len(context.installation_id) > 128 or not context.installation_id.isprintable()
        or not isinstance(context.capabilities, str) or not context.capabilities.strip()
        or len(context.capabilities) > 16384
        or not isinstance(context.services, Mapping)
        or not context.supports(ManagementAction.LIST_KEYRING, None)
        or not isinstance(session, str) or not session.strip() or len(session) > 16384
        or type(legacy_tracking) is not bool or legacy_tracking and context.panel not in LEGACY_PANELS
    ):
        raise ManagementError(_EXPIRED)
    return sha256(json.dumps([
        context.installation_id, context.panel, context.capabilities, session, legacy_tracking,
    ]).encode()).hexdigest()


@dataclass(frozen=True, repr=False)
class KeyActivationScope:
    """Lease for a positively entitled owner context and a resolved tracking path."""

    installation_id: str
    partitioned: bool
    legacy_tracking: bool
    binding: str
    opened_at: float
    deadline: float

    @classmethod
    def open(cls, context: ManagementContext, session: object, legacy_tracking: bool, *, now: float) -> KeyActivationScope:
        current = private_time(now, _EXPIRED)
        binding = _binding(context, session, legacy_tracking)
        return cls(context.installation_id, context.panel not in LEGACY_PANELS, legacy_tracking, binding,
                   current, current + 300)

    def require_context(self, context: ManagementContext, session: object) -> None:
        """Rebind to the real transport context before any packet is sent."""
        binding = _binding(context, session, self.legacy_tracking)
        if (self.binding != binding or self.installation_id != context.installation_id
                or self.partitioned is not (context.panel not in LEGACY_PANELS)):
            raise ManagementError(_EXPIRED)

    def require_time(self, now: object) -> None:
        if not self.opened_at <= private_time(now, _EXPIRED) < self.deadline:
            raise ManagementError(_EXPIRED)


@dataclass(frozen=True, repr=False)
class KeyActivationBaseline:
    """Reviewed state and an opaque fingerprint of unrelated settings."""

    scope: KeyActivationScope
    key_ref: str
    alias: str | None
    active: bool
    assigned: bool
    preserved: str


ActivationStage = Literal["primary", "tracking"]
TrackingResult = Literal["not_required", "unconfirmed", "verification_required", "acknowledged"]


@dataclass(frozen=True)
class KeyActivationResult:
    """Result after a provider acknowledgement, with independent confirmation."""

    confirmed_active: bool | None
    tracking: TrackingResult
    settings_preserved: bool


@dataclass(frozen=True, repr=False)
class KeyActivationRequest(PrivateRequest):
    """One reviewed direction and one initial dispatch attempt."""

    scope: KeyActivationScope
    baseline: KeyActivationBaseline
    desired_active: bool
    confirmed: bool
    _started: bool = field(default=False, init=False, compare=False)
    _known_result: KeyActivationResult | None = field(default=None, init=False, compare=False)
    _verification: tuple[ActivationStage, KeyActivationSms] | None = field(default=None, init=False, compare=False)

    def __post_init__(self) -> None:
        if (
            not isinstance(self.scope, KeyActivationScope) or not isinstance(self.baseline, KeyActivationBaseline)
            or self.baseline.scope is not self.scope or type(self.desired_active) is not bool
            or type(self.baseline.active) is not bool or type(self.baseline.assigned) is not bool
            or self.baseline.active is self.desired_active or self.confirmed is not True
        ):
            raise ManagementError("Confirm a change to the reviewed key activation")
        if self.scope.partitioned and self.desired_active and not self.baseline.assigned:
            raise ManagementError("Select a key assigned to a user before activating it")

    def begin(self) -> None:
        if self._started:
            raise ManagementError("This key activation request was already attempted. Read its current state.")
        object.__setattr__(self, "_started", True)

    @property
    def known_result(self) -> KeyActivationResult | None:
        return self._known_result

    def retain_result(self, result: KeyActivationResult) -> KeyActivationResult:
        """Retain an acknowledged stage if a subsequent request times out."""
        object.__setattr__(self, "_known_result", result)
        return result

    def open_verification(self, stage: ActivationStage, metadata: object, *, now: float) -> KeyActivationSms:
        verification = KeyActivationSms.open(self, metadata, now=now)
        object.__setattr__(self, "_verification", (stage, verification))
        return verification

    def require_verification(self, verification: KeyActivationSms) -> ActivationStage:
        record = self._verification
        if record is None or verification is not record[1]:
            raise ManagementError(_EXPIRED)
        return record[0]

    def require_baseline(self, current: KeyActivationBaseline) -> None:
        if current != self.baseline:
            raise ManagementError("The selected key changed. Read its current state before repeating the change.")

    def confirmed_by(self, current: KeyActivationBaseline) -> bool:
        return (current.active is self.desired_active and current.preserved == self.baseline.preserved)


def key_activation_reference(value: object) -> str:
    if not isinstance(value, str) or re.fullmatch(r"[a-f0-9]{64}", value) is None:
        raise ManagementError("Select an identified key from the private inventory")
    return value


class KeyActivationSms(RequestSmsVerification):
    """An SMS proof for one exact mutation in the reviewed activation."""

    request_type = KeyActivationRequest
    context_name = "key activation"


class KeyActivationVerificationRequired(ManagementError):
    def __init__(self, stage: ActivationStage, verification: KeyActivationSms) -> None:
        super().__init__("Verisure requires SMS verification for this key activation")
        self.stage, self.verification = stage, verification
