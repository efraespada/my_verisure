"""Identify reader capability and project the installation's reported doorbell bindings."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from hashlib import sha256
import json
from typing import Any, Protocol, TypedDict

from .device_inventory import inventory_rows, physical_inventory, physical_reference
from .management import LEGACY_PANELS, PARTITION_PANELS, ManagementContext, ManagementError
from .svk_sound import SvkSoundTarget


DOORBELL_UNAVAILABLE = "The Verisure doorbell destinations are unavailable"
_LIMIT = 64


def _has_doorbell(row: Mapping[str, object]) -> bool:
    config = row.get("config")
    flags = config.get("flags") if isinstance(config, Mapping) else None
    return isinstance(flags, Mapping) and type(flags.get("doorbell_button")) is bool


def doorbell_readers(entry: str, installation: str, snapshot: Mapping[str, Any] | None) -> tuple[str, ...]:
    supported = {(row.get("id_service"), row.get("type"), row.get("id")) for row in inventory_rows(snapshot, installation)
                 if row.get("type") == "VK" and _has_doorbell(row)
                 and isinstance(row.get("id_service"), str) and isinstance(row.get("id"), str)}
    return tuple(sorted(physical_reference(entry, installation, device) for device in physical_inventory(snapshot, installation)
                        if device.active and device.identity in supported))


@dataclass(frozen=True, repr=False)
class DoorbellScope:
    binding: str
    readers: tuple[str, ...]
    keypads: tuple[SvkSoundTarget, ...]

    @classmethod
    def open(cls, context: ManagementContext, session: object, readers: tuple[str, ...],
             keypads: tuple[SvkSoundTarget, ...]) -> DoorbellScope:
        if (context.panel not in LEGACY_PANELS | PARTITION_PANELS or "508" not in context.services
                or not context.capabilities or not 1 <= len(readers) <= _LIMIT or not isinstance(session, str) or not session):
            raise ManagementError(DOORBELL_UNAVAILABLE)
        roster = tuple((target.reference, target.zone, target.serial) for target in keypads)
        material = ("doorbell-routing-v1", context.installation_id, context.panel, context.capabilities, session, readers, roster)
        return cls(sha256(json.dumps(material).encode()).hexdigest(), readers, keypads)

    def require_context(self, context: ManagementContext, session: object) -> None:
        if self != self.open(context, session, self.readers, self.keypads):
            raise ManagementError(DOORBELL_UNAVAILABLE)


class DoorbellRouting(TypedDict):
    keypads: list[str] | None
    unresolved: int


class DoorbellRoutingRepository(Protocol):
    async def doorbell_routing(self, context: ManagementContext, scope: DoorbellScope,
                               guard: Callable[[], None]) -> DoorbellRouting:
        ...


def doorbell_routing(payload: Mapping[str, object], scope: DoorbellScope) -> DoorbellRouting:
    """Keep the observation installation-wide and omit provider identifiers."""
    config = payload.get("config")
    if config is not None and not isinstance(config, Mapping):
        raise ManagementError(DOORBELL_UNAVAILABLE)
    bindings = config.get("bindings") if isinstance(config, Mapping) else None
    if bindings is None:
        return {"keypads": None, "unresolved": 0}
    if not isinstance(bindings, list) or len(bindings) > _LIMIT:
        raise ManagementError(DOORBELL_UNAVAILABLE)
    zones: set[str] = set()
    for row in bindings:
        if not isinstance(row, Mapping):
            raise ManagementError(DOORBELL_UNAVAILABLE)
        actions = row.get("action")
        if isinstance(actions, str):
            actions = [actions]
        if not isinstance(actions, list) or len(actions) > _LIMIT:
            raise ManagementError(DOORBELL_UNAVAILABLE)
        for action in actions:
            if not isinstance(action, str) or not 0 < len(action) <= 64 or not action.isprintable():
                raise ManagementError(DOORBELL_UNAVAILABLE)
            zones.add(action)
        if len(zones) > _LIMIT:
            raise ManagementError(DOORBELL_UNAVAILABLE)
    known = {target.zone: target.reference for target in scope.keypads}
    return {"keypads": sorted(known[zone] for zone in zones.intersection(known)), "unresolved": len(zones.difference(known))}
