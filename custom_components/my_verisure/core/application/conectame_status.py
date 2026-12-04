"""Project Conéctame subscription status for one authorized installation."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from hashlib import sha256
import json
from typing import Literal, Protocol

from .management import LEGACY_PANELS, PARTITION_PANELS, ManagementContext, ManagementError


CONECTAME_STATUS_UNAVAILABLE = "The Verisure Conéctame status is unavailable"
ConectameStatus = Literal["enabled", "pending", "disabled", "unknown"]
_STATUSES: dict[str, ConectameStatus] = {
    "ENABLED": "enabled", "PENDING": "pending", "DISABLED": "disabled",
}


@dataclass(frozen=True, repr=False)
class ConectameStatusScope:
    binding: str

    @classmethod
    def open(cls, context: ManagementContext, session: object) -> ConectameStatusScope:
        if (context.panel not in LEGACY_PANELS | PARTITION_PANELS or "82" not in context.services
                or not context.capabilities or not isinstance(session, str) or not session):
            raise ManagementError(CONECTAME_STATUS_UNAVAILABLE)
        material = ("conectame-status-v1", context.installation_id, context.panel, context.capabilities, session)
        return cls(sha256(json.dumps(material).encode()).hexdigest())

    def require_context(self, context: ManagementContext, session: object) -> None:
        if self != self.open(context, session):
            raise ManagementError(CONECTAME_STATUS_UNAVAILABLE)


class ConectameStatusRepository(Protocol):
    async def conectame_status(
        self, context: ManagementContext, scope: ConectameStatusScope, guard: Callable[[], None],
    ) -> ConectameStatus:
        ...


def conectame_status(payload: Mapping[str, object]) -> ConectameStatus:
    """Use the installation status and discard mobile and geofencing details."""
    status = payload.get("status")
    return _STATUSES.get(status, "unknown") if isinstance(status, str) else "unknown"
