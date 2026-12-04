"""Verify and project detections in the first image of a historical signal."""

from collections.abc import Mapping
import re
from typing import Literal, TypedDict

from .management import ManagementError

IMAGE_METADATA_SERVICE = "529"
_UNAVAILABLE = "Verisure activity detections are unavailable"
_ZONE = re.compile(r"[A-Z]{2,3}[0-9]{2,6}")
_DECIMAL = re.compile(r"-?[0-9]{1,8}(?:\.[0-9]{1,8})?")
_TYPES = frozenset({"person", "pet", "bus", "bicycle", "car", "machinery", "motorcycle", "truck"})

DetectionState = Literal["reported", "empty", "unavailable", "verification", "paused"]


class DetectionBox(TypedDict):
    kind: str
    left: float
    top: float
    width: float
    height: float


class ActivityDetections(TypedDict):
    state: DetectionState
    boxes: list[DetectionBox]


def _number(value: object) -> float:
    if isinstance(value, str) and _DECIMAL.fullmatch(value):
        return float(value)
    if isinstance(value, (int, float)) and not isinstance(value, bool) and -100_000_000 < value < 100_000_000:
        return float(value)
    raise ManagementError(_UNAVAILABLE)


def _box(row: Mapping[str, object], image_size: tuple[int, int]) -> DetectionBox:
    bbox = row.get("bbox")
    if not isinstance(bbox, Mapping):
        raise ManagementError(_UNAVAILABLE)
    x, y = _number(bbox.get("coordinateX")), _number(bbox.get("coordinateY"))
    width, height = _number(bbox.get("width")), _number(bbox.get("height"))
    if width <= 0 or height <= 0:
        raise ManagementError(_UNAVAILABLE)
    image_width, image_height = image_size
    left, top = max(x - width / 2, 0), max(y - height / 2, 0)
    right, bottom = min(x + width / 2, image_width), min(y + height / 2, image_height)
    if right <= left or bottom <= top:
        raise ManagementError(_UNAVAILABLE)
    kind = row.get("type")
    return {
        "kind": kind if isinstance(kind, str) and kind in _TYPES else "unknown",
        "left": left * 100 / image_width, "top": top * 100 / image_height,
        "width": (right - left) * 100 / image_width, "height": (bottom - top) * 100 / image_height,
    }


def activity_detections(
    payload: Mapping[str, object], signal: str, detector: object, image_size: tuple[int, int],
) -> ActivityDetections:
    """Keep only reports attributable to the selected signal and thumbnail zone."""
    if payload.get("status") == "204":
        return {"state": "unavailable", "boxes": []}
    if (payload.get("res") != "OK" or payload.get("idSignal") != signal or not isinstance(detector, str)
            or _ZONE.fullmatch(detector) is None or payload.get("zoneId") != detector):
        raise ManagementError(_UNAVAILABLE)
    images = payload.get("images")
    if not isinstance(images, list) or len(images) > 16:
        raise ManagementError(_UNAVAILABLE)
    if not images:
        return {"state": "empty", "boxes": []}
    boxes = detection_boxes(images[0], image_size)
    return {"state": "reported" if boxes else "empty", "boxes": boxes}


def detection_boxes(frame: object, image_size: tuple[int, int]) -> list[DetectionBox]:
    """Project one matched frame into bounded, image-relative coordinates."""
    results = frame.get("results") if isinstance(frame, Mapping) else None
    if not isinstance(results, list) or len(results) > 32:
        raise ManagementError(_UNAVAILABLE)
    boxes = []
    for row in results:
        if not isinstance(row, Mapping):
            raise ManagementError(_UNAVAILABLE)
        if row.get("level") != "LOW_SCORING":
            boxes.append(_box(row, image_size))
    return boxes
