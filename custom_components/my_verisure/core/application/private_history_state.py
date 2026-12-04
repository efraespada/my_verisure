"""Volatile private pages with scope-bound explicit continuation and no polling.

Generated with ha-integration@aurora-smart-home v1.1.0
https://github.com/tonylofgren/aurora-smart-home
"""

from __future__ import annotations

from collections.abc import Mapping
from copy import deepcopy
from dataclasses import dataclass, replace
from hashlib import sha256
import json
import math
from typing import Any
from uuid import uuid4

from .inbox_read_state import InboxSelection
from .activity_photos import ACTIVITY_PHOTO_UNAVAILABLE, ActivityPhotoOrigin, ActivityPhotoOrigins, ActivityPhotoSelection
from .activity_export import ACTIVITY_EXPORT_UNAVAILABLE
from .management import LEGACY_PANELS, PARTITION_PANELS, ManagementAction as A, ManagementContext, ManagementError
from .private_history import ActivityPage, ActivityPageResult, InboxPage, merge_history_items, validate_history_result

HISTORY_ACTIONS = frozenset({A.LIST_ACTIVITY, A.LIST_INBOX, A.GET_INBOX_COUNTS})
_ACTIONS = {"activity": A.LIST_ACTIVITY, "inbox_ALARM": A.LIST_INBOX, "inbox_EVENT": A.LIST_INBOX, "counts": A.GET_INBOX_COUNTS}
Page = ActivityPage | InboxPage | None


def _clock(value: object) -> float:
    if not isinstance(value, (int, float)) or isinstance(value, bool) or value < 0 or value > 10**15 or not math.isfinite(value):
        raise ManagementError("Private history observation time is unavailable")
    return float(value)


def _values(page: Page) -> dict[str, Any]:
    if isinstance(page, ActivityPage):
        result: dict[str, Any] = {"offset": page.offset, "limit": page.limit, "signal_types": list(page.signal_types)}
        if page.date_from is not None:
            result["date_from"] = page.date_from
        if page.date_to is not None:
            result["date_to"] = page.date_to
        return result
    return {"category": page.category, "page": page.page} if isinstance(page, InboxPage) else {}


def _empty(previous: Mapping[str, Any] | None = None, state: str = "unknown") -> dict[str, Any]:
    return {"state": state, "value": None, "observed_at": None, "receipt": None, "expires_at": None, "next_cursor": None,
            "last_confirmed": deepcopy(previous["last_confirmed"]) if previous is not None else None}


@dataclass(frozen=True, repr=False)
class HistoryIntent:
    scope: str
    source: str
    page: Page
    append: bool
    opened_at: float
    deadline: float

    @property
    def values(self) -> dict[str, Any]:
        return _values(self.page)


