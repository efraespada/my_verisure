"""Installation-scoped observation of the last reported remote inspection."""

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import date
from hashlib import sha256
import json
import re
from typing import Any

from .management import ManagementAction, ManagementContext, ManagementError

_UNAVAILABLE = "Current remote inspection date is unavailable"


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
