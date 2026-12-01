"""Pure validation and identity rules for technical maintenance appointments."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date
from hashlib import sha256
import re
from typing import Any

from .management import ManagementAction, ManagementError, management_reference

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
    if not isinstance(value, str) or re.fullmatch(r"\d{4}-\d{2}-\d{2}", value) is None:
        raise ManagementError("Use an appointment date in YYYY-MM-DD format")
    try:
        return date.fromisoformat(value).isoformat()
    except ValueError:
        raise ManagementError("Use a valid appointment date") from None


def appointment_slot(value: object) -> str:
    """Validate a time range while preserving its exact provider spelling."""
    if (
        not isinstance(value, str) or len(value) > 31
        or re.fullmatch(r"\d{1,2}(?::\d{2})? *- *\d{1,2}(?::\d{2})?", value) is None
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


@dataclass(frozen=True)
class AppointmentIntent:
    """A read, booking or cancellation selected by a Verisure owner."""

    reference: str
    date: str | None = None
    slot: str | None = None
    reason: str | None = None

    @classmethod
    def parse(cls, action: ManagementAction, values: Mapping[str, Any]) -> AppointmentIntent:
        reference = management_reference(values.get("appointment_ref"), "List maintenance appointments")
        if action is ManagementAction.LIST_MAINTENANCE_SLOTS:
            return cls(reference, date=appointment_date(values.get("date_from")))
        if values.get("confirm") is not True:
            raise ManagementError("Confirm the appointment change")
        if action is ManagementAction.SCHEDULE_MAINTENANCE:
            return cls(reference, date=appointment_date(values.get("date")), slot=appointment_slot(values.get("slot")))
        reason = values.get("reason")
        if not isinstance(reason, str) or reason not in CANCELLATION_REASONS:
            raise ManagementError("Choose a supported cancellation reason")
        return cls(reference, reason=reason)
