"""Validate a bounded inline PDF supplied by an authorized provider response."""

from base64 import b64decode
from collections.abc import Mapping
import re

from .management import ManagementError

PRIVATE_PDF_MAX_BYTES = 8 * 1024 * 1024
PRIVATE_PDF_MAX_ENCODED = 4 * ((PRIVATE_PDF_MAX_BYTES + 2) // 3)
_PDF_PREFIX = "data:application/pdf;base64,"


def private_pdf_contents(payload: object, unavailable: str, max_bytes: int = PRIVATE_PDF_MAX_BYTES) -> bytes:
    value = payload.get("data") if isinstance(payload, Mapping) else None
    if not isinstance(value, str):
        raise ManagementError(unavailable)
    value = value.removeprefix(_PDF_PREFIX)
    if not 0 < len(value) <= 4 * ((max_bytes + 2) // 3):
        raise ManagementError(unavailable)
    try:
        content = b64decode(value, validate=True)
    except ValueError:
        raise ManagementError(unavailable) from None
    if (len(content) > max_bytes or re.match(rb"%PDF-[0-9]\.[0-9](?:\r|\n)", content) is None
            or not content.rstrip(b" \t\r\n\x00").endswith(b"%%EOF")):
        raise ManagementError(unavailable)
    return content
