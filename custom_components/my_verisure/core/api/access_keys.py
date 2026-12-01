"""Adapt physical key inventory and alias edits to the provider contract."""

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


def key_reference(installation_id: str, row: Mapping[str, Any]) -> str | None:
    """Derive a stable reference that changes if a physical slot is reused."""
    identifiers = tuple(row.get(field) for field in ("lix", "lixCu", "serialNumber"))
    kind = row.get("keyType")
    if not isinstance(kind, str) or kind not in _KEY_ALIAS_LIMITS or not all(map(_wire_id, identifiers)):
        return None
    parts = ("physical-key-v1", installation_id, kind, *map(str, identifiers))
    return sha256("\0".join(parts).encode()).hexdigest()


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
