"""Pure validation and identity rules for technical maintenance appointments."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date
from hashlib import sha256
import json
import math
import re
from typing import Any

from .management import (
    APPOINTMENT_ACTIONS, ManagementAction, ManagementError, management_reference,
)

CANCELLATION_REASONS = ("canNot", "dontWant")


def maintenance_id(value: object) -> str | None:
    """Accept an identifier that can be reused as a GraphQL string."""
    if type(value) is int:
        value = str(value)
    if isinstance(value, str) and re.fullmatch(r"[a-zA-Z0-9_-]{1,128}", value):
        return value
    return None


def appointment_reference(installation_id: str, identifier: str) -> str:
    """Bind the public reference to a private per-installation appointment."""
    material = f"maintenance-v1\0{installation_id}\0{identifier}"
    return sha256(material.encode()).hexdigest()


def battery_reference(installation_id: str, identifier: str) -> str:
    """Bind the public reference to a private per-installation battery task."""
    material = f"battery-v1\0{installation_id}\0{identifier}"
    return sha256(material.encode()).hexdigest()


def appointment_date(value: object) -> str:
    """Validate the date format sent by the official scheduling form."""
    if not isinstance(value, str) or re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value) is None:
        raise ManagementError("Use an appointment date in YYYY-MM-DD format")
    try:
        return date.fromisoformat(value).isoformat()
    except ValueError:
        raise ManagementError("Use a valid appointment date") from None


def appointment_slot(value: object) -> str:
    """Validate a time range while preserving its exact provider spelling."""
    if (
        not isinstance(value, str) or len(value) > 31
        or re.fullmatch(r"[0-9]{1,2}(?::[0-9]{2})? *- *[0-9]{1,2}(?::[0-9]{2})?", value) is None
    ):
        raise ManagementError("Use a time slot returned by Verisure")
    start, end = slot_clock(value)
    if not ((0, 0) <= start < end <= (24, 0)) or any(minute > 59 for _, minute in (start, end)):
        raise ManagementError("Use a valid appointment time range")
    return value


def slot_clock(value: str) -> tuple[tuple[int, int], ...]:
    """Normalize short and displayed time ranges for confirmation."""
    clocks = []
    for part in value.split("-"):
        hour, _, minute = part.strip().partition(":")
        clocks.append((int(hour), int(minute) if minute else 0))
    return tuple(clocks)


def appointment_revision(installation_id: str, row: Mapping[str, Any]) -> str | None:
    """Digest a readable eligible visit; this is not an atomic server version.

    Missing optional metadata differs from null, false and zero. Unknown
    suspension, a partial schedule or malformed metadata cannot authorize an edit.
    The caller must separately establish unique identity and current permission.
    """
    identifier = maintenance_id(row.get("id"))
    if identifier is None or row.get("suspended") is not False:
        return None
    if "date" not in row or "slot" not in row:
        return None
    if row["date"] is not None or row["slot"] is not None:
        try:
            appointment_date(row["date"])
            appointment_slot(row["slot"])
        except ManagementError:
            return None
    metadata = {field: row[field] for field in ("duration", "type") if field in row}
    if any(not _revision_scalar(value) for value in metadata.values()):
        return None
    material = [
        "appointment-observation-v1", installation_id, identifier,
        row["date"], row["slot"], False, metadata,
    ]
    return sha256(json.dumps(material, sort_keys=True, allow_nan=False).encode()).hexdigest()


def _revision_scalar(value: object) -> bool:
    """Bound unknown metadata without assigning a unit or interpreting its type."""
    if value is None or type(value) is bool:
        return True
    if type(value) is int or type(value) is float:
        return -2**53 < value < 2**53 and math.isfinite(value)
    return isinstance(value, str) and len(value) <= 128


@dataclass(frozen=True)
class AppointmentIntent:
    """A read, booking or cancellation selected by a Verisure owner."""

    reference: str
    date: str | None = None
    slot: str | None = None
    reason: str | None = None
    expected_revision: str | None = None

    @classmethod
    def parse(cls, action: ManagementAction, values: Mapping[str, Any]) -> AppointmentIntent:
        if not isinstance(action, ManagementAction) or action not in APPOINTMENT_ACTIONS:
            raise ManagementError("Choose a supported appointment operation")
        if not isinstance(values, Mapping):
            raise ManagementError("Use appointment operation fields")
        revision = None
        if "expected_revision" in values:
            revision = management_reference(
                values["expected_revision"], "Read the current maintenance appointment",
            )
        reference = management_reference(values.get("appointment_ref"), "List maintenance appointments")
        if action is ManagementAction.LIST_MAINTENANCE_SLOTS:
            return cls(
                reference, date=appointment_date(values.get("date_from")),
                expected_revision=revision,
            )
        if values.get("confirm") is not True:
            raise ManagementError("Confirm the appointment change")
        if action is ManagementAction.SCHEDULE_MAINTENANCE:
            return cls(
                reference, date=appointment_date(values.get("date")),
                slot=appointment_slot(values.get("slot")), expected_revision=revision,
            )
        reason = values.get("reason")
        if not isinstance(reason, str) or reason not in CANCELLATION_REASONS:
            raise ManagementError("Choose a supported cancellation reason")
        return cls(reference, reason=reason, expected_revision=revision)
