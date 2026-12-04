"""Adapt physical key inventory and alias edits to the provider contract."""

from collections import Counter
from collections.abc import Mapping
from dataclasses import dataclass
from hashlib import sha256
import json
import re
from typing import Any

from ..application.management import ManagementError
from ..application.key_assignment import AssignmentKey
from ..application.key_activity import KeyActivityTarget
from ..application.key_tracking import KeyTrackingBaseline, KeyTrackingRequest, KeyTrackingSettings
from ..application.protected_key_activation import KeyActivationBaseline, KeyActivationScope


_KEY_ALIAS_LIMITS = {"0": 11, "1": 25}


def _wire_id(value: object) -> bool:
    return type(value) is int or (
        isinstance(value, str) and re.fullmatch(r"[a-zA-Z0-9_-]{1,128}", value) is not None
    )


def key_reference(
    installation_id: str, row: Mapping[str, Any], *, unique_slot: bool = False,
) -> str | None:
    """Derive a reference from hardware identity or a confirmed legacy slot and alias."""
    kind = row.get("keyType")
    if not isinstance(kind, str) or kind not in _KEY_ALIAS_LIMITS:
        return None
    slot, cu_slot, serial = (row.get(field) for field in ("lix", "lixCu", "serialNumber"))
    if all(map(_wire_id, (slot, cu_slot, serial))):
        parts = ("physical-key-v1", installation_id, kind, str(slot), str(cu_slot), str(serial))
    else:
        alias = row.get("alias")
        order = row.get("workOrder")
        if (
            not unique_slot or row.get("activate") is not True or not _wire_id(slot)
            or "lixCu" not in row or cu_slot is not None
            or "serialNumber" not in row or serial is not None
            or not _wire_id(order)
            or not isinstance(alias, str) or not alias.strip() or not alias.isprintable()
            or len(alias) > 128
        ):
            return None
        parts = ("legacy-key-slot-v1", installation_id, kind, str(slot), str(order), alias)
    return sha256("\0".join(parts).encode()).hexdigest()


def key_inventory_references(
    installation_id: str, rows: list[dict[str, Any]],
) -> list[tuple[dict[str, Any], str | None]]:
    """Require a uniquely addressable position before allowing a legacy-only edit."""
    counts = Counter(str(row["lix"]) for row in rows if _wire_id(row.get("lix")))
    return [
        (row, key_reference(installation_id, row, unique_slot=counts[str(row.get("lix"))] == 1))
        for row in rows
    ]


def key_alias_limit(row: Mapping[str, Any]) -> int:
    """Return the editor's limit for a positively identified key or remote."""
    return _KEY_ALIAS_LIMITS[row["keyType"]]


@dataclass(frozen=True, repr=False)
class KeyringObservation:
    """Private projection. A durable device identity grants no provider write."""

    identity: str | None
    edit_ref: str | None
    alias: str | None
    kind: str | None
    active: bool | None
    can_change_activation: bool
    can_assign: bool
    can_read_activity: bool
    tracking: KeyTrackingSettings
    tracking_candidate: bool

    def view(self) -> dict[str, Any]:
        return {"identity": self.identity, "alias": self.alias, "kind": self.kind,
                "active": self.active, "edit_ref": self.edit_ref,
                "can_change_activation": self.can_change_activation, "can_assign": self.can_assign,
                "can_read_activity": self.can_read_activity,
                "tracking": {"controlled": self.tracking.controlled, "email": self.tracking.email, "push": self.tracking.push},
                "tracking_candidate": self.tracking_candidate}


def _keyring_identity(installation_id: str, row: Mapping[str, Any], unique_slot: bool) -> str | None:
    kind = row.get("keyType")
    slot, cu_slot, serial, order = (row.get(field) for field in ("lix", "lixCu", "serialNumber", "workOrder"))
    if not isinstance(kind, str) or kind not in _KEY_ALIAS_LIMITS or not _wire_id(slot):
        return None
    identity: tuple[str, ...]
    if _wire_id(cu_slot) and _wire_id(serial):
        identity = ("keyring-hardware-v1", installation_id, kind, str(slot), str(cu_slot), str(serial))
    elif unique_slot and _wire_id(order) and all(field in row and row[field] is None for field in ("lixCu", "serialNumber")):
        identity = ("keyring-legacy-slot-v1", installation_id, kind, str(slot), str(order))
    else:
        return None
    return sha256("\0".join(identity).encode()).hexdigest()


