"""Project the technical fields of the official System Information screen."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from hashlib import sha256
import json
from typing import Protocol, TypedDict

from .management import LEGACY_PANELS, PARTITION_PANELS, ManagementContext, ManagementError


SYSTEM_INFORMATION_UNAVAILABLE = "The Verisure system information is unavailable"


@dataclass(frozen=True, repr=False)
class SystemInformationScope:
    binding: str

    @classmethod
    def open(cls, context: ManagementContext, session: object) -> SystemInformationScope:
        if (context.panel not in LEGACY_PANELS | PARTITION_PANELS or "94" not in context.services
                or not context.capabilities or not isinstance(session, str) or not session):
            raise ManagementError(SYSTEM_INFORMATION_UNAVAILABLE)
        material = ("system-information-v1", context.installation_id, context.panel, context.capabilities, session)
        return cls(sha256(json.dumps(material).encode()).hexdigest())

    def require_context(self, context: ManagementContext, session: object) -> None:
        if self != self.open(context, session):
            raise ManagementError(SYSTEM_INFORMATION_UNAVAILABLE)


class SystemInformation(TypedDict):
    panel_type: str | None
    panel_version: str | None
    installation_date: str | None


class SystemInformationRepository(Protocol):
    async def system_information(
        self, context: ManagementContext, scope: SystemInformationScope, guard: Callable[[], None],
    ) -> SystemInformation:
        ...


def _literal(value: object, limit: int) -> str | None:
    if not isinstance(value, str) or not value.strip() or len(value) > limit or not value.isprintable():
        return None
    return value


def system_information(payload: Mapping[str, object]) -> SystemInformation:
    """Keep the provider's civil date and panel labels independent of local settings."""
    data = payload.get("systemInfo")
    if data is None:
        data = {}
    if not isinstance(data, Mapping):
        raise ManagementError(SYSTEM_INFORMATION_UNAVAILABLE)
    return {
        "panel_type": _literal(data.get("panelType"), 64),
        "panel_version": _literal(data.get("panelVersion"), 64),
        "installation_date": _literal(data.get("installationDate"), 32),
    }
