"""Verify sanitized static camera pixels for storage or private delivery."""

from io import BytesIO

from PIL import Image

from .camera_image_sanitizer import sanitize_camera_image


def decode_camera_image(contents: bytes, *, max_pixels: int) -> tuple[bytes, str]:
    """Keep the original pixels and return the validated MIME type."""
    sanitized = sanitize_camera_image(contents, max_pixels=max_pixels)
    with Image.open(BytesIO(sanitized), formats=["JPEG", "PNG"]) as image:
        image_format = image.format
        if image_format not in {"JPEG", "PNG"} or not 0 < image.width * image.height <= max_pixels:
            raise ValueError("Invalid camera image")
        image.verify()
    # Container verification does not decode JPEG pixels.
    with Image.open(BytesIO(sanitized), formats=["JPEG", "PNG"]) as image:
        image.load()
    return sanitized, "image/jpeg" if image_format == "JPEG" else "image/png"
