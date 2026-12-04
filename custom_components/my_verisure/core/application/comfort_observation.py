"""Scope and bound the display data in a Comfort observation."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from hashlib import sha256
import json
import re
from typing import Protocol, TypedDict

from .management import ManagementAction, ManagementContext, ManagementError


COMFORT_UNAVAILABLE = "The Verisure Comfort observation is unavailable"
_DATE = re.compile(r"[0-9]{1,4}[-/][0-9]{1,2}(?:[-/][0-9]{1,4})?")
_MAX_DISPLAY_NUMBER = 2**53 - 1
_Reading = int | float | None


@dataclass(frozen=True, repr=False)
class ComfortScope:
    binding: str

    @classmethod
    def open(cls, context: ManagementContext, session: object) -> ComfortScope:
        if (not context.supports(ManagementAction.GET_COMFORT, None)
                or not context.panel or not context.capabilities or not isinstance(session, str) or not session):
            raise ManagementError(COMFORT_UNAVAILABLE)
        material = ("comfort-v1", context.installation_id, context.panel, context.capabilities, session)
        return cls(sha256(json.dumps(material).encode()).hexdigest())

    def require_context(self, context: ManagementContext, session: object) -> None:
        if self != self.open(context, session):
            raise ManagementError(COMFORT_UNAVAILABLE)


class ComfortDevice(TypedDict):
    alias: str | None
    temperature: _Reading
    humidity: _Reading


class ComfortDay(TypedDict):
    date: str
    minTemp: _Reading
    maxTemp: _Reading


class ComfortForecast(TypedDict):
    currentTemp: _Reading
    currentHum: _Reading
    days: list[ComfortDay]


class ComfortObservation(TypedDict):
    devices: list[ComfortDevice] | None
    forecast: ComfortForecast | None


class ComfortRepository(Protocol):
    async def comfort_observation(
        self, context: ManagementContext, scope: ComfortScope, guard: Callable[[], None],
    ) -> ComfortObservation:
        ...


def _reading(value: object, minimum: int, maximum: int) -> _Reading:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return value if minimum <= value <= maximum and value != -9999 else None


def _temperature(value: object) -> _Reading:
    return _reading(value, -_MAX_DISPLAY_NUMBER, _MAX_DISPLAY_NUMBER)


def _rows(value: object, limit: int) -> list[Mapping[str, object]]:
    if not isinstance(value, list) or len(value) > limit:
        raise ManagementError(COMFORT_UNAVAILABLE)
    rows: list[Mapping[str, object]] = []
    for row in value:
        if not isinstance(row, Mapping):
            raise ManagementError(COMFORT_UNAVAILABLE)
        rows.append(row)
    return rows


def _devices(value: object) -> list[ComfortDevice] | None:
    if value is None:
        return None
    devices: list[ComfortDevice] = []
    for row in _rows(value, 512):
        raw_alias = row.get("alias")
        alias = raw_alias.strip() if isinstance(raw_alias, str) and len(raw_alias) <= 128 and raw_alias.isprintable() else ""
        status = row.get("status")
        readings = status if isinstance(status, Mapping) else {}
        devices.append({
            "alias": alias or None,
            "temperature": _temperature(readings.get("temperature")),
            "humidity": _reading(readings.get("humidity"), 0, 100),
        })
    return devices


def _forecast(value: object) -> ComfortForecast | None:
    if value is None:
        return None
    if not isinstance(value, Mapping):
        raise ManagementError(COMFORT_UNAVAILABLE)
    forecast_days = value.get("forecastedDays")
    days: list[ComfortDay] = []
    for row in _rows([] if forecast_days is None else forecast_days, 14):
        date = row.get("date")
        if not isinstance(date, str) or _DATE.fullmatch(date) is None:
            continue
        low = _temperature(row.get("minTemp"))
        high = _temperature(row.get("maxTemp"))
        if low is not None or high is not None:
            days.append({"date": date, "minTemp": low, "maxTemp": high})
    return {
        "currentTemp": _temperature(value.get("currentTemp")),
        "currentHum": _reading(value.get("currentHum"), 0, 100),
        "days": days,
    }


def comfort_observation(payload: Mapping[str, object]) -> ComfortObservation:
    """Keep distinct indoor and outdoor values and exclude provider identifiers."""
    devices = _devices(payload.get("devices"))
    forecast = _forecast(payload.get("forecast"))
    if devices is None and forecast is None:
        raise ManagementError(COMFORT_UNAVAILABLE)
    return {"devices": devices, "forecast": forecast}
