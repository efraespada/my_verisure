"""Credential-free authority for one private installation Wi-Fi form.

Generated with ha-integration@aurora-smart-home v1.1.0
https://github.com/tonylofgren/aurora-smart-home
"""

from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
from hmac import compare_digest
import json
import math

from .management import LEGACY_PANELS, PARTITION_PANELS, ManagementAction, ManagementContext, ManagementError


def _clock(value: object) -> float:
    if not isinstance(value, (int, float)) or isinstance(value, bool) or not math.isfinite(value) or value < 0:
        raise ManagementError("Open a new private Wi-Fi form")
    return float(value)


def _fingerprint(context: ManagementContext, session: object) -> str:
    if (
        not isinstance(context, ManagementContext)
        or not isinstance(context.installation_id, str) or not 0 < len(context.installation_id) <= 128
        or not isinstance(context.panel, str) or context.panel not in LEGACY_PANELS | PARTITION_PANELS
        or not context.supports(ManagementAction.SET_WIFI_CONFIGURATION, None)
        or not isinstance(session, str) or not session.strip() or len(session) > 16384
    ):
        raise ManagementError("Open a new private Wi-Fi form")
    return sha256(json.dumps((context.installation_id, context.panel, session, "wifi_configuration")).encode()).hexdigest()


def _generation(value: object) -> int:
    if type(value) is not int or not 0 <= value < 2**63:
        raise ManagementError("Open a new private Wi-Fi form")
    return value


@dataclass(frozen=True, repr=False)
class WifiFormScope:
    """No SSID, passphrase, provider credential or reusable public handle."""

    fingerprint: str
    opened_at: float
    deadline: float
    generation: int

    @classmethod
    def open(cls, context: ManagementContext, session: object, *, now: float, generation: int = 0) -> WifiFormScope:
        observed = _clock(now)
        return cls(_fingerprint(context, session), observed, observed + 300, _generation(generation))

    def _require_context(self, context: ManagementContext, session: object, *, now: float) -> None:
        current = _clock(now)
        if not self.opened_at <= current < self.deadline or not compare_digest(self.fingerprint, _fingerprint(context, session)):
            raise ManagementError("Open a new private Wi-Fi form")

    def require(self, context: ManagementContext, session: object, *, now: float, generation: int = 0) -> None:
        self._require_context(context, session, now=now)
        if _generation(generation) != self.generation:
            raise ManagementError("Open a new private Wi-Fi form")

    def require_result(self, context: ManagementContext, session: object, *, now: float, generation: int) -> None:
        """Only this form's one dispatched attempt can confirm its own result."""
        self._require_context(context, session, now=now)
        if _generation(generation) != self.generation + 1:
            raise ManagementError("Open a new private Wi-Fi form")
