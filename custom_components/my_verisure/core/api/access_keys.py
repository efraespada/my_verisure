"""Adapt physical key inventory and alias edits to the provider contract."""

from collections import Counter
from collections.abc import Mapping
from hashlib import sha256
import re
from typing import Any

from ..application.management import ManagementError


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


def key_alias_input(row: Mapping[str, Any], alias: str) -> dict[str, Any]:
    """Construct an alias-only edit after validating all preserved settings."""
    if (
        not all(field in row for field in ("workOrder", "armType", "user", "alias"))
        or row["workOrder"] is not None and not _wire_id(row["workOrder"])
        or row["armType"] is not None and not _wire_id(row["armType"])
        or row["alias"] is not None and not isinstance(row["alias"], str)
        or any(type(row.get(field)) is not bool for field in ("activate", "controlled", "sendEmail", "sendPush"))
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
        "sendEmail": row["sendEmail"],
        "sendPush": row["sendPush"],
        "alias": alias,
        "activate": 0,
        "controlled": 0,
        "oldUserId": None,
    }
    if user is not None:
        result.update(oldUserId=user["idUser"], newUserId=user["idUser"])
    return result
