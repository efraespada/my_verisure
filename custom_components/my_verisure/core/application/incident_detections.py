"""Verify detections against one Smart Notifications gallery."""

from collections.abc import Mapping, Sequence
from typing import TypedDict

from .activity_detections import DetectionBox, DetectionState, detection_boxes
from .management import ManagementError

INCIDENT_DETECTIONS_UNAVAILABLE = "The Verisure incident detections are unavailable"


class IncidentDetections(TypedDict):
    state: DetectionState
    frames: list[list[DetectionBox]]


def incident_detections(
    payload: Mapping[str, object], media_id: str, dimensions: Sequence[tuple[int, int]],
) -> IncidentDetections:
    """Only align response frames when all of them match the image sequence."""
    if payload.get("status") == "204":
        return {"state": "unavailable", "frames": []}
    if payload.get("res") != "OK" or payload.get("eventId") != media_id:
        raise ManagementError(INCIDENT_DETECTIONS_UNAVAILABLE)
    images = payload.get("images")
    if not isinstance(images, list):
        raise ManagementError(INCIDENT_DETECTIONS_UNAVAILABLE)
    if not images:
        return {"state": "empty", "frames": []}
    if len(images) != len(dimensions):
        raise ManagementError(INCIDENT_DETECTIONS_UNAVAILABLE)
    frames = [detection_boxes(frame, size) for frame, size in zip(images, dimensions, strict=True)]
    return {"state": "reported", "frames": frames} if any(frames) else {"state": "empty", "frames": []}
