"""Review one Comfort device's alert thresholds before saving."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from hmac import compare_digest
from typing import TYPE_CHECKING, TypedDict

from .management import ComfortThresholds, ManagementError

if TYPE_CHECKING:
    from .comfort_observation import ComfortScope

COMFORT_REVIEW_EXPIRED = "Read the Comfort thresholds again before changing them"
COMFORT_TARGET_UNAVAILABLE = "The selected comfort device is unavailable"
THRESHOLD_FIELDS = frozenset({"temperature_min", "temperature_max", "humidity_min", "humidity_max"})


class ComfortThresholdUnconfirmed(ManagementError):
    """A fresh read is required to reconcile the result of a save."""


class ComfortThresholdReviewConflict(ManagementError):
    """The selected resource or its reviewed values are no longer current."""


class ThresholdRange(TypedDict):
    min: int
    max: int


class ComfortThresholdInput(TypedDict):
    zone: str
    temperature: ThresholdRange
    humidity: ThresholdRange


def comfort_zone(row: Mapping[str, object]) -> str | None:
    zone = row.get("zone")
    if not isinstance(zone, str) or not 1 <= len(zone) <= 128 or not zone.isprintable() or not zone.strip():
        return None
    return zone


def comfort_threshold_input(values: Mapping[str, object]) -> ComfortThresholds:
    if values.keys() != THRESHOLD_FIELDS:
        raise ManagementError("Supply the four Comfort thresholds")
    return ComfortThresholds.parse(values)


def comfort_threshold_variables(zone: str, desired: ComfortThresholds) -> ComfortThresholdInput:
    return {
        "zone": zone,
        "temperature": {"min": desired.temperature_min, "max": desired.temperature_max},
        "humidity": {"min": desired.humidity_min, "max": desired.humidity_max},
    }


def provider_comfort_thresholds(payload: Mapping[str, object], zone: str) -> ComfortThresholds:
    config = payload.get("config")
    if not isinstance(config, Mapping) or config.get("zone") != zone:
        raise ManagementError("Verisure returned an invalid comfort configuration")
    values = {}
    for field in ("temperature", "humidity"):
        limits = config.get(field)
        if not isinstance(limits, Mapping):
            raise ManagementError("Verisure returned incomplete comfort thresholds")
        values[f"{field}_min"] = limits.get("min")
        values[f"{field}_max"] = limits.get("max")
    return ComfortThresholds.parse(values)


@dataclass(frozen=True, repr=False)
class ComfortThresholdReview:
    token: str
    scope: ComfortScope
    target: str
    actor: str
    baseline: ComfortThresholds
    deadline: float

    def require(self, scope: ComfortScope, target: str, actor: str, token: str, now: float) -> None:
        if (
            self.scope != scope or self.target != target or self.actor != actor
            or now >= self.deadline or not compare_digest(self.token, token)
        ):
            raise ComfortThresholdReviewConflict(COMFORT_REVIEW_EXPIRED)

    def require_baseline(self, current: ComfortThresholds, now: float) -> None:
        if now >= self.deadline or current != self.baseline:
            raise ComfortThresholdReviewConflict(COMFORT_REVIEW_EXPIRED)
