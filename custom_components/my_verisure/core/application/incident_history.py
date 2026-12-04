"""Scope and project explicit Smart Notifications reads."""

from collections import OrderedDict
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from hashlib import sha256
import json
import re
from secrets import token_hex
from typing import NotRequired, Protocol, TypedDict

from .activity_detections import IMAGE_METADATA_SERVICE
from .incident_detections import IncidentDetections
from .incident_occupancy_report import OccupancyReport, prepare_occupancy_report
from .management import LEGACY_PANELS, PARTITION_PANELS, ManagementContext, ManagementError

INCIDENT_HISTORY_UNAVAILABLE = "The incident history for this installation is unavailable"
_MAX_INCIDENTS = 256
_LAST_TIMESTAMP = 253402300799  # 9999-12-31T23:59:59Z
_INCIDENT_NUMBER = re.compile(r"[A-Za-z0-9_-]{1,128}")
_DETAIL_NUMBER = re.compile(r"[1-9][0-9]{0,9}")
_MEDIA_ID = re.compile(r"[A-Za-z0-9_.:-]{1,128}")
_PHOTO_TEMPLATES = frozenset({"F1-Imagen-Fotodetector", "F3-Imagen-Informe"})
_SELECTION_SECONDS = 300
_MAX_ROSTERS = 8
_EVENT_KINDS = {
    "F1-DX": "disarmed",
    "F1-DX-FAST-MYVERISURE": "disarmed",
    "F1-Intrusion": "intrusion_signal",
    "F1-Imagen-Fotodetector": "camera_detection",
    "F3-Imagen-Informe": "camera_report",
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
    allows_detections: bool = field(default=False, compare=False)

    @classmethod
    def open(cls, context: ManagementContext, session: object) -> "IncidentHistoryScope":
        if ("520" not in context.services
                or not isinstance(context.panel, str) or context.panel not in LEGACY_PANELS | PARTITION_PANELS
                or not isinstance(context.capabilities, str) or not context.capabilities.strip()
                or not isinstance(session, str) or not session):
            raise ManagementError(INCIDENT_HISTORY_UNAVAILABLE)
        material = ("incident_history", context.installation_id, context.panel, context.capabilities, session)
        return cls(sha256(json.dumps(material).encode()).hexdigest(), IMAGE_METADATA_SERVICE in context.services)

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


class IncidentEventView(IncidentEvent):
    photo_reference: str | None


@dataclass(frozen=True, repr=False)
class IncidentObservedEvent:
    event: IncidentEvent
    media_id: str | None


@dataclass(frozen=True, repr=False)
class IncidentDetailObservation:
    incidence_date: int | None
    events: list[IncidentObservedEvent]
    report: OccupancyReport | None = None


class IncidentDetailView(TypedDict):
    incidence_date: int | None
    events: list[IncidentEventView]
    report_reference: NotRequired[str]


class IncidentImage(TypedDict):
    mime: str
    image: str


class IncidentGallery(TypedDict):
    images: list[IncidentImage]
    detections: NotRequired[IncidentDetections]


class IncidentHistoryRepository(Protocol):
    async def incident_history(
        self, context: ManagementContext, scope: IncidentHistoryScope, guard: Callable[[], None],
    ) -> IncidentHistoryObservation: ...

    async def incident_detail(
        self, context: ManagementContext, scope: IncidentHistoryScope, number: int, guard: Callable[[], None],
    ) -> IncidentDetailObservation: ...

    async def incident_images(
        self, context: ManagementContext, scope: IncidentHistoryScope, media_id: str, guard: Callable[[], None],
        *, include_detections: bool = False,
    ) -> IncidentGallery: ...

    async def incident_occupancy_report(
        self, context: ManagementContext, scope: IncidentHistoryScope, report: OccupancyReport,
        guard: Callable[[], None],
    ) -> bytes: ...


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


def _photo_id(row: Mapping[str, object], template: object) -> str | None:
    media_id = row.get("mediaId")
    transport = row.get("type")
    if (isinstance(template, str) and template in _PHOTO_TEMPLATES
            and (transport is None or isinstance(transport, str) and transport != "MEDIA_PLATFORM")
            and isinstance(media_id, str) and _MEDIA_ID.fullmatch(media_id)):
        return media_id
    return None


def incident_detail_observation(payload: object, number: int, panel: str) -> IncidentDetailObservation:
    """Accept events only when every row proves the exact selected incident."""
    if not isinstance(payload, list) or not 1 <= len(payload) <= _MAX_INCIDENTS:
        raise ManagementError(INCIDENT_HISTORY_UNAVAILABLE)
    dates: set[int] = set()
    events: list[IncidentObservedEvent] = []
    rows: list[Mapping[str, object]] = []
    for row in reversed(payload):
        if not isinstance(row, Mapping) or _detail_number(row.get("incidenceNumber")) != number:
            raise ManagementError(INCIDENT_HISTORY_UNAVAILABLE)
        if (date := _unix_time(row.get("incidenceDate"))) is not None:
            dates.add(date)
        template = row.get("template")
        kind = _EVENT_KINDS.get(template, "other") if isinstance(template, str) else "other"
        events.append(IncidentObservedEvent({"date": _unix_time(row.get("date")), "kind": kind}, _photo_id(row, template)))
        rows.append(row)
    if len(dates) > 1:
        raise ManagementError(INCIDENT_HISTORY_UNAVAILABLE)
    return IncidentDetailObservation(next(iter(dates), None), events, prepare_occupancy_report(number, rows[::-1], panel))


@dataclass(repr=False)
class _IncidentRoster:
    selections: dict[str, int]
    expires: float
    detail: str | None = None
    photos: dict[str, str] = field(default_factory=dict)
    report: tuple[str, OccupancyReport] | None = None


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

    def publish_detail(
        self, scope: IncidentHistoryScope, actor: str, incident: str, detail: IncidentDetailObservation, *, now: float,
    ) -> IncidentDetailView:
        self.require(scope, actor, incident, now=now)
        roster = self._rosters[actor]
        references: dict[str, str] = {}
        visible: list[IncidentEventView] = []
        for observed in detail.events:
            photo = None
            if observed.media_id is not None:
                photo = references.get(observed.media_id)
                if photo is None:
                    photo = references[observed.media_id] = token_hex(16)
            visible.append({"date": observed.event["date"], "kind": observed.event["kind"], "photo_reference": photo})
        roster.detail = incident
        roster.photos = {ref: media_id for media_id, ref in references.items()}
        roster.report = None
        result: IncidentDetailView = {"incidence_date": detail.incidence_date, "events": visible}
        if detail.report is not None:
            reference = token_hex(16)
            roster.report = reference, detail.report
            result["report_reference"] = reference
        return result

    def require_photo(
        self, scope: IncidentHistoryScope, actor: str, incident: str, photo: str, *, now: float,
    ) -> str:
        self.require(scope, actor, incident, now=now)
        roster = self._rosters[actor]
        media_id = roster.photos.get(photo) if roster.detail == incident else None
        if media_id is None:
            raise ManagementError(INCIDENT_HISTORY_UNAVAILABLE)
        return media_id

    def require_report(
        self, scope: IncidentHistoryScope, actor: str, incident: str, reference: str, *, now: float,
    ) -> OccupancyReport:
        number = self.require(scope, actor, incident, now=now)
        roster = self._rosters[actor]
        if roster.detail != incident or roster.report is None:
            raise ManagementError(INCIDENT_HISTORY_UNAVAILABLE)
        available, report = roster.report
        if reference != available or report.number != number:
            raise ManagementError(INCIDENT_HISTORY_UNAVAILABLE)
        return report
