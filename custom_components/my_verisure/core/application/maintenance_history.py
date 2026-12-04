"""Bound the private projection of completed Verisure maintenance visits."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from hashlib import sha256
import json
from typing import Protocol, TypedDict

from .management import ManagementAction, ManagementContext, ManagementError


MAINTENANCE_HISTORY_UNAVAILABLE = "The Verisure maintenance history is unavailable"
_MAX_VISITS = 256


@dataclass(frozen=True, repr=False)
class MaintenanceHistoryScope:
    binding: str

    @classmethod
    def open(cls, context: ManagementContext, session: object) -> MaintenanceHistoryScope:
        if (not context.supports(ManagementAction.LIST_MAINTENANCE_HISTORY, None)
                or not context.panel or not context.capabilities or not isinstance(session, str) or not session):
            raise ManagementError(MAINTENANCE_HISTORY_UNAVAILABLE)
        material = ("maintenance-history-v1", context.installation_id, context.panel, context.capabilities, session)
        return cls(sha256(json.dumps(material).encode()).hexdigest())

    def require_context(self, context: ManagementContext, session: object) -> None:
        if self != self.open(context, session):
            raise ManagementError(MAINTENANCE_HISTORY_UNAVAILABLE)


class MaintenanceVisit(TypedDict):
    number: int | None
    date: str | None
    description: str | None
    technician: str | None


class MaintenanceHistory(TypedDict):
    visits: list[MaintenanceVisit]
    omitted: int


class MaintenanceHistoryRepository(Protocol):
    async def maintenance_history(
        self, context: ManagementContext, scope: MaintenanceHistoryScope, guard: Callable[[], None],
    ) -> MaintenanceHistory:
        ...


def _literal(value: object, limit: int) -> str | None:
    if not isinstance(value, str) or len(value) > limit:
        return None
    words = " ".join(value.split())
    return words if words and words.isprintable() else None


def maintenance_history(payload: Mapping[str, object]) -> MaintenanceHistory:
    """Keep ordered visit observations and exclude undelivered or foreign fields."""
    records = payload.get("maintenances")
    if not isinstance(records, list) or len(records) > _MAX_VISITS:
        raise ManagementError(MAINTENANCE_HISTORY_UNAVAILABLE)
    visits: list[MaintenanceVisit] = []
    for row in records:
        if not isinstance(row, Mapping):
            continue
        number = row.get("maintenanceIndex")
        visit: MaintenanceVisit = {
            "number": number if type(number) is int and 0 <= number <= 2_147_483_647 else None,
            "date": _literal(row.get("date"), 40),
            "description": _literal(row.get("description"), 1_000),
            "technician": _literal(row.get("technician"), 128),
        }
        if any(value is not None for value in visit.values()):
            visits.append(visit)
    return {"visits": visits, "omitted": len(records) - len(visits)}
