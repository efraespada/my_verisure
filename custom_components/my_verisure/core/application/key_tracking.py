"""Private physical key tracking intent and stage-specific verification.

Generated with ha-integration@aurora-smart-home v1.1.0
https://github.com/tonylofgren/aurora-smart-home
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Literal

from .management import ManagementAction, ManagementContext, ManagementError, PARTITION_PANELS
from .private_sms import PrivateRequest, RequestSmsVerification
from .protected_key_activation import KeyActivationScope

_FIELDS = ("controlled", "sendEmail", "sendPush")
_CHANGED = "The selected key or its tracking settings changed. Open a new review."
_UNAVAILABLE = "The private key tracking change is unavailable"
Stage = Literal["primary", "followup"]
Followup = Literal["not_required", "unconfirmed", "verification_required", "acknowledged"]


def key_tracking_followup(context: ManagementContext) -> bool | None:
    """Resolve only the rollout-independent partitioned path until legacy evidence is available."""
    if context.panel in PARTITION_PANELS and context.supports(ManagementAction.LIST_KEYRING, None):
        return False
    return None


@dataclass(frozen=True)
class KeyTrackingSettings:
    """Independent provider observations, retaining unknown values."""

    controlled: bool | None
    email: bool | None
    push: bool | None

    @classmethod
    def observe(cls, fields: Mapping[str, object]) -> KeyTrackingSettings:
        controlled, email, push = (value if type(value) is bool else None for value in (fields.get(name) for name in _FIELDS))
        return cls(controlled, email, push)

    @property
    def known(self) -> bool:
        return all(type(flag) is bool for flag in (self.controlled, self.email, self.push))


@dataclass(frozen=True, repr=False)
class KeyTrackingBaseline:
    scope: KeyActivationScope
    reference: str
    alias: str | None
    settings: KeyTrackingSettings
    preserved: str


@dataclass(frozen=True)
class KeyTrackingResult:
    """Primary acceptance, follow-up acknowledgement and observed settings are distinct."""

    followup: Followup
    observed: KeyTrackingSettings | None = None
    confirmed: bool = False


@dataclass(frozen=True, repr=False)
class KeyTrackingRequest(PrivateRequest):
    """One reviewed change, with one initial attempt for each admitted stage."""

    scope: KeyActivationScope
    baseline: KeyTrackingBaseline
    desired: KeyTrackingSettings
    confirmed: bool
    _started: bool = field(default=False, init=False, compare=False)
    _followup_started: bool = field(default=False, init=False, compare=False)
    _known_result: KeyTrackingResult | None = field(default=None, init=False, compare=False)
    _verification: tuple[Stage, KeyTrackingSms] | None = field(default=None, init=False, compare=False)

    @classmethod
    def from_changes(cls, baseline: KeyTrackingBaseline, changes: object, confirmed: bool) -> KeyTrackingRequest:
        """Fill untouched settings from the reviewed observation only."""
        if (not isinstance(changes, Mapping) or not changes or set(changes) - {"controlled", "email", "push"}
                or any(type(value) is not bool for value in changes.values())):
            raise ManagementError("Choose explicit changes to tracking or its notification channels")
        old = baseline.settings
        desired = KeyTrackingSettings(changes.get("controlled", old.controlled), changes.get("email", old.email),
                                      changes.get("push", old.push))
        return cls(baseline.scope, baseline, desired, confirmed)

    def __post_init__(self) -> None:
        old, desired = self.baseline.settings, self.desired
        if (self.baseline.scope is not self.scope or self.confirmed is not True or not old.known
                or not desired.known or old == desired):
            raise ManagementError("Confirm a change to the fully observed key tracking settings")
        if self.scope.partitioned and old.controlled != desired.controlled:
            raise ManagementError("This panel only allows notification changes for a tracked key")
        if not desired.controlled and (old.email != desired.email or old.push != desired.push):
            raise ManagementError("Enable tracking before changing its notification channels")

    def begin(self) -> None:
        if self._started:
            raise ManagementError("This key tracking request was already attempted. Read its current state.")
        object.__setattr__(self, "_started", True)

    def begin_followup(self) -> None:
        if self._followup_started:
            raise ManagementError(_UNAVAILABLE)
        object.__setattr__(self, "_followup_started", True)

    @property
    def known_result(self) -> KeyTrackingResult | None:
        return self._known_result

    def retain(self, followup: Followup, observed: KeyTrackingSettings | None = None, *,
               final_read: bool = False) -> KeyTrackingResult:
        confirmed = final_read and observed == self.desired and followup in ("not_required", "acknowledged")
        result = KeyTrackingResult(followup, observed, confirmed)
        object.__setattr__(self, "_known_result", result)
        return result

    def require_baseline(self, current: KeyTrackingBaseline) -> None:
        if current != self.baseline:
            raise ManagementError(_CHANGED)

    def same_key(self, current: KeyTrackingBaseline) -> bool:
        return (current.scope is self.scope and current.reference == self.baseline.reference
                and current.preserved == self.baseline.preserved)

    def require_followup_baseline(self, current: KeyTrackingBaseline) -> None:
        if not self.same_key(current) or not current.settings.known:
            raise ManagementError(_CHANGED)
        old, want, seen = self.baseline.settings, self.desired, current.settings
        if any(value not in (before, after) for before, after, value in (
            (old.controlled, want.controlled, seen.controlled), (old.email, want.email, seen.email), (old.push, want.push, seen.push),
        )):
            raise ManagementError(_CHANGED)

    def open_verification(self, stage: Stage, metadata: object, *, now: float) -> KeyTrackingSms:
        proof = KeyTrackingSms.open(self, metadata, now=now)
        object.__setattr__(self, "_verification", (stage, proof))
        return proof

    def require_verification(self, proof: KeyTrackingSms) -> Stage:
        record = self._verification
        if record is None or record[1] is not proof:
            raise ManagementError(_UNAVAILABLE)
        return record[0]


class KeyTrackingSms(RequestSmsVerification):
    request_type = KeyTrackingRequest
    context_name = "key tracking"


class KeyTrackingVerificationRequired(ManagementError):
    def __init__(self, stage: Stage, verification: KeyTrackingSms) -> None:
        super().__init__("Verisure requires SMS verification for this key tracking request")
        self.stage, self.verification = stage, verification
