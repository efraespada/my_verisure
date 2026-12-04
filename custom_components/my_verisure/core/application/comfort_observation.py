"""Scope and bound the display data in a Comfort observation."""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from hashlib import sha256
from hmac import digest
import json
import re
from typing import NotRequired, Protocol, TypedDict

from .comfort_thresholds import COMFORT_TARGET_UNAVAILABLE, ComfortThresholdReview, comfort_zone
from .management import ComfortThresholds, ManagementAction, ManagementContext, ManagementError


COMFORT_UNAVAILABLE = "The Verisure Comfort observation is unavailable"
_DATE = re.compile(r"[0-9]{1,4}[-/][0-9]{1,2}(?:[-/][0-9]{1,4})?")
_MAX_DISPLAY_NUMBER = 2**53 - 1
_Reading = int | float | None


@dataclass(frozen=True, repr=False)
class ComfortScope:
    binding: str
    target_key: bytes

    @classmethod
    def open(cls, context: ManagementContext, session: object) -> ComfortScope:
        if (not context.supports(ManagementAction.GET_COMFORT, None)
                or not context.panel or not context.capabilities or not isinstance(session, str) or not session):
            raise ManagementError(COMFORT_UNAVAILABLE)
        material = ("comfort-v1", context.installation_id, context.panel, context.capabilities, session)
        binding = sha256(json.dumps(material).encode()).hexdigest()
        key = sha256(json.dumps(("comfort-threshold-v1", *material[1:])).encode()).digest()
        return cls(binding, key)

    def require_context(self, context: ManagementContext, session: object) -> None:
        if self != self.open(context, session):
            raise ManagementError(COMFORT_UNAVAILABLE)

    def reference(self, zone: str) -> str:
        return digest(self.target_key, zone.encode(), "sha256").hex()

    def target(self, devices: object, reference: str) -> str:
        matches = [zone for row in _rows(devices, 512)
                   if (zone := comfort_zone(row)) is not None and self.reference(zone) == reference]
        if len(matches) != 1:
            raise ManagementError(COMFORT_TARGET_UNAVAILABLE)
        return matches[0]


class ComfortDevice(TypedDict):
    alias: str | None
    temperature: _Reading
    humidity: _Reading
    threshold_ref: NotRequired[str]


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

    async def comfort_threshold_settings(
        self, context: ManagementContext, scope: ComfortScope, target: str, guard: Callable[[], None],
    ) -> ComfortThresholds:
        ...

    async def change_comfort_thresholds(
        self, context: ManagementContext, review: ComfortThresholdReview, desired: ComfortThresholds,
        guard: Callable[[], None],
    ) -> tuple[ComfortThresholds, bool]:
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


def _devices(value: object, scope: ComfortScope) -> list[ComfortDevice] | None:
    if value is None:
        return None
    rows = _rows(value, 512)
    zones = [comfort_zone(row) for row in rows]
    counts = Counter(zones)
    devices: list[ComfortDevice] = []
    for row, zone in zip(rows, zones, strict=True):
        raw_alias = row.get("alias")
        alias = raw_alias.strip() if isinstance(raw_alias, str) and len(raw_alias) <= 128 and raw_alias.isprintable() else ""
        status = row.get("status")
        readings = status if isinstance(status, Mapping) else {}
        device: ComfortDevice = {
            "alias": alias or None,
            "temperature": _temperature(readings.get("temperature")),
            "humidity": _reading(readings.get("humidity"), 0, 100),
        }
        if zone is not None and counts[zone] == 1:
            device["threshold_ref"] = scope.reference(zone)
        devices.append(device)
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


def comfort_observation(payload: Mapping[str, object], scope: ComfortScope) -> ComfortObservation:
    """Keep distinct indoor and outdoor values and exclude provider identifiers."""
    devices = _devices(payload.get("devices"), scope)
    forecast = _forecast(payload.get("forecast"))
    if devices is None and forecast is None:
        raise ManagementError(COMFORT_UNAVAILABLE)
    return {"devices": devices, "forecast": forecast}
