"""Private physical key assignment intent and preservation policy.

Generated with ha-integration@aurora-smart-home v1.1.0
https://github.com/tonylofgren/aurora-smart-home
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from hashlib import sha256
import json

from .legacy_user_pin import validated_mode_permissions
from .management import ManagementError
from .private_sms import PrivateRequest, RequestSmsVerification
from .protected_key_activation import KeyActivationScope as KeyEditScope
from .user_pin import UserPinSnapshot

_UNAVAILABLE = "The private key assignment is unavailable"
_CHANGED = "The key or affected user changed. Open a new key assignment review."
_COMPATIBLE_SLOTS = {"0": (1,), "1": (0, 2, 3)}


@dataclass(frozen=True, repr=False)
class AssignmentUser:
    """Private readable baseline for one existing installation user."""

    profile: UserPinSnapshot
    permissions: str | None

    @classmethod
    def parse(cls, raw: object) -> AssignmentUser:
        if not isinstance(raw, Mapping) or "armModesPermissions" not in raw:
            raise ManagementError(_UNAVAILABLE)
        profile = UserPinSnapshot.parse({key: value for key, value in raw.items() if key != "armModesPermissions"})
        permissions = validated_mode_permissions(raw["armModesPermissions"])
        if permissions is None or any(
            type(value) is not bool for partition in permissions for mode in partition["armModes"]
            for value in mode["userPermissions"].values()
        ):
            return cls(profile, None)
        canonical = [
            (partition["id"], [
                (mode["id"], mode["userPermissions"])
                for mode in sorted(partition["armModes"], key=lambda item: str(item["id"]))
            ])
            for partition in sorted(permissions, key=lambda item: str(item["id"]))
        ]
        signature = sha256(json.dumps(canonical, sort_keys=True).encode()).hexdigest()
        return cls(profile, signature)

    @property
    def ready(self) -> bool:
        return (self.profile.editable and type(self.profile.app_access) is bool and self.permissions is not None)

    def same_permissions(self, other: AssignmentUser) -> bool:
        original, current = self.profile, other.profile
        return (self.permissions, original.user_id, original.role, original.alias, original.has_pin, original.app_access) == (
            other.permissions, current.user_id, current.role, current.alias, current.has_pin, current.app_access,
        )


@dataclass(frozen=True, repr=False)
class AssignmentKey:
    """Hardware binding and preserved key settings without owner identity."""

    reference: str
    kind: str
    cu_slot: str
    owner: str | int | None
    label: str | None
    active: bool
    preserved: str


@dataclass(frozen=True, repr=False)
class KeyAssignmentReview:
    """Complete current relation between the key and installation users."""

    scope: KeyEditScope
    key: AssignmentKey
    users: tuple[AssignmentUser, ...]

    @classmethod
    def parse(cls, scope: KeyEditScope, key: AssignmentKey, raw: object) -> KeyAssignmentReview:
        if not scope.partitioned or not isinstance(raw, list) or len(raw) > 256 or key.kind not in _COMPATIBLE_SLOTS:
            raise ManagementError(_UNAVAILABLE)
        users = tuple(AssignmentUser.parse(item) for item in raw)
        if len({user.profile.user_id for user in users}) != len(users):
            raise ManagementError(_UNAVAILABLE)
        reviewed = cls(scope, key, users)
        reviewed._owner_slot()
        return reviewed

    def _hardware_claims(self) -> list[tuple[AssignmentUser, int]]:
        claims = []
        for user in self.users:
            for slot, binding in enumerate(user.profile.hardware_assignments):
                if binding == (None,):
                    raise ManagementError(_UNAVAILABLE)
                if binding and str(binding[0]) == self.key.cu_slot:
                    claims.append((user, slot))
        return claims

    def _owner_slot(self) -> int | None:
        claims = self._hardware_claims()
        if self.key.owner is None and not claims:
            return None
        if len(claims) != 1:
            raise ManagementError(_UNAVAILABLE)
        user, slot = claims[0]
        if (user.profile.user_id != self.key.owner or not user.ready
                or slot not in _COMPATIBLE_SLOTS[self.key.kind]):
            raise ManagementError(_UNAVAILABLE)
        return slot

    def _reference(self, user: AssignmentUser) -> str:
        material = f"key-assignment\0{self.scope.binding}\0{self.key.reference}\0{user.profile.user_id}"
        return sha256(material.encode()).hexdigest()

    def _eligible(self, user: AssignmentUser) -> bool:
        return (user.ready and user.profile.user_id != self.key.owner
                and all(not user.profile.hardware_assignments[slot] for slot in _COMPATIBLE_SLOTS[self.key.kind]))

    def choices(self) -> tuple[tuple[str, str | None, str | None], ...]:
        """Expose a bound local selection and bounded review labels only."""
        return tuple((self._reference(user), user.profile.alias, user.profile.role)
                     for user in self.users if self._eligible(user))

    def user(self, provider_id: str | int | None) -> AssignmentUser | None:
        return next((user for user in self.users if user.profile.user_id == provider_id), None)

    def destination(self, reference: object) -> AssignmentUser:
        for user in self.users:
            if self._eligible(user) and self._reference(user) == reference:
                return user
        raise ManagementError("Choose an eligible user with a free compatible key slot")


@dataclass(frozen=True, repr=False)
class KeyAssignmentRequest(PrivateRequest):
    """One fixed key, source, destination and independently checked result."""

    scope: KeyEditScope
    original: KeyAssignmentReview
    destination_ref: str
    confirmed: bool
    _started: bool = field(default=False, init=False, compare=False)
    _verification: KeyAssignmentSms | None = field(default=None, init=False, compare=False)
    _accepted: bool = field(default=False, init=False, compare=False)
    _destination: AssignmentUser = field(init=False)

    def __post_init__(self) -> None:
        if self.confirmed is not True or self.original.scope is not self.scope:
            raise ManagementError("Confirm the reviewed key assignment")
        object.__setattr__(self, "_destination", self.original.destination(self.destination_ref))

    @property
    def destination_id(self) -> str:
        return self._destination.profile.user_id

    def begin(self) -> None:
        if self._started:
            raise ManagementError("This key assignment was already attempted. Read its current state.")
        object.__setattr__(self, "_started", True)

    @property
    def accepted(self) -> bool:
        return self._accepted

    def mark_accepted(self) -> None:
        object.__setattr__(self, "_accepted", True)

    def open_verification(self, metadata: object, *, now: float) -> KeyAssignmentSms:
        verification = KeyAssignmentSms.open(self, metadata, now=now)
        object.__setattr__(self, "_verification", verification)
        return verification

    def require_verification(self, verification: KeyAssignmentSms) -> None:
        if self._verification is None or self._verification is not verification:
            raise ManagementError(_UNAVAILABLE)

    def require_original(self, current: KeyAssignmentReview) -> None:
        if (current.scope is not self.scope or current.key != self.original.key
                or current.user(self.original.key.owner) != self.original.user(self.original.key.owner)
                or current.destination(self.destination_ref) != self._destination):
            raise ManagementError(_CHANGED)

    def confirmed_by(self, current: KeyAssignmentReview) -> bool:
        if current.scope is not self.scope or current.key != replace(self.original.key, owner=self.destination_id):
            return False
        target_slot = current._owner_slot()
        destination = current.user(self.destination_id)
        source = self.original.user(self.original.key.owner)
        if target_slot is None or destination is None or not self._destination.same_permissions(destination):
            return False
        before_slots = list(self._destination.profile.hardware_assignments)
        before_slots[target_slot] = destination.profile.hardware_assignments[target_slot]
        if tuple(before_slots) != destination.profile.hardware_assignments:
            return False
        if source is None:
            return True
        prior = current.user(source.profile.user_id)
        old_slot = self.original._owner_slot()
        if prior is None or old_slot is None or not source.same_permissions(prior):
            return False
        old_slots = list(source.profile.hardware_assignments)
        old_slots[old_slot] = ()
        return tuple(old_slots) == prior.profile.hardware_assignments


class KeyAssignmentSms(RequestSmsVerification):
    request_type = KeyAssignmentRequest
    context_name = "key assignment"


class KeyAssignmentVerificationRequired(ManagementError):
    def __init__(self, verification: KeyAssignmentSms) -> None:
        super().__init__("Verisure requires SMS verification for this key assignment")
        self.verification = verification


@dataclass(frozen=True)
class KeyAssignmentResult:
    confirmed: bool
