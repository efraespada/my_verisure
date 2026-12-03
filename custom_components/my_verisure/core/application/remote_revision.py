"""Installation-scoped observation of the last reported remote inspection."""

from base64 import b64decode
from calendar import monthrange
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import date
from hashlib import sha256
import json
import re
from typing import Any, Protocol

from .management import ManagementAction, ManagementContext, ManagementError

_UNAVAILABLE = "Current remote inspection date is unavailable"
REPORT_UNAVAILABLE = "The remote inspection report is unavailable"
REPORT_MAX_BYTES = 8 * 1024 * 1024
_REPORT_PREFIX = "data:application/pdf;base64,"


@dataclass(frozen=True, repr=False)
class RemoteRevisionScope:
    """Bind the already observed installation identity, entitlement and session."""

    binding: str

    @classmethod
    def open(cls, context: ManagementContext, session: object) -> "RemoteRevisionScope":
        if (not context.supports(ManagementAction.GET_LAST_REMOTE_REVISION, None)
                or not isinstance(session, str) or not session
                or not context.capabilities):
            raise ManagementError(_UNAVAILABLE)
        material = (context.installation_id, context.panel, context.capabilities, context.inst_ibs,
                    sorted({"66", "67", "97"} & context.services.keys()), session)
        return cls(sha256(json.dumps(material).encode()).hexdigest())

    def variables(self, context: ManagementContext, session: object) -> dict[str, Any]:
        if self != self.open(context, session):
            raise ManagementError(_UNAVAILABLE)
        return {"instIBS": context.inst_ibs}


@dataclass(frozen=True, repr=False)
class RemoteRevisionRead:
    """Recheck the live owner scope immediately around the paced request."""

    scope: RemoteRevisionScope
    current_scope: Callable[[], RemoteRevisionScope | None]

    def require_current(self) -> None:
        if self.current_scope() != self.scope:
            raise ManagementError(_UNAVAILABLE)


@dataclass(frozen=True, repr=False)
class RemoteRevisionReportRead:
    """The report must address the exact date observed under the live scope."""

    scope: RemoteRevisionScope
    date: date
    require_current: Callable[[], None]

    def upload_date(self, context: ManagementContext, session: object) -> str:
        if self.scope != RemoteRevisionScope.open(context, session):
            raise ManagementError(REPORT_UNAVAILABLE)
        self.require_current()
        return self.date.isoformat()


class RemoteRevisionReportRepository(Protocol):
    """The private report bypasses ordinary management responses."""

    async def remote_revision_report(self, context: ManagementContext, read: RemoteRevisionReportRead) -> bytes:
        ...


def report_date_is_recent(reported: date, today: date) -> bool:
    """Use the official strict three-calendar-month cutoff with month-end clamping."""
    year, month = divmod(today.year * 12 + today.month - 4, 12)
    if year < 1:
        return False
    month += 1
    start = date(year, month, min(today.day, monthrange(year, month)[1]))
    return start < reported <= today


def report_contents(payload: object) -> bytes:
    """Bound and decode the known PDF envelope without proxying a provider URL."""
    value = payload.get("data") if isinstance(payload, Mapping) else None
    if not isinstance(value, str):
        raise ManagementError(REPORT_UNAVAILABLE)
    value = value.removeprefix(_REPORT_PREFIX)
    if not 0 < len(value) <= 4 * ((REPORT_MAX_BYTES + 2) // 3):
        raise ManagementError(REPORT_UNAVAILABLE)
    try:
        content = b64decode(value, validate=True)
    except ValueError:
        raise ManagementError(REPORT_UNAVAILABLE) from None
    if (len(content) > REPORT_MAX_BYTES or re.match(rb"%PDF-[0-9]\.[0-9](?:\r|\n)", content) is None
            or not content.rstrip(b" \t\r\n\x00").endswith(b"%%EOF")):
        raise ManagementError(REPORT_UNAVAILABLE)
    return content


def revision_date(value: object) -> date | None:
    """Preserve a calendar date without assuming an occurrence timezone."""
    if not isinstance(value, str) or re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value) is None:
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        return None


def remote_revision(payload: object) -> dict[str, str | None]:
    """Project the provider date alone. An absent date is an unknown result."""
    if not isinstance(payload, Mapping) or payload.get("res") != "OK":
        raise ManagementError(_UNAVAILABLE)
    revision = payload.get("lastRemoteRevision")
    parsed = revision_date(revision.get("date")) if isinstance(revision, Mapping) else None
    return {"date": parsed.isoformat() if parsed else None}


def validate_revision_result(result: object) -> str | None:
    if not isinstance(result, Mapping) or set(result) != {"date"}:
        raise ManagementError(_UNAVAILABLE)
    value = result["date"]
    if value is not None and revision_date(value) is None:
        raise ManagementError(_UNAVAILABLE)
    return value
