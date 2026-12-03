"""Scope and project an explicit read of the Smart Notifications incident list."""

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from hashlib import sha256
import json
import re
from typing import Protocol, TypedDict

from .management import LEGACY_PANELS, PARTITION_PANELS, ManagementContext, ManagementError

INCIDENT_HISTORY_UNAVAILABLE = "The incident history for this installation is unavailable"
_MAX_INCIDENTS = 256
_LAST_TIMESTAMP = 253402300799  # 9999-12-31T23:59:59Z
_INCIDENT_NUMBER = re.compile(r"[A-Za-z0-9_-]{1,128}")


@dataclass(frozen=True, repr=False)
class IncidentHistoryScope:
    binding: str

    @classmethod
    def open(cls, context: ManagementContext, session: object) -> "IncidentHistoryScope":
        if ("520" not in context.services
                or not isinstance(context.panel, str) or context.panel not in LEGACY_PANELS | PARTITION_PANELS
                or not isinstance(context.capabilities, str) or not context.capabilities.strip()
                or not isinstance(session, str) or not session):
            raise ManagementError(INCIDENT_HISTORY_UNAVAILABLE)
        material = ("incident_history", context.installation_id, context.panel, context.capabilities, session)
        return cls(sha256(json.dumps(material).encode()).hexdigest())

    def require(self, context: ManagementContext, session: object) -> None:
        if self != self.open(context, session):
            raise ManagementError(INCIDENT_HISTORY_UNAVAILABLE)


class IncidentRow(TypedDict):
    date: int | None
    open: bool | None


class IncidentHistoryView(TypedDict):
    incidents: list[IncidentRow]
    omitted: int


class IncidentHistoryRepository(Protocol):
    async def incident_history(
        self, context: ManagementContext, scope: IncidentHistoryScope, guard: Callable[[], None],
    ) -> IncidentHistoryView: ...


def _unix_time(value: object) -> int | None:
    if isinstance(value, str) and re.fullmatch(r"[0-9]{1,12}", value):
        value = int(value)
    return value if type(value) is int and 0 < value <= _LAST_TIMESTAMP else None


def incident_history_view(payload: object) -> IncidentHistoryView:
    """Keep the official reverse display order and use IDs only to reconcile rows."""
    rows = payload.get("incidences") if isinstance(payload, Mapping) else None
    if not isinstance(rows, list) or len(rows) > _MAX_INCIDENTS:
        raise ManagementError(INCIDENT_HISTORY_UNAVAILABLE)

    incidents: dict[str, IncidentRow] = {}
    omitted = 0
    for row in reversed(rows):
        if not isinstance(row, Mapping):
            omitted += 1
            continue
        number = row.get("incidenceNumber")
        if type(number) is int and 0 < number <= 2**53 - 1:
            number = str(number)
        if not isinstance(number, str) or _INCIDENT_NUMBER.fullmatch(number) is None:
            omitted += 1
            continue
        opened = row.get("open")
        observed: IncidentRow = {"date": _unix_time(row.get("date")), "open": opened if type(opened) is bool else None}
        if incidents.setdefault(number, observed) != observed:
            raise ManagementError(INCIDENT_HISTORY_UNAVAILABLE)
    return {"incidents": list(incidents.values()), "omitted": omitted}
