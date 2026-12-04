"""Own historical thumbnail selections and expire them with the originating page."""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
from hashlib import sha256
import json
import re
from typing import NotRequired, Protocol, TypedDict

from .activity_detections import ACTIVITY_DETECTIONS_SERVICE, ActivityDetections
from .management import ManagementAction, ManagementContext, ManagementError

ACTIVITY_PHOTO_UNAVAILABLE = "The selected Verisure activity photo is unavailable"
_SIGNAL = re.compile(r"[0-9]{1,20}")
_DETECTOR = re.compile(r"([A-Z]{2,3})(?:[0-9]{2,6})?")


@dataclass(frozen=True, repr=False)
class ActivityPhotoSelection:
    instance: str
    receipt: int
    reference: str

    @classmethod
    def parse(cls, values: object) -> ActivityPhotoSelection:
        if (not isinstance(values, Mapping) or set(values) != {"instance", "receipt", "reference"}
                or not isinstance(instance := values["instance"], str) or re.fullmatch(r"[a-f0-9]{32}", instance) is None
                or type(receipt := values["receipt"]) is not int or not 1 <= receipt <= 2**53 - 1
                or not isinstance(reference := values["reference"], str) or re.fullmatch(r"[a-f0-9]{64}", reference) is None):
            raise ManagementError(ACTIVITY_PHOTO_UNAVAILABLE)
        return cls(instance, receipt, reference)


@dataclass(frozen=True, repr=False)
class ActivityPhotoScope:
    binding: str
    allows_detections: bool = field(compare=False)

    @classmethod
    def open(cls, context: ManagementContext, session: object) -> ActivityPhotoScope:
        if (not context.supports(ManagementAction.LIST_ACTIVITY, None) or not context.capabilities
                or not isinstance(session, str) or not session):
            raise ManagementError(ACTIVITY_PHOTO_UNAVAILABLE)
        material = ("activity-photo-v1", context.installation_id, context.panel, context.capabilities, session)
        return cls(sha256(json.dumps(material).encode()).hexdigest(), ACTIVITY_DETECTIONS_SERVICE in context.services)

    def require_context(self, context: ManagementContext, session: object) -> None:
        if self != self.open(context, session):
            raise ManagementError(ACTIVITY_PHOTO_UNAVAILABLE)


@dataclass(frozen=True, repr=False)
class ActivityPhotoCandidate:
    reference: str
    signal_id: str
    detector: str | None


def activity_photo_candidate(
    reference: str, signal: str, device: str | None, has_media: bool,
) -> ActivityPhotoCandidate | None:
    if not _SIGNAL.fullmatch(signal) or not int(signal):
        return None
    match = _DETECTOR.fullmatch(device) if device is not None and has_media else None
    detector = device if match is not None and match[1] != "VR" else None
    return ActivityPhotoCandidate(reference, signal, detector)


@dataclass(frozen=True, repr=False)
class ActivityPhotoOrigin:
    signal_id: str
    detector: str
    deadline: float
    expires_at: float

    def matches(self, reply: Mapping[str, object]) -> bool:
        actual = reply.get("deviceCode")
        requested = _DETECTOR.fullmatch(self.detector)
        reported = _DETECTOR.fullmatch(actual) if isinstance(actual, str) else None
        if reply.get("idSignal") != self.signal_id or requested is None or reported is None:
            return False
        return reported[1] == self.detector if requested[1] == self.detector else actual == self.detector


class ActivityPhotoOrigins:
    """Keep ambiguous signal identities inert even when later pages overlap."""

    def __init__(self) -> None:
        self._seen: dict[str, str] = {}
        self._origins: dict[str, ActivityPhotoOrigin] = {}

    def clear(self) -> None:
        self._seen.clear()
        self._origins.clear()

    def record(
        self, candidates: Iterable[ActivityPhotoCandidate], retained: set[str], deadline: float, expires_at: float,
    ) -> None:
        for candidate in candidates:
            previous = self._seen.get(candidate.signal_id)
            if previous is not None:
                self._origins.pop(previous, None)
            else:
                self._seen[candidate.signal_id] = candidate.reference
                if candidate.detector is not None:
                    self._origins[candidate.reference] = ActivityPhotoOrigin(
                        candidate.signal_id, candidate.detector, deadline, expires_at,
                    )
        self._origins = {reference: origin for reference, origin in self._origins.items() if reference in retained}

    def expire(self, now: float) -> bool:
        retained = {reference: origin for reference, origin in self._origins.items() if now < origin.deadline}
        changed = len(retained) != len(self._origins)
        self._origins = retained
        return changed

    def next_expiry(self) -> float | None:
        return min((origin.deadline for origin in self._origins.values()), default=None)

    def resolve(self, reference: str) -> ActivityPhotoOrigin:
        origin = self._origins.get(reference)
        if origin is None:
            raise ManagementError(ACTIVITY_PHOTO_UNAVAILABLE)
        return origin

    def view(self) -> list[dict[str, str | float]]:
        return [{"reference": reference, "expires_at": origin.expires_at} for reference, origin in self._origins.items()]


class ActivityPhoto(TypedDict):
    mime: str
    image: str
    detections: NotRequired[ActivityDetections]


class ActivityPhotoRepository(Protocol):
    async def activity_photo(
        self, context: ManagementContext, scope: ActivityPhotoScope, origin: ActivityPhotoOrigin,
        guard: Callable[[], None], *, include_detections: bool = False,
    ) -> ActivityPhoto:
        ...
