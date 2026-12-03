"""One ordinary SMS challenge, confined to its typed operation and lifetime.

Generated with ha-integration@aurora-smart-home v1.1.0
https://github.com/tonylofgren/aurora-smart-home
"""

from __future__ import annotations

from collections.abc import Mapping
import json
import math
import re
from typing import Any, ClassVar, Self

from .management import ManagementError


class PrivateRequest:
    """Nominal marker; concrete operation builders own a validated lease."""

    scope: object


def private_time(value: object, reason: str) -> float:
    if (not isinstance(value, (int, float)) or isinstance(value, bool)
            or not 0 <= value <= 10**15 or not math.isfinite(value)):
        raise ManagementError(reason)
    return float(value)


class RequestSmsVerification:
    """Operation subclasses admit only their own nominal request class."""

    request_type: ClassVar[type[PrivateRequest] | None] = None
    context_name: ClassVar[str] = "protected"

    def __init__(self) -> None:
        self._request: PrivateRequest | None = None
        self.close()

    @classmethod
    def _expired(cls) -> str:
        return f"Open a new private {cls.context_name} form"

    @classmethod
    def open(cls, request: object, metadata: object, *, now: float) -> Self:
        current = private_time(now, cls._expired())
        unavailable = f"This {cls.context_name} verification requires the official app"
        if cls.request_type is None or not isinstance(request, cls.request_type):
            raise ManagementError(unavailable)
        scope = getattr(request, "scope", None)
        opened = private_time(getattr(scope, "opened_at", None), cls._expired())
        deadline = private_time(getattr(scope, "deadline", None), cls._expired())
        # Compare with the same addition used by scope factories. Subtraction
        # can round a valid 300-second lease upward at float precision edges.
        if not opened <= current < deadline or deadline > opened + 300:
            raise ManagementError(unavailable)
        if (not isinstance(metadata, Mapping) or not isinstance(kind := metadata.get("auth-type"), str)
                or kind.upper() != "OTP" or metadata.get("auth-code") != "10001"
                or not isinstance(otp_hash := metadata.get("auth-otp-hash"), str)
                or not otp_hash.strip() or len(otp_hash) > 1024 or not otp_hash.isprintable()
                or not isinstance(phones := metadata.get("auth-phones"), list)
                or not 1 <= len(phones) <= 16):
            raise ManagementError(unavailable)
        choices = []
        seen = set()
        for phone in phones:
            if (not isinstance(phone, Mapping) or type(identifier := phone.get("id")) is not int
                    or not 0 <= identifier <= 2**31 - 1 or identifier in seen
                    or not isinstance(number := phone.get("phone"), str) or len(number) > 128
                    or re.fullmatch(r"[+0-9 *xX•…()-]+", number) is None
                    or len(digits := re.findall(r"[0-9]", number)) < 2):
                raise ManagementError(unavailable)
            seen.add(identifier)
            choices.append((identifier, "".join(digits)))
        for width in range(2, 5):
            masked = tuple((identifier, "••••" + digits[-width:]) for identifier, digits in choices)
            if len({mask for _, mask in masked}) == len(masked):
                break
        else:
            raise ManagementError("Choose the destination in the official app")
        value = cls()
        value._request, value._hash, value._kind = request, otp_hash, kind
        value._choices = masked
        value._last_clock, value._deadline = current, deadline
        value._stage = "choose"
        return value

    @property
    def choices(self) -> dict[str, str]:
        return {str(index): mask for index, (_, mask) in enumerate(self._choices)}

    @property
    def sms_acknowledged(self) -> bool:
        return self._stage == "sent"

    def close(self) -> None:
        self._stage = "closed"
        self._request = None
        self._hash = self._kind = ""
        self._choices: tuple[tuple[int, str], ...] = ()
        self._deadline = self._last_clock = 0.0

    def _require(self, request: PrivateRequest, *, now: float) -> None:
        if self._request is None:
            raise ManagementError(self._expired())
        try:
            current = private_time(now, self._expired())
            if not self._last_clock <= current < self._deadline:
                raise ManagementError(self._expired())
            self._last_clock = current
        except ManagementError:
            self.close()
            raise
        if self._stage == "closed" or request is not self._request:
            raise ManagementError(self._expired())

    def start_send(self, request: PrivateRequest, choice: object, *, now: float) -> dict[str, Any]:
        self._require(request, now=now)
        if self._stage != "choose" or not isinstance(choice, str) or choice not in self.choices:
            raise ManagementError(f"Select an available phone for this {self.context_name} request")
        self._stage = "sending"
        return {"recordId": self._choices[int(choice)][0], "otpHash": self._hash}

    def require_request(self, request: PrivateRequest, *, now: float) -> None:
        """Check identity/lifetime before publishing a private phone selection."""
        self._require(request, now=now)

    def mark_sent(self, request: PrivateRequest, *, now: float) -> None:
        self._require(request, now=now)
        if self._stage != "sending":
            raise ManagementError(self._expired())
        self._stage = "sent"

    def start_confirmation(self, request: PrivateRequest, code: object, *, now: float) -> str:
        self._require(request, now=now)
        if self._stage != "sent" or not isinstance(code, str) or re.fullmatch(r"[0-9]{6,8}", code) is None:
            raise ManagementError(f"Enter the current SMS code for this {self.context_name} request")
        header = json.dumps({"type": self._kind, "token": code, "otpHash": self._hash})
        self.close()
        return header
