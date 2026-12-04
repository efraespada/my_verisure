"""Private vacation schedule projection with provider wall-clock semantics."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import date
from hashlib import sha256
import json
import re
from typing import Protocol, TypedDict

from .management import LEGACY_PANELS, PARTITION_PANELS, ManagementContext, ManagementError


LONG_TERM_SCHEDULE_UNAVAILABLE = "The long-term connection schedule is unavailable"
_SERVICE = "505"
_FIELDS = ("id", "startDate", "endDate", "startHour", "endHour", "interior", "exterior")
_INTERIOR = ("UNKNOWN", "DISARM", "ARM_DAY", "ARM_NIGHT", "ARM_TOTAL")
_EXTERIOR = ("UNKNOWN", "DISARM_PERIMETER", "ARM_PERIMETER")
_ISO = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
_LOCAL_DATE = re.compile(r"[0-9]{2}-[0-9]{2}-[0-9]{4}")
_CLOCK = re.compile(r"(?:[01][0-9]|2[0-3]):[0-5][0-9]")


@dataclass(frozen=True, repr=False)
class LongTermScheduleScope:
    binding: str

    @classmethod
    def open(cls, context: ManagementContext, session: object) -> LongTermScheduleScope:
        if (context.panel not in LEGACY_PANELS | PARTITION_PANELS or _SERVICE not in context.services
                or not context.capabilities or not isinstance(session, str) or not session):
            raise ManagementError(LONG_TERM_SCHEDULE_UNAVAILABLE)
        material = ("long-term-schedule-v1", context.installation_id, context.panel, context.capabilities, session)
        return cls(sha256(json.dumps(material).encode()).hexdigest())

    def require_context(self, context: ManagementContext, session: object) -> None:
        if self != self.open(context, session):
            raise ManagementError(LONG_TERM_SCHEDULE_UNAVAILABLE)


class LongTermPeriod(TypedDict):
    start_date: str
    end_date: str
    start_time: str
    end_time: str
    interior: str | None
    exterior: str | None


class LongTermScheduleRepository(Protocol):
    async def long_term_schedule(
        self, context: ManagementContext, scope: LongTermScheduleScope, guard: Callable[[], None],
    ) -> LongTermPeriod | None:
        ...


def _calendar_date(value: object) -> str:
    if not isinstance(value, str):
        raise ManagementError(LONG_TERM_SCHEDULE_UNAVAILABLE)
    if _LOCAL_DATE.fullmatch(value):
        value = "-".join(reversed(value.split("-")))
    if _ISO.fullmatch(value) is None:
        raise ManagementError(LONG_TERM_SCHEDULE_UNAVAILABLE)
    try:
        return date.fromisoformat(value).isoformat()
    except ValueError:
        raise ManagementError(LONG_TERM_SCHEDULE_UNAVAILABLE) from None


def _clock_time(value: object) -> str:
    if not isinstance(value, str) or _CLOCK.fullmatch(value) is None:
        raise ManagementError(LONG_TERM_SCHEDULE_UNAVAILABLE)
    return value


def _mode(value: object, available: tuple[str, ...]) -> str | None:
    return value if isinstance(value, str) and value in available else None


def long_term_period(payload: object) -> LongTermPeriod | None:
    """Project a confirmed empty schedule or one complete period without IDs."""
    if not isinstance(payload, Mapping) or payload.get("res") != "OK" or "schedule" not in payload:
        raise ManagementError(LONG_TERM_SCHEDULE_UNAVAILABLE)
    row = payload["schedule"]
    if row is None:
        return None
    if not isinstance(row, Mapping) or not all(key in row for key in _FIELDS):
        raise ManagementError(LONG_TERM_SCHEDULE_UNAVAILABLE)
    if all(row[key] in ("", None) for key in _FIELDS):
        return None
    identifier = row["id"]
    if not isinstance(identifier, str) or not identifier.strip() or len(identifier) > 128 or not identifier.isprintable():
        raise ManagementError(LONG_TERM_SCHEDULE_UNAVAILABLE)
    start, end = _calendar_date(row["startDate"]), _calendar_date(row["endDate"])
    start_time, end_time = _clock_time(row["startHour"]), _clock_time(row["endHour"])
    if (end, end_time) <= (start, start_time):
        raise ManagementError(LONG_TERM_SCHEDULE_UNAVAILABLE)
    return {
        "start_date": start, "end_date": end, "start_time": start_time, "end_time": end_time,
        "interior": _mode(row["interior"], _INTERIOR), "exterior": _mode(row["exterior"], _EXTERIOR),
    }
