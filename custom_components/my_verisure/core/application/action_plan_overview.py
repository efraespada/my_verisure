"""Private projection of the installation's general and vacation action plans."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from hashlib import sha256
import json
import re
from typing import Protocol, TypedDict

from .management import LEGACY_PANELS, PARTITION_PANELS, ManagementContext, ManagementError
from .reminders import provider_calendar_date


ACTION_PLAN_UNAVAILABLE = "The installation action plan overview is unavailable"
_CLOCK = re.compile(r"(?:[01][0-9]|2[0-3]):[0-5][0-9](?::[0-5][0-9])?")
_GENERAL, _VACATION = 0, 15


@dataclass(frozen=True, repr=False)
class ActionPlanScope:
    binding: str

    @classmethod
    def open(cls, context: ManagementContext, session: object) -> ActionPlanScope:
        if (context.panel not in LEGACY_PANELS | PARTITION_PANELS or "45" not in context.services
                or not context.capabilities or not isinstance(session, str) or not session):
            raise ManagementError(ACTION_PLAN_UNAVAILABLE)
        material = ("installation-action-plans-v1", context.installation_id, context.panel, context.capabilities, session)
        return cls(sha256(json.dumps(material).encode()).hexdigest())

    def require_context(self, context: ManagementContext, session: object) -> None:
        if self != self.open(context, session):
            raise ManagementError(ACTION_PLAN_UNAVAILABLE)


class VacationPlan(TypedDict):
    enabled: bool | None
    start_date: str | None
    end_date: str | None
    start_time: str | None
    end_time: str | None


class ActionPlanOverview(TypedDict):
    general_present: bool
    vacation_present: bool
    vacation: VacationPlan | None


class ActionPlanRepository(Protocol):
    async def action_plan_overview(
        self, context: ManagementContext, scope: ActionPlanScope, guard: Callable[[], None],
    ) -> ActionPlanOverview:
        ...


def _date(value: object) -> str | None:
    if value is None:
        return None
    try:
        return provider_calendar_date(value).isoformat()
    except ManagementError:
        raise ManagementError(ACTION_PLAN_UNAVAILABLE) from None


def _time(value: object) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str) or _CLOCK.fullmatch(value) is None:
        raise ManagementError(ACTION_PLAN_UNAVAILABLE)
    return value


def action_plan_overview(payload: object) -> ActionPlanOverview:
    """Keep the provider's recorded flag and civil fields independent of today's date."""
    plans = payload.get("plans") if isinstance(payload, Mapping) else None
    if not isinstance(plans, list) or len(plans) > 256:
        raise ManagementError(ACTION_PLAN_UNAVAILABLE)
    known: dict[int, Mapping[str, object]] = {}
    for row in plans:
        if not isinstance(row, Mapping) or type(row.get("id")) is not int:
            raise ManagementError(ACTION_PLAN_UNAVAILABLE)
        identifier = row["id"]
        if identifier in (_GENERAL, _VACATION):
            if identifier in known:
                raise ManagementError(ACTION_PLAN_UNAVAILABLE)
            known[identifier] = row
    overview: ActionPlanOverview = {
        "general_present": _GENERAL in known, "vacation_present": _VACATION in known, "vacation": None,
    }
    if _VACATION not in known:
        return overview
    row = known[_VACATION]
    if "vacationPlan" not in row:
        raise ManagementError(ACTION_PLAN_UNAVAILABLE)
    vacation = row["vacationPlan"]
    if vacation is None:
        return overview
    if not isinstance(vacation, Mapping) or not {"activated", "startDate", "endDate", "startTime", "endTime"} <= vacation.keys():
        raise ManagementError(ACTION_PLAN_UNAVAILABLE)
    enabled = vacation["activated"]
    if enabled is not None and type(enabled) is not bool:
        raise ManagementError(ACTION_PLAN_UNAVAILABLE)
    overview["vacation"] = {
        "enabled": enabled, "start_date": _date(vacation["startDate"]), "end_date": _date(vacation["endDate"]),
        "start_time": _time(vacation["startTime"]), "end_time": _time(vacation["endTime"]),
    }
    return overview
