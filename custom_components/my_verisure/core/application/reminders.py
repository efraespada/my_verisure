"""Identity and safe alias edits for legacy Conéctame reminders."""

from collections.abc import Mapping
from datetime import date
from hashlib import sha256
import re
from typing import Any

from .management import ManagementError


_CONDITIONS = ("TOTAL", "PARCIAL", "PERIMETRAL")
_INCOMPLETE = "Verisure returned an incomplete Conéctame reminder"


def reminder_reference(installation_id: str, identifier: object) -> str | None:
    """Keep the internal schedule ID scoped to the installation."""
    if not isinstance(identifier, str) or re.fullmatch(r"[a-zA-Z0-9_-]{1,128}", identifier) is None:
        return None
    return sha256(f"protect-me-v1\0{installation_id}\0{identifier}".encode()).hexdigest()


def reminder_name(value: object) -> str:
    """Require a printable, nonempty name within the integration's size bound."""
    if not isinstance(value, str) or not 1 <= len(value) <= 128 or not value.isprintable() or not value.strip():
        raise ManagementError("Use a Conéctame name with 1–128 printable characters")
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
    """Preserve the fields of the supported form when only its name changes."""
    days = row.get("days")
    time = row.get("time")
    if (
        row.get("action") not in _CONDITIONS
        or type(row.get("active")) is not bool
        or row.get("repeat") is not True
        or row.get("prenotification") is not False
        or not isinstance(days, str) or not re.fullmatch(r"[01]{7}", days) or "1" not in days
        or not isinstance(time, str) or not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d(?::[0-5]\d)?", time)
        or "endDate" not in row
    ):
        raise ManagementError(_INCOMPLETE)
    start = _calendar_date(row.get("startDate"))
    end = _calendar_date(row["endDate"]) if row["endDate"] is not None else None
    if end is not None and end < start:
        raise ManagementError(_INCOMPLETE)
    return {
        "idSch": row["idSch"], "active": row["active"], "actionSch": row["action"],
        "startDate": start.strftime("%d-%m-%Y"), "timeSch": time, "descSch": name, "daysSch": days,
        **({"endDate": end.strftime("%d-%m-%Y")} if end is not None else {}),
    }
