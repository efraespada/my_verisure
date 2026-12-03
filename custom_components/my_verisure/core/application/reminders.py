"""Identity and bounded edits for legacy Conéctame reminders.

Generated with ha-integration@aurora-smart-home v1.1.0
https://github.com/tonylofgren/aurora-smart-home
"""

from collections.abc import Mapping
from datetime import date
from hashlib import sha256
import json
import re
from typing import Any

from .management import ManagementError


_CONDITIONS = ("TOTAL", "PARCIAL", "PERIMETRAL")
_INCOMPLETE = "Verisure returned an incomplete Conéctame reminder"


def reminder_reference(installation_id: str, identifier: object) -> str | None:
    """Keep the internal schedule ID scoped to the installation."""
    if (
        not isinstance(installation_id, str) or not installation_id.strip()
        or len(installation_id) > 128 or not installation_id.isprintable()
        or not isinstance(identifier, str) or re.fullmatch(r"[a-zA-Z0-9_-]{1,128}", identifier) is None
    ):
        return None
    return sha256(f"protect-me-v1\0{installation_id}\0{identifier}".encode()).hexdigest()


def reminder_name(value: object) -> str:
    """Require a printable, nonempty name within the integration's size bound."""
    if not isinstance(value, str) or not 1 <= len(value) <= 128 or not value.isprintable() or not value.strip():
        raise ManagementError("Use a Conéctame name with 1–128 printable characters")
    return value


def reminder_active(value: object) -> bool:
    """Require an explicit intended enablement state."""
    if type(value) is not bool:
        raise ManagementError("Choose whether the Conéctame reminder is active")
    return value


def _calendar_date(value: object) -> date:
    """Recognize a calendar date without converting it across time zones."""
    if not isinstance(value, str):
        raise ManagementError(_INCOMPLETE)
    day = value.removesuffix("T00:00:00.000Z").removesuffix("T00:00:00Z")
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", day) is None:
        raise ManagementError(_INCOMPLETE)
    try:
        return date.fromisoformat(day)
    except ValueError:
        raise ManagementError(_INCOMPLETE) from None


def reminder_edit_variables(row: Mapping[str, Any], name: str) -> dict[str, Any]:
    """Preserve the supported fields when editing a Conéctame reminder."""
    if not isinstance(row, Mapping) or reminder_reference("validation", row.get("idSch")) is None:
        raise ManagementError(_INCOMPLETE)
    name = reminder_name(name)
    days = row.get("days")
    time = row.get("time")
    if (
        row.get("action") not in _CONDITIONS
        or type(row.get("active")) is not bool
        or row.get("repeat") is not True
        or row.get("prenotification") is not False
        or any(row.get(flag) is not False for flag in ("onFly", "cancel", "postpone"))
        or "postponeTime" not in row or row["postponeTime"] is not None
        or not isinstance(days, str) or not re.fullmatch(r"[01]{7}", days) or "1" not in days
        or not isinstance(time, str) or not re.fullmatch(r"(?:[01][0-9]|2[0-3]):[0-5][0-9](?::[0-5][0-9])?", time)
        or "endDate" not in row
    ):
        raise ManagementError(_INCOMPLETE)
    start = _calendar_date(row.get("startDate"))
    end = _calendar_date(row["endDate"]) if row["endDate"] is not None else None
    if end is not None and end < start:
        raise ManagementError(_INCOMPLETE)
    return {
        "idSch": row["idSch"], "active": row["active"], "actionSch": row["action"],
        "startDate": f"{start.day:02}-{start.month:02}-{start.year:04}", "timeSch": time, "descSch": name, "daysSch": days,
        **({"endDate": f"{end.day:02}-{end.month:02}-{end.year:04}"} if end is not None else {}),
    }


def reminder_state(installation_id: str, row: Mapping[str, Any]) -> str:
    """Bind a displayed edit to the complete supported remote definition."""
    if not isinstance(row, Mapping) or reminder_reference(installation_id, row.get("idSch")) is None:
        raise ManagementError(_INCOMPLETE)
    definition = reminder_edit_variables(row, reminder_name(row.get("description")))
    return sha256(json.dumps(("protect-me-state-v1", installation_id, definition), sort_keys=True).encode()).hexdigest()