def keyring_inventory(
    installation_id: str, rows: list[dict[str, Any]], *, activation: bool = False, activity: bool = False,
    legacy_activation: bool = False,
) -> tuple[KeyringObservation, ...]:
    """Derive stable display identity separately from the fresh alias edit reference."""
    slots = Counter(str(row["lix"]) for row in rows if _wire_id(row.get("lix")))
    identities = [
        _keyring_identity(installation_id, row, slots[str(row.get("lix"))] == 1) for row in rows
    ]
    counts = Counter(identities)
    aliases = Counter(_activity_alias(row) for row in rows) if activity else Counter()
    observations = []
    for row, identity in zip(rows, identities, strict=True):
        if counts[identity] != 1:
            identity = None
        edit_ref = None
        if identity is not None:
            edit_ref = key_reference(installation_id, row, unique_slot=slots[str(row.get("lix"))] == 1)
            if edit_ref is not None:
                try:
                    key_alias_input(row, "")
                except ManagementError:
                    edit_ref = None
        alias = row.get("alias")
        kind = row.get("keyType")
        active = row.get("activate")
        tracking = KeyTrackingSettings.observe(row)
        can_change = can_assign = False
        if (activation or legacy_activation) and identity is not None and _keyring_identity(installation_id, row, False) == identity:
            try:
                _key_activation_fields(row, rows)
            except ManagementError:
                pass
            else:
                can_assign = activation
                can_change = legacy_activation or row["activate"] or row["user"] is not None
        observations.append(KeyringObservation(
            identity, edit_ref,
            alias if isinstance(alias, str) and len(alias) <= 128 and alias.isprintable() else None,
            kind if isinstance(kind, str) and kind in _KEY_ALIAS_LIMITS else None,
            active if type(active) is bool else None,
            can_change, can_assign,
            activity and identity is not None and _activity_target(row, identity, slots, aliases) is not None,
            tracking, _tracking_candidate(installation_id, row, rows, identity, slots, activation, tracking),
        ))
    return tuple(observations)


def _activity_alias(row: Mapping[str, Any]) -> str | None:
    alias = row.get("alias")
    if isinstance(alias, str) and alias.strip() and len(alias) <= 128 and alias.isprintable():
        return alias.strip().casefold()
    return None


def _activity_target(row: Mapping[str, Any], reference: str, slots: Counter[str], aliases: Counter[str | None]) -> KeyActivityTarget | None:
    slot = str(row.get("lix"))
    alias = _activity_alias(row)
    if (row.get("activate") is not True or row.get("controlled") is not True or row.get("lostKey") is not False
            or slots[slot] != 1 or alias is None or aliases[alias] != 1):
        return None
    return KeyActivityTarget(reference, slot, row["alias"])


def key_activity_target(installation_id: str, rows: list[dict[str, Any]], reference: str) -> KeyActivityTarget:
    """Resolve the same opaque Keyring member with independent current selectors."""
    slots = Counter(str(row["lix"]) for row in rows if _wire_id(row.get("lix")))
    matches = [row for row in rows if _keyring_identity(installation_id, row, slots[str(row.get("lix"))] == 1) == reference]
    if len(matches) != 1:
        raise ManagementError("The selected key could not be verified")
    aliases = Counter(_activity_alias(row) for row in rows)
    target = _activity_target(matches[0], reference, slots, aliases)
    if target is None:
        raise ManagementError("The selected key has no verified private timeline")
    return target


def key_alias_input(row: Mapping[str, Any], alias: str | None) -> dict[str, Any]:
    """Construct an alias-only edit after validating all preserved settings."""
    if any(type(row.get(field)) is not bool for field in ("activate", "controlled", "sendEmail", "sendPush")):
        raise ManagementError("Verisure returned incomplete key settings")
    return {**_preserved_key_input(row, alias), "sendEmail": row["sendEmail"], "sendPush": row["sendPush"]}


def _preserved_key_input(row: Mapping[str, Any], alias: str | None) -> dict[str, Any]:
    if (
        not all(field in row for field in ("workOrder", "armType", "user", "alias"))
        or row["workOrder"] is not None and not _wire_id(row["workOrder"])
        or row["armType"] is not None and not _wire_id(row["armType"])
        or row["alias"] is not None and not isinstance(row["alias"], str)
    ):
        raise ManagementError("Verisure returned incomplete key settings")
    user = row["user"]
    if user is not None and (not isinstance(user, Mapping) or not _wire_id(user.get("idUser"))):
        raise ManagementError("Verisure returned an unidentified key owner")
    result = {
        "lix": row["lix"],
        "lixCu": row["lixCu"],
        "keyType": row["keyType"],
        "armtype": row["armType"],
        "workorder": row["workOrder"],
        "serialNumber": row["serialNumber"],
        "alias": alias,
        "activate": 0,
        "controlled": 0,
        "oldUserId": None,
    }
    if user is not None:
        result.update(oldUserId=user["idUser"], newUserId=user["idUser"])
    return result


def key_activation_observation(
    scope: KeyActivationScope, rows: list[dict[str, Any]], reference: str,
) -> tuple[KeyActivationBaseline, dict[str, Any]]:
    """Resolve an exact hardware Keyring ID and build its preserved wire fields."""
    row, patch = _selected_key_fields(scope.installation_id, rows, reference)
    fields = json.dumps([patch, row["controlled"]], sort_keys=True)
    baseline = KeyActivationBaseline(scope, reference, patch["alias"], row["activate"], row["user"] is not None,
                                     sha256(fields.encode()).hexdigest())
    return baseline, patch


