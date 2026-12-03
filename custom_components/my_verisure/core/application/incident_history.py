"""Scope and project explicit Smart Notifications reads."""

from collections import OrderedDict
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from hashlib import sha256
import json
import re
from secrets import token_hex
from typing import Protocol, TypedDict

from .management import LEGACY_PANELS, PARTITION_PANELS, ManagementContext, ManagementError

INCIDENT_HISTORY_UNAVAILABLE = "The incident history for this installation is unavailable"
_MAX_INCIDENTS = 256
_LAST_TIMESTAMP = 253402300799  # 9999-12-31T23:59:59Z
_INCIDENT_NUMBER = re.compile(r"[A-Za-z0-9_-]{1,128}")
_DETAIL_NUMBER = re.compile(r"[1-9][0-9]{0,9}")
_SELECTION_SECONDS = 300
_MAX_ROSTERS = 8
_EVENT_KINDS = {
    "F1-DX": "disarmed",
    "F1-DX-FAST-MYVERISURE": "disarmed",
    "F1-Intrusion": "intrusion_signal",
    "F1-Imagen-Fotodetector": "camera_detection",
    "F1-Wifi-Sensing": "wifi_sensing",
    "F2-Contacts-round": "contact_round",
    "F2-Verify-1": "verification",
    "F2-Verify-2": "verification",
    "F2-Close-Incident": "closed",
    "F3-Guardian": "guard_service",
    "F3-Police": "police",
    "F3-Incoming": "incoming_contact",
}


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


class IncidentSelectionRow(IncidentRow):
    reference: str | None


class IncidentHistoryView(TypedDict):
    incidents: list[IncidentSelectionRow]
    omitted: int


@dataclass(frozen=True, repr=False)
class IncidentHistoryObservation:
    rows_by_number: Mapping[str, IncidentRow]
    omitted: int


class IncidentEvent(TypedDict):
    date: int | None
    kind: str


class IncidentDetailView(TypedDict):
    incidence_date: int | None
    events: list[IncidentEvent]


class IncidentHistoryRepository(Protocol):
    async def incident_history(
        self, context: ManagementContext, scope: IncidentHistoryScope, guard: Callable[[], None],
    ) -> IncidentHistoryObservation: ...

    async def incident_detail(
        self, context: ManagementContext, scope: IncidentHistoryScope, number: int, guard: Callable[[], None],
    ) -> IncidentDetailView: ...


def _unix_time(value: object) -> int | None:
    if isinstance(value, str) and re.fullmatch(r"[0-9]{1,12}", value):
        value = int(value)
    return value if type(value) is int and 0 < value <= _LAST_TIMESTAMP else None


def incident_history_observation(payload: object) -> IncidentHistoryObservation:
    """Keep the official reverse display order and reconcile rows by provider identity."""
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
    return IncidentHistoryObservation(incidents, omitted)


def _detail_number(value: object) -> int | None:
    if isinstance(value, str) and _DETAIL_NUMBER.fullmatch(value):
        value = int(value)
    return value if type(value) is int and 0 < value <= 2147483647 else None


def incident_detail_view(payload: object, number: int) -> IncidentDetailView:
    """Accept events only when every row proves the exact selected incident."""
    if not isinstance(payload, list) or not 1 <= len(payload) <= _MAX_INCIDENTS:
        raise ManagementError(INCIDENT_HISTORY_UNAVAILABLE)
    dates: set[int] = set()
    events: list[IncidentEvent] = []
    for row in reversed(payload):
        if not isinstance(row, Mapping) or _detail_number(row.get("incidenceNumber")) != number:
            raise ManagementError(INCIDENT_HISTORY_UNAVAILABLE)
        if (date := _unix_time(row.get("incidenceDate"))) is not None:
            dates.add(date)
        template = row.get("template")
        kind = _EVENT_KINDS.get(template, "other") if isinstance(template, str) else "other"
        events.append({"date": _unix_time(row.get("date")), "kind": kind})
    if len(dates) > 1:
        raise ManagementError(INCIDENT_HISTORY_UNAVAILABLE)
    return {"incidence_date": next(iter(dates), None), "events": events}


@dataclass(frozen=True, repr=False)
class _IncidentRoster:
    selections: dict[str, int]
    expires: float


class IncidentSelections:
    """Retain the latest bounded roster per browser session within one provider scope."""

    def __init__(self) -> None:
        self._scope: IncidentHistoryScope | None = None
        self._rosters: OrderedDict[str, _IncidentRoster] = OrderedDict()

    def synchronize(self, scope: IncidentHistoryScope | None) -> None:
        if scope != self._scope:
            self._rosters.clear()
            self._scope = scope

    def expire(self, now: float) -> float | None:
        while self._rosters:
            first = next(iter(self._rosters.values()))
            if first.expires > now:
                return first.expires
            self._rosters.popitem(last=False)
        return None

    def publish(
        self, scope: IncidentHistoryScope, actor: str, observation: IncidentHistoryObservation, *, now: float,
    ) -> IncidentHistoryView:
        self.synchronize(scope)
        self.expire(now)
        self._rosters.pop(actor, None)
        references: dict[str, int] = {}
        visible: list[IncidentSelectionRow] = []
        for key, row in observation.rows_by_number.items():
            number = _detail_number(key)
            reference = None
            if number is not None:
                reference = token_hex(16)
                references[reference] = number
            visible.append({"date": row["date"], "open": row["open"], "reference": reference})
        if references:
            self._rosters[actor] = _IncidentRoster(references, expires=now + _SELECTION_SECONDS)
            if len(self._rosters) > _MAX_ROSTERS:
                self._rosters.popitem(last=False)
        return {"incidents": visible, "omitted": observation.omitted}

    def require(self, scope: IncidentHistoryScope, actor: str, reference: str, *, now: float) -> int:
        self.expire(now)
        roster = self._rosters.get(actor)
        number = roster.selections.get(reference) if roster is not None and self._scope == scope else None
        if number is None:
            raise ManagementError(INCIDENT_HISTORY_UNAVAILABLE)
        return number
