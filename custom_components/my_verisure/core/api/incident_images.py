"""Verify bounded historical thumbnail arrays before private delivery."""

from base64 import b64decode, b64encode
from collections.abc import Mapping
from io import BytesIO

from PIL import Image

from ..application.incident_history import INCIDENT_HISTORY_UNAVAILABLE, IncidentImage
from ..application.management import ManagementError
from ..camera_image_decode import decode_camera_image

_MAX_IMAGES = 8
_MAX_GALLERY_BYTES = 2 * 1024 * 1024
_MAX_PIXELS = 4_000_000
_MAX_ENCODED = 4 * ((_MAX_GALLERY_BYTES + 2) // 3)


def incident_images(payload: object) -> list[IncidentImage]:
    if not isinstance(payload, list) or len(payload) > _MAX_IMAGES:
        raise ManagementError(INCIDENT_HISTORY_UNAVAILABLE)
    remaining = _MAX_GALLERY_BYTES
    results: list[IncidentImage] = []
    for row in payload:
        value = row.get("image") if isinstance(row, Mapping) else None
        if not isinstance(value, str) or not 0 < len(value) <= _MAX_ENCODED:
            raise ManagementError(INCIDENT_HISTORY_UNAVAILABLE)
        try:
            raw = b64decode(value, validate=True)
            remaining -= len(raw)
            if remaining < 0:
                raise ValueError("Gallery byte limit exceeded")
            sanitized, mime = decode_camera_image(raw, max_pixels=_MAX_PIXELS)
        except (ValueError, OSError, SyntaxError):
            raise ManagementError(INCIDENT_HISTORY_UNAVAILABLE) from None
        results.append({"mime": mime, "image": b64encode(sanitized).decode("ascii")})
    return results


def historical_image_size(image: IncidentImage) -> tuple[int, int]:
    """Read the dimensions of a previously sanitized static image."""
    with Image.open(BytesIO(b64decode(image["image"])), formats=["JPEG", "PNG"]) as source:
        return source.size
