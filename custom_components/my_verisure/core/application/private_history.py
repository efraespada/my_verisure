"""Bounded private historical reads, separate from live notification admission.

Generated with ha-integration@aurora-smart-home v1.1.0
https://github.com/tonylofgren/aurora-smart-home
"""

from __future__ import annotations

from collections.abc import Mapping
from copy import deepcopy
from dataclasses import dataclass
from datetime import date
from hashlib import sha256
import json
import re
from typing import Any, TypeGuard

from .management import ManagementError
from .activity_photos import ActivityPhotoCandidate, activity_photo_candidate

_INVALID = "Verisure returned an invalid private history page"
_REQUEST = "Choose a bounded history source, page and filter"


def _integer(value: object, maximum: int, minimum: int = 0) -> TypeGuard[int]:
    return type(value) is int and minimum <= value <= maximum


def _date(value: object) -> str:
    if not isinstance(value, str) or re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value) is None:
        raise ManagementError(_REQUEST)
    try:
        date.fromisoformat(value)
    except ValueError:
        raise ManagementError(_REQUEST) from None
    return value


@dataclass(frozen=True, repr=False)
class ActivityPage:
    """An explicit offset page; no native request, media or arbitrary input."""

    offset: int
    limit: int
    date_from: str | None
    date_to: str | None
    signal_types: tuple[int, ...]

    @classmethod
    def parse(cls, values: Mapping[str, Any]) -> ActivityPage:
        if not isinstance(values, Mapping) or set(values) - {"offset", "limit", "date_from", "date_to", "signal_types"}:
            raise ManagementError(_REQUEST)
        offset, limit = values.get("offset", 0), values.get("limit", 30)
        if not _integer(offset, 10000) or not _integer(limit, 30, 1):
            raise ManagementError(_REQUEST)
        start = _date(values["date_from"]) if "date_from" in values else None
        end = _date(values["date_to"]) if "date_to" in values else None
        if start is not None and end is not None and start > end:
            raise ManagementError(_REQUEST)
        signals = values.get("signal_types", [0])
        if not isinstance(signals, list) or not 1 <= len(signals) <= 128 or any(not _integer(value, 999999) for value in signals):
            raise ManagementError(_REQUEST)
        if 0 in signals and set(signals) != {0}:
            raise ManagementError(_REQUEST)
        return cls(offset, limit, start, end, tuple(sorted(set(signals))))

    def variables(self) -> dict[str, Any]:
        values: dict[str, Any] = {"offset": self.offset, "numRows": self.limit,
            "timeFilter": "BETWEENTIMESTAMPS" if self.date_from is not None or self.date_to is not None else "LASTMONTH",
            "singleActivityFilter": list(self.signal_types)}
        if self.date_from is not None:
            values["dateFrom"] = self.date_from + " 00:00:00"
        if self.date_to is not None:
            # Match the official timeline's 23:59:00 boundary without a zone conversion.
            values["dateTo"] = self.date_to + " 23:59:00"
        return values


@dataclass(frozen=True, repr=False)
class InboxPage:
    """The GraphQL categories are separate from native NEWS transport."""

    category: str
    page: int

    @classmethod
    def parse(cls, values: Mapping[str, Any]) -> InboxPage:
        if not isinstance(values, Mapping) or set(values) - {"category", "page"}:
            raise ManagementError(_REQUEST)
        category, page = values.get("category", "ALARM"), values.get("page", 0)
        if not isinstance(category, str) or category not in ("ALARM", "EVENT") or not _integer(page, 9999):
            raise ManagementError(_REQUEST)
        return cls(category, page)

    def variables(self) -> dict[str, Any]:
        return {"input": {"category": self.category, "page": self.page}}


def _text(value: object, maximum: int = 128, *, multiline: bool = False) -> str | None:
    if not isinstance(value, str) or len(value) > maximum:
        return None
    printable = value.replace("\n", " ").replace("\t", " ") if multiline else value
    return value if printable.isprintable() or value == "" else None


def _identity(value: object) -> str | None:
    if _integer(value, 2**63 - 1):
        return str(value)
    return value if isinstance(value, str) and 1 <= len(value) <= 128 and value.isprintable() else None