def key_assignment_observation(
    scope: KeyActivationScope, rows: list[dict[str, Any]], reference: str,
) -> tuple[AssignmentKey, dict[str, Any]]:
    """Keep the old owner separate from the fingerprint of unrelated settings."""
    row, patch = _selected_key_fields(scope.installation_id, rows, reference)
    unchanged = {name: value for name, value in patch.items() if name not in {"oldUserId", "newUserId"}}
    fields = json.dumps([unchanged, row["controlled"]], sort_keys=True)
    return AssignmentKey(reference, row["keyType"], str(row["lixCu"]), patch["oldUserId"],
                         patch["alias"], row["activate"], sha256(fields.encode()).hexdigest()), patch


def key_tracking_observation(
    scope: KeyActivationScope, rows: list[dict[str, Any]], reference: str,
) -> tuple[KeyTrackingBaseline, dict[str, Any]]:
    """Read settings separately from the fresh wire fields a change must preserve."""
    slots = Counter(str(row["lix"]) for row in rows if _wire_id(row.get("lix")))
    matches = [row for row in rows if _keyring_identity(scope.installation_id, row, slots[str(row.get("lix"))] == 1) == reference]
    if len(matches) != 1 or slots[str(matches[0]["lix"])] != 1:
        raise ManagementError("The selected key does not have an unambiguous tracking address")
    row = matches[0]
    patch = _tracking_key_fields(scope.installation_id, row, rows, scope.partitioned)
    fields = json.dumps(patch, sort_keys=True)
    return KeyTrackingBaseline(scope, reference, patch["alias"], KeyTrackingSettings.observe(row), sha256(fields.encode()).hexdigest()), patch


def _tracking_candidate(installation_id: str, row: dict[str, Any], rows: list[dict[str, Any]], reference: str | None,
                        slots: Counter[str], partitioned: bool, settings: KeyTrackingSettings) -> bool:
    if reference is None or slots[str(row["lix"])] != 1 or not settings.known or partitioned and not settings.controlled:
        return False
    try:
        _tracking_key_fields(installation_id, row, rows, partitioned)
    except ManagementError:
        return False
    return True


def _tracking_key_fields(installation_id: str, row: dict[str, Any], rows: list[dict[str, Any]], partitioned: bool) -> dict[str, Any]:
    if row.get("activate") is not True or row.get("lostKey") is not False:
        raise ManagementError("Tracking requires an active key with a verified lost-key status")
    alias = row.get("alias")
    if alias is not None and (not isinstance(alias, str) or len(alias) > 128 or bool(alias) and not alias.isprintable()):
        raise ManagementError("The selected key alias is unavailable")
    if row["lixCu"] is not None:
        _require_unique_hardware(row, rows)
    elif partitioned or key_reference(installation_id, row, unique_slot=True) is None:
        raise ManagementError("The selected key does not have a verified legacy slot")
    patch = _preserved_key_input(row, alias)
    if partitioned and patch["oldUserId"] is None:
        raise ManagementError("The selected key has no verified user assignment")
    return patch


def key_tracking_input(preserved: Mapping[str, Any], request: KeyTrackingRequest) -> dict[str, Any]:
    """Keep the delta relative to the original review for both write stages."""
    settings = request.desired
    control_delta = 0 if settings.controlled == request.baseline.settings.controlled else (1 if settings.controlled else 2)
    return {**preserved, "controlled": control_delta, "sendEmail": settings.email, "sendPush": settings.push}


def _selected_key_fields(installation_id: str, rows: list[dict[str, Any]], reference: str) -> tuple[dict[str, Any], dict[str, Any]]:
    matches = [row for row in rows if _keyring_identity(installation_id, row, False) == reference]
    if len(matches) != 1:
        raise ManagementError("The selected key does not have an unambiguous hardware binding")
    row = matches[0]
    return row, _key_activation_fields(row, rows)


def _key_activation_fields(row: dict[str, Any], rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Validate complete fields and each unique address used by the provider."""
    _require_unique_hardware(row, rows)
    patch = key_alias_input(row, row.get("alias"))
    alias = patch["alias"]
    if row.get("lostKey") is not False or alias is not None and (len(alias) > 128 or bool(alias) and not alias.isprintable()):
        raise ManagementError("Verisure did not confirm a complete key activation baseline")
    return patch


def _require_unique_hardware(row: dict[str, Any], rows: list[dict[str, Any]]) -> None:
    if (
        any(str(row[field]) == "0" for field in ("lixCu", "serialNumber"))
        or any(sum(str(other.get(field)) == str(row[field]) for other in rows) != 1
               for field in ("lix", "lixCu", "serialNumber"))
    ):
        raise ManagementError("The selected key does not have an unambiguous hardware binding")
