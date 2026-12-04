"""Validate and preserve the full default user-editor input for a PIN-only edit.

Generated with ha-integration@aurora-smart-home v1.1.0
https://github.com/tonylofgren/aurora-smart-home
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from hashlib import sha256
import json
from typing import Any

from .management import ManagementError
from .user_pin import UserPinSnapshot, derive_user_pin_duress

_UNAVAILABLE = "The private user result requires reconciliation"
_BASE = ("idUser", "role", "alias", "hasPin", "appAccess")
_HARDWARE = ("tag", "keyFob", "ngsTag", "ngsSticker")
_CONTACTS = ("login", "email", "phone")
_FLAGS = ("pushNotifications", "emailNotifications", "tracking")
_FIELDS = frozenset({*_BASE, *_HARDWARE, *_CONTACTS, *_FLAGS, "armModesPermissions", "periods"})
_HARDWARE_META = ("physicalTechnology", "security", "mechanics")


def _literal(value: object, limit: int) -> bool:
    return value is None or (isinstance(value, str) and len(value) <= limit
                             and (not value or value.isprintable()))


def _identity(value: object) -> bool:
    return (type(value) is int and 0 <= value <= 2**31 - 1
            or isinstance(value, str) and bool(value.strip())
            and len(value) <= 128 and value.isprintable())


def _record(value: object, keys: set[str]) -> Mapping[str, Any]:
    if not isinstance(value, Mapping) or set(value) != keys:
        raise ManagementError(_UNAVAILABLE)
    return value


def _sequence(value: object) -> list[Any]:
    if not isinstance(value, list) or len(value) > 64:
        raise ManagementError(_UNAVAILABLE)
    return value


def validated_mode_permissions(value: object) -> list[dict[str, Any]] | None:
    """Validate the shared installation-user partition and mode projection."""
    if value is None:
        return None
    partitions, seen = [], set()
    for raw in _sequence(value):
        partition = _record(raw, {"id", "armModes"})
        if not _identity(partition["id"]) or str(partition["id"]) in seen:
            raise ManagementError(_UNAVAILABLE)
        seen.add(str(partition["id"]))
        modes, known = [], set()
        for item in _sequence(partition["armModes"]):
            mode = _record(item, {"id", "userPermissions"})
            if not _identity(mode["id"]) or str(mode["id"]) in known:
                raise ManagementError(_UNAVAILABLE)
            known.add(str(mode["id"]))
            permissions = _record(mode["userPermissions"], {"enterState", "leaveState"})
            if any(flag is not None and type(flag) is not bool for flag in permissions.values()):
                raise ManagementError(_UNAVAILABLE)
            modes.append({"id": mode["id"], "userPermissions": dict(permissions)})
        partitions.append({"id": partition["id"], "armModes": modes})
    return partitions


def _periods(value: object) -> list[dict[str, Any]] | None:
    if value is None:
        return None
    periods = []
    for item in _sequence(value):
        period = _record(item, {"day", "from", "to"})
        if (period["day"] is not None and not _identity(period["day"])
                or not _literal(period["from"], 64) or not _literal(period["to"], 64)):
            raise ManagementError(_UNAVAILABLE)
        periods.append(dict(period))
    return periods


def _target(value: Mapping[str, Any]) -> UserPinSnapshot:
    fields = {key: value[key] for key in _BASE}
    fields.update({key: None if value[key] is None else {"lixCu": value[key]["lixCu"]}
                   for key in _HARDWARE})
    return UserPinSnapshot.parse(fields)


def _validated(value: object) -> dict[str, Any]:
    data = _record(value, set(_FIELDS))
    if (any(not _literal(data[key], 256) for key in _CONTACTS)
            or any(data[key] is not None and type(data[key]) is not bool for key in _FLAGS)):
        raise ManagementError(_UNAVAILABLE)
    result = {key: data[key] for key in (*_BASE, *_CONTACTS, *_FLAGS)}
    for key in _HARDWARE:
        hardware = data[key]
        if hardware is not None:
            metadata = () if key == "keyFob" else _HARDWARE_META
            hardware = _record(hardware, {"alias", "color", "lixCu", *metadata})
            if any(not _literal(hardware[name], 128) for name in ("alias", "color", *metadata)):
                raise ManagementError(_UNAVAILABLE)
            hardware = dict(hardware)
        result[key] = hardware
    result["armModesPermissions"] = validated_mode_permissions(data["armModesPermissions"])
    result["periods"] = _periods(data["periods"])
    _target(result)
    return result


def _encode(value: Mapping[str, Any]) -> str:
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


@dataclass(frozen=True, repr=False)
class LegacyUserPinSnapshot:
    """An immutable validated full original, confined to its private dialogue."""

    _encoded: str
    target: UserPinSnapshot = field(init=False)

    def __post_init__(self) -> None:
        if not isinstance(self._encoded, str) or len(self._encoded) > 65536:
            raise ManagementError(_UNAVAILABLE)
        try:
            decoded = json.loads(self._encoded)
        except (ValueError, RecursionError):
            raise ManagementError(_UNAVAILABLE) from None
        data = _validated(decoded)
        if _encode(data) != self._encoded:
            raise ManagementError(_UNAVAILABLE)
        object.__setattr__(self, "target", _target(data))

    @classmethod
    def parse(cls, value: object) -> LegacyUserPinSnapshot:
        return cls(_encode(_validated(value)))

    def values(self) -> dict[str, Any]:
        """Return a fresh private DTO copy only for the fixed provider adapter."""
        return json.loads(self._encoded)

    @property
    def retained_bytes(self) -> int:
        """Bound aggregate private roster memory without exposing its contents."""
        return len(self._encoded.encode())

    @property
    def editable(self) -> bool:
        if not self.target.editable:
            return False
        data = self.values()
        # The official generic normalizer removes one side of this contradiction.
        return data["tag"] is None or data["ngsTag"] is None

    @property
    def preservation_key(self) -> str:
        data = self.values()
        del data["hasPin"]
        return sha256(_encode(data).encode()).hexdigest()


@dataclass(frozen=True, repr=False)
class LegacyUserPinChange:
    """Preserve full input with exactly the two observed PIN change selectors.

    The default protocol selection is separate from HA/provider actor authority.
    Neither this constructor nor a boolean rollout establishes owner permission.
    """

    original: LegacyUserPinSnapshot
    _desired: str
    modern_rollout: bool

    def __post_init__(self) -> None:
        if (self.modern_rollout is not False or not isinstance(self.original, LegacyUserPinSnapshot)
                or not self.original.editable):
            raise ManagementError("Choose an eligible user and a validated PIN protocol")
        derive_user_pin_duress(self._desired)

    def variables(self, current: object) -> dict[str, Any]:
        if not isinstance(current, LegacyUserPinSnapshot) or current != self.original:
            raise ManagementError("The user changed; read the current resource before editing")
        data = current.values()
        # Match the observed hardware projection, not an arbitrary dictionary pass-through.
        for key in _HARDWARE:
            if data[key] is not None:
                fields = ("lixCu",) if key == "keyFob" else ("lixCu", *_HARDWARE_META)
                data[key] = {name: data[key][name] for name in fields}
        del data["hasPin"], data["appAccess"]
        data.update(pin=self._desired, codeDuress=derive_user_pin_duress(self._desired), password="")
        return {"input": data, "dataToUpdate": ["pin", "codeDuress"],
                "alias": self.original.target.alias, "userToOperate": data["login"]}

    def preservation_matches(self, current: object) -> bool:
        """Check readable preservation and presence; the actual PIN is unreadable."""
        return (isinstance(current, LegacyUserPinSnapshot) and current.target.has_pin is True
                and current.preservation_key == self.original.preservation_key)
