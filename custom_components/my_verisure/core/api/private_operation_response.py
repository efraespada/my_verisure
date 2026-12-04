"""Decode only the exact root of a fixed private GraphQL operation.

Generated with ha-integration@aurora-smart-home v1.1.0
https://github.com/tonylofgren/aurora-smart-home
"""

from collections.abc import Mapping
from typing import Any

from ..application.management import ManagementError


def ordinary_otp_metadata(payload: Mapping[str, Any], root: str) -> Mapping[str, Any] | None:
    """One failed root and one scoped security error are required for ordinary OTP."""
    errors = payload.get("errors")
    if not isinstance(errors, list) or len(errors) != 1 or payload.get("data") != {root: None}:
        return None
    error = errors[0]
    if (not isinstance(error, Mapping) or error.get("path", [root]) != [root]
            or error.get("name") != "SecurityError" and error.get("message") != "Unauthorized"):
        return None
    metadata = error.get("data")
    return metadata if isinstance(metadata, Mapping) else None


def private_result(payload: object, root: str, reason: str) -> object:
    """Reject partial/error responses without echoing provider content."""
    if (not isinstance(payload, Mapping) or "errors" in payload
            or not isinstance(data := payload.get("data"), Mapping) or set(data) != {root}):
        raise ManagementError(reason)
    return data[root]