class PrivateHistoryState:
    """Independent collections; historical records never become live events."""

    def __init__(self) -> None:
        self._instance_id = uuid4().hex
        self._scope: str | None = None
        self._sources: dict[str, dict[str, Any]] = {}
        self._next: dict[str, Page] = {}
        self._inbox_origins: dict[str, dict[str, tuple[InboxPage, float] | None]] = {}
        self._activity_photos = ActivityPhotoOrigins()
        self._pending: HistoryIntent | None = None
        self.revision = 0

    def clear(self) -> None:
        if self._scope is not None or self._sources or self._pending is not None:
            self.revision += 1
        self._scope = None
        self._sources.clear()
        self._next.clear()
        self._inbox_origins.clear()
        self._activity_photos.clear()
        self._pending = None

    def synchronize(self, context: ManagementContext | None, session: object) -> bool:
        scope, sources = None, []
        if (isinstance(context, ManagementContext) and isinstance(context.panel, str) and context.panel in LEGACY_PANELS | PARTITION_PANELS
            and isinstance(context.installation_id, str) and context.installation_id.strip() and len(context.installation_id) <= 128 and context.installation_id.isprintable()
            and isinstance(context.services, Mapping) and isinstance(context.capabilities, str) and context.capabilities.strip() and len(context.capabilities) <= 16384
            and isinstance(session, str) and session.strip() and len(session) <= 16384):
            sources = [key for key, action in _ACTIONS.items() if context.supports(action, None)]
            if sources:
                scope = sha256(json.dumps([context.installation_id, context.panel, context.capabilities, session, sources]).encode()).hexdigest()
        if scope is None or scope != self._scope:
            self.clear()
            self._scope = scope
            self._sources = {source: _empty() for source in sources} if scope is not None else {}
        return scope is not None

    def begin(self, context: ManagementContext, session: object, action: A, desired: Mapping[str, Any], *, now: float) -> HistoryIntent:
        opened = _clock(now)
        if (not self.synchronize(context, session) or not isinstance(action, A) or action not in HISTORY_ACTIONS
            or not context.supports(action, None) or not isinstance(desired, Mapping)):
            raise ManagementError("Private history scope is unavailable")
        self.expire(now=opened)
        if self._pending is not None:
            raise ManagementError("Another private history read is already in progress")
        append = "cursor" in desired
        page: Page
        if append:
            if set(desired) != {"cursor"} or not isinstance(desired["cursor"], str):
                raise ManagementError("Read a current history page before continuing")
            matches = [key for key, item in self._sources.items() if item["state"] == "confirmed" and item["next_cursor"] == desired["cursor"] and _ACTIONS[key] is action]
            if len(matches) != 1:
                raise ManagementError("Read a current history page before continuing")
            source = matches[0]
            page = self._next[source]
        elif action is A.LIST_ACTIVITY:
            source, page = "activity", ActivityPage.parse(desired)
        elif action is A.LIST_INBOX:
            page = InboxPage.parse(desired)
            source = "inbox_" + page.category
        else:
            if desired:
                raise ManagementError("Inbox counter reads do not accept changes or filters")
            source, page = "counts", None
        assert self._scope is not None
        token = HistoryIntent(self._scope, source, page, append, opened, opened + 300)
        self._sources[source] = _empty(self._sources[source], "pending")
        if not append:
            self._inbox_origins.pop(source, None)
            if source == "activity":
                self._activity_photos.clear()
        self._next.pop(source, None)
        self._pending = token
        self.revision += 1
        return token

    def _current(self, token: HistoryIntent) -> bool:
        return isinstance(token, HistoryIntent) and self._pending is token and self._scope == token.scope

    def fail(self, token: HistoryIntent) -> bool:
        if not self._current(token):
            return False
        self._sources[token.source] = _empty(self._sources[token.source], "unconfirmed")
        self._next.pop(token.source, None)
        self._inbox_origins.pop(token.source, None)
        if token.source == "activity":
            self._activity_photos.clear()
        self._pending = None
        self.revision += 1
        return True

    def confirm(self, token: HistoryIntent, result: object, *, now: float, observed_at: float) -> dict[str, Any] | None:
        if not self._current(token):
            return None
        try:
            current, wall = _clock(now), _clock(observed_at)
            if not token.opened_at <= current < token.deadline:
                raise ManagementError("Private history result requires reconciliation")
            value = validate_history_result(token.source, result, token.page)
            value["query"] = token.values
            previous = self._sources[token.source]["last_confirmed"]
            next_page: Page = None
            if token.page is not None:
                base = previous["value"] if token.append and previous is not None else {"items": [], "pages_read": []}
                combined = merge_history_items([*base["items"], *value["items"]])
                items = combined[:200]
                position = token.page.offset if isinstance(token.page, ActivityPage) else token.page.page
                pages_read = [*base["pages_read"], {"position": position, "observed_at": wall, "added": len(items) - len(base["items"])}]
                more = value["more_possible"] if isinstance(token.page, ActivityPage) else value["page"] + 1 < value["pages"]
                possible = replace(token.page, offset=token.page.offset + token.page.limit) if isinstance(token.page, ActivityPage) else replace(token.page, page=token.page.page + 1)
                bounded = len(items) < 200 and len(pages_read) < 20 and (possible.offset <= 10000 if isinstance(possible, ActivityPage) else possible.page <= 9999)
                if more and bounded:
                    next_page = possible
                if isinstance(token.page, InboxPage):
                    self._record_inbox_origins(token, value["items"], items, current + 300)
                elif isinstance(result, ActivityPageResult):
                    self._activity_photos.record(
                        result.photos, {row["reference"] for row in items if row["has_media"] is True},
                        current + 300, wall + 300,
                    )
                value.update(items=items, pages_read=pages_read, capped=len(combined) > 200 or more and not bounded)
            receipt = self.revision + 1
            cursor = sha256(json.dumps([self._scope, self._instance_id, token.source, receipt, _values(next_page)], sort_keys=True).encode()).hexdigest() if next_page is not None else None
            self._sources[token.source] = {"state": "confirmed", "value": deepcopy(value), "observed_at": wall,
                "receipt": receipt, "expires_at": current + 300, "next_cursor": cursor,
                "last_confirmed": {"value": deepcopy(value), "observed_at": wall}}
            if next_page is not None:
                self._next[token.source] = next_page
            self._pending = None
            self.revision += 1
            return {"instance_id": self._instance_id, "source": token.source, "receipt": receipt}
        except ManagementError:
            self.fail(token)
            return None

    def _record_inbox_origins(
        self, token: HistoryIntent, page_items: list[dict[str, Any]], retained: list[dict[str, Any]], deadline: float,
    ) -> None:
        assert isinstance(token.page, InboxPage)
        origins = self._inbox_origins.setdefault(token.source, {})
        for item in page_items:
            reference = item["reference"]
            if reference is not None:
                # A repeated reference on a later page has ambiguous provenance.
                origins[reference] = None if reference in origins else (token.page, deadline)
        self._inbox_origins[token.source] = {
            item["reference"]: origins[item["reference"]] for item in retained if item["reference"] is not None
        }

    @staticmethod
    def _editable(item: Mapping[str, Any]) -> bool:
        occurred = item["occurred_at"]
        return type(item["unread"]) is bool and isinstance(occurred, str) and bool(occurred.strip())

    def inbox_message(self, selection: InboxSelection, *, now: float) -> tuple[InboxPage, dict[str, Any]]:
        """Resolve the current receipt and its original page without trusting an offset."""
        self.expire(now=now)
        source = "inbox_" + selection.category
        item = self._sources.get(source)
        origin = self._inbox_origins.get(source, {}).get(selection.reference)
        unavailable = "Read the current inbox message before changing its read state"
        if (selection.instance != self._instance_id or item is None or item["state"] != "confirmed"
                or item["receipt"] != selection.receipt or origin is None or now >= origin[1]):
            raise ManagementError(unavailable)
        for row in item["value"]["items"]:
            if row["reference"] == selection.reference and self._editable(row):
                return origin[0], dict(row)
        raise ManagementError(unavailable)

    def invalidate_inbox_change(self, category: str) -> None:
        """Make old inbox/counter receipts non-actionable after a write attempt."""
        for source in ("inbox_" + category, "counts"):
            item = self._sources.get(source)
            if item is not None and item["state"] == "confirmed":
                self._sources[source] = _empty(item, "unconfirmed")
                self._next.pop(source, None)
                self._inbox_origins.pop(source, None)
                self.revision += 1

    def activity_photo(self, selection: ActivityPhotoSelection, *, now: float) -> ActivityPhotoOrigin:
        self.expire(now=now)
        item = self._sources.get("activity")
        if (selection.instance != self._instance_id or item is None or item["state"] != "confirmed"
                or selection.receipt != item["receipt"]):
            raise ManagementError(ACTIVITY_PHOTO_UNAVAILABLE)
        return self._activity_photos.resolve(selection.reference)

    def activity_export(self, instance: str, receipt: int, *, now: float) -> ActivityPage:
        self.expire(now=now)
        item = self._sources.get("activity")
        if (instance != self._instance_id or item is None or item["state"] != "confirmed"
                or item["receipt"] != receipt or not item["value"]["items"]):
            raise ManagementError(ACTIVITY_EXPORT_UNAVAILABLE)
        return replace(ActivityPage.parse(item["value"]["query"]), offset=0)

    def expire(self, *, now: float) -> None:
        current = _clock(now)
        if self._pending is not None and current >= self._pending.deadline:
            self.fail(self._pending)
        if self._activity_photos.expire(current):
            self.revision += 1
        for source, item in self._sources.items():
            if item["expires_at"] is not None and current >= item["expires_at"]:
                item.update(state="stale", value=None, expires_at=None, receipt=None, next_cursor=None)
                self._next.pop(source, None)
                self._inbox_origins.pop(source, None)
                if source == "activity":
                    self._activity_photos.clear()
                self.revision += 1

    def next_expiry(self) -> float | None:
        deadlines = [item["expires_at"] for item in self._sources.values() if item["expires_at"] is not None]
        if self._pending is not None:
            deadlines.append(self._pending.deadline)
        if (photo_deadline := self._activity_photos.next_expiry()) is not None:
            deadlines.append(photo_deadline)
        return min(deadlines) if deadlines else None

    def view(self, context: ManagementContext | None, session: object, *, now: float) -> dict[str, Any]:
        self.synchronize(context, session)
        self.expire(now=now)
        sources = {source: {key: deepcopy(value) for key, value in item.items() if key != "expires_at"} for source, item in self._sources.items()}
        for source, item in sources.items():
            if source.startswith("inbox_"):
                origins = self._inbox_origins.get(source, {})
                item["editable"] = [
                    row["reference"] for row in item["value"]["items"]
                    if (origin := origins.get(row["reference"])) is not None and now < origin[1] and self._editable(row)
                ] if item["state"] == "confirmed" else []
            if source == "activity" and item["state"] == "confirmed":
                photos = self._activity_photos.view()
                if photos:
                    item["photos"] = photos
        return {"instance_id": self._instance_id, "sources": sources}