def _scope(installation: object) -> str:
    if not isinstance(installation, str) or not installation.strip() or len(installation) > 128 or not installation.isprintable():
        raise ManagementError(_INVALID)
    return installation


def _reference(installation: str, source: str, identity: object) -> str:
    return sha256(json.dumps([installation, source, identity], sort_keys=True).encode()).hexdigest()


def _rows(payload: object, field: str, limit: int) -> list[Mapping[str, Any]]:
    values = payload.get(field) if isinstance(payload, Mapping) else None
    if not isinstance(values, list) or len(values) > limit or any(not isinstance(value, Mapping) for value in values):
        raise ManagementError(_INVALID)
    return values


def merge_history_items(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Deduplicate projected identities and refuse contradictory copies."""
    seen: dict[str, dict[str, Any]] = {}
    result = []
    for item in items:
        reference = item["reference"]
        if reference is not None:
            if reference in seen:
                if seen[reference] != item:
                    raise ManagementError(_INVALID)
                continue
            seen[reference] = item
        result.append(item)
    return result


def _kind(value: object) -> str | int | None:
    return value if _integer(value, 999999) else _text(value, 64)


class ActivityPageResult(dict[str, Any]):
    """Carry the private resolver inputs separately from the service result fields."""

    def __init__(self, value: dict[str, Any], photos: tuple[ActivityPhotoCandidate, ...]) -> None:
        super().__init__(value)
        self.photos = photos


def activity_page(payload: object, request: ActivityPage, installation: object) -> dict[str, Any]:
    """Return private literal records, never live events or executable media."""
    scope = _scope(installation)
    rows = _rows(payload, "reg", request.limit)
    items = []
    photos = []
    for row in rows:
        identity = _identity(row.get("idSignal"))
        time, kind = _text(row.get("time"), 64), _kind(row.get("type"))
        device = _identity(row.get("device"))
        image, incident = row.get("img"), row.get("incidenceId")
        reference = _reference(scope, "activity", [identity, time, kind, device]) if identity is not None else None
        has_media = image > 0 if _integer(image, 999999) else None
        if reference is not None and identity is not None:
            candidate = activity_photo_candidate(reference, identity, device, has_media is True)
            if candidate is not None:
                photos.append(candidate)
        items.append({
            "reference": reference,
            "title": _text(row.get("alias")), "kind": kind, "signal_type": _kind(row.get("signalType")),
            "device_name": _text(row.get("deviceName")), "actor": _text(row.get("myVerisureUser")),
            "source": _text(row.get("source")), "occurred_at": time,
            "has_media": has_media,
            "incident_reported": _identity(incident) is not None if "incidenceId" in row else None,
        })
    return ActivityPageResult({"items": merge_history_items(items), "offset": request.offset, "limit": request.limit,
                               "more_possible": len(rows) == request.limit}, tuple(photos))


def inbox_rows(payload: object, request: InboxPage) -> tuple[int, list[Mapping[str, Any]]]:
    """Validate the bounded provider page before reading or resolving a message."""
    rows = _rows(payload, "notifications", 200)
    assert isinstance(payload, Mapping)
    pages = payload.get("pages")
    if (payload.get("category") != request.category or not _integer(pages, 10000)
        or pages == 0 and (request.page != 0 or bool(rows)) or pages != 0 and request.page >= pages):
        raise ManagementError(_INVALID)
    return pages, rows


def inbox_message(row: Mapping[str, Any], category: str, installation: str) -> dict[str, Any]:
    """Project one literal inbox message without its provider identity."""
    identity = _identity(row.get("notificationId"))
    return {
        "reference": _reference(installation, "inbox_" + category, identity) if identity is not None else None,
        "title": _text(row.get("title"), 256), "body": _text(row.get("body"), 8192, multiline=True),
        "occurred_at": _text(row.get("creationDate"), 64),
        "unread": row["unread"] if type(row.get("unread")) is bool else None,
    }


def inbox_page(payload: object, request: InboxPage, installation: object) -> dict[str, Any]:
    """Observe body/read state without marking, following or deleting anything."""
    scope = _scope(installation)
    pages, rows = inbox_rows(payload, request)
    items = [inbox_message(row, request.category, scope) for row in rows]
    return {"category": request.category, "page": request.page, "pages": pages, "items": merge_history_items(items)}


def _count(value: object) -> int | None:
    if _integer(value, 1000000):
        return value
    if isinstance(value, str) and re.fullmatch(r"[0-9]{1,7}", value) and int(value) <= 1000000:
        return int(value)
    return None


def inbox_counts(payload: object) -> dict[str, Any]:
    """Sum only reported categories; never claim native NEWS completeness."""
    items = []
    seen = set()
    total: int | None = 0
    for row in _rows(payload, "categories", 32):
        category = row.get("category")
        if not isinstance(category, str) or re.fullmatch(r"[A-Z][A-Z0-9_]{0,31}", category) is None or category in seen:
            raise ManagementError(_INVALID)
        seen.add(category)
        count = _count(row.get("unread"))
        total = None if total is None or count is None else total + count
        items.append({"category": category, "unread": count})
    return {"categories": items, "reported_unread": total}


def validate_history_result(source: str, result: object, page: ActivityPage | InboxPage | None) -> dict[str, Any]:
    """Validate already projected data again before private shared publication."""
    flags: tuple[str, ...]
    kinds: tuple[str, ...]
    if not isinstance(result, Mapping):
        raise ManagementError(_INVALID)
    if source == "counts":
        if set(result) != {"categories", "reported_unread"}:
            raise ManagementError(_INVALID)
        for row in _rows(result, "categories", 32):
            if set(row) != {"category", "unread"} or row["unread"] is not None and not _integer(row["unread"], 1000000):
                raise ManagementError(_INVALID)
        total = result["reported_unread"]
        if total is not None and not _integer(total, 32000000):
            raise ManagementError(_INVALID)
        normalized = inbox_counts(result)
        if normalized != result:
            raise ManagementError(_INVALID)
        return normalized
    if source == "activity" and isinstance(page, ActivityPage):
        if (set(result) != {"items", "offset", "limit", "more_possible"}
            or not _integer(result["offset"], 10000) or result["offset"] != page.offset
            or not _integer(result["limit"], 30, 1) or result["limit"] != page.limit
            or type(result["more_possible"]) is not bool):
            raise ManagementError(_INVALID)
        rows = _rows(result, "items", page.limit)
        text = {key: (64 if key == "occurred_at" else 128) for key in ("title", "device_name", "actor", "source", "occurred_at")}
        flags, kinds = ("has_media", "incident_reported"), ("kind", "signal_type")
    elif isinstance(page, InboxPage) and source == "inbox_" + page.category:
        if (set(result) != {"category", "page", "pages", "items"} or result["category"] != page.category
            or not _integer(result["page"], 9999) or result["page"] != page.page
            or not _integer(result["pages"], 10000)):
            raise ManagementError(_INVALID)
        rows = _rows(result, "items", 200)
        if result["pages"] == 0 and (page.page != 0 or bool(rows)) or result["pages"] != 0 and page.page >= result["pages"]:
            raise ManagementError(_INVALID)
        text = {"title": 256, "body": 8192, "occurred_at": 64}
        flags, kinds = ("unread",), ()
    else:
        raise ManagementError(_INVALID)
    fields = {"reference", *text, *flags, *kinds}
    for row in rows:
        if set(row) != fields:
            raise ManagementError(_INVALID)
        reference = row["reference"]
        if reference is not None and (not isinstance(reference, str) or re.fullmatch(r"[a-f0-9]{64}", reference) is None):
            raise ManagementError(_INVALID)
        if (any(row[key] is not None and _text(row[key], maximum, multiline=key == "body") != row[key] for key, maximum in text.items())
            or any(row[key] is not None and type(row[key]) is not bool for key in flags)
            or any(row[key] is not None and _kind(row[key]) != row[key] for key in kinds)):
            raise ManagementError(_INVALID)
    return deepcopy(dict(result))
