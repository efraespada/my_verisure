"""Project the Home Status magnetic observation for unambiguous contacts.

Generated with ha-integration@aurora-smart-home v1.1.0
https://github.com/tonylofgren/aurora-smart-home
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from hashlib import sha256
import json
import re
from typing import Any

from .device_inventory import InventoryDevice, physical_reference
from .management import ManagementAction, ManagementContext, ManagementError

_UNAVAILABLE = "Current contact status is unavailable"
_CONTACT_FAMILIES = frozenset({"MG", "MR"})
_LIMIT = 512


@dataclass(frozen=True, repr=False)
class ContactTarget:
    """Keep the provider zone separate from the opaque Home Assistant reference."""

    reference: str
    zone: str


def contact_targets(entry_id: str, installation_id: str, devices: Sequence[InventoryDevice]) -> tuple[ContactTarget, ...]:
    """Join through the official family and ASCII slot construction."""
    if len(devices) > _LIMIT:
        return ()
    candidates = []
    for device in devices:
        code = device.code
        if device.family not in _CONTACT_FAMILIES or code is None or re.fullmatch(r"[0-9]{1,16}", code) is None:
            continue
        number = int(code)
        zone = device.family + (f"{number:02}" if number < 10 else code)
        candidates.append((zone, device))
    counts = Counter(zone for zone, _ in candidates)
    return tuple(sorted((
        ContactTarget(physical_reference(entry_id, installation_id, device), zone)
        for zone, device in candidates if device.active and counts[zone] == 1
    ), key=lambda target: target.reference))


def _binding(context: ManagementContext, session: object) -> str:
    if (not context.supports(ManagementAction.GET_CONTACT_STATES, None) or not context.capabilities
            or not isinstance(session, str) or not session):
        raise ManagementError(_UNAVAILABLE)
    return sha256(json.dumps([context.installation_id, context.panel, context.capabilities, session]).encode()).hexdigest()


@dataclass(frozen=True, repr=False)
class ContactReadScope:
    """The provider session, grant and exact active physical targets of one read."""

    binding: str
    targets: tuple[ContactTarget, ...]

    @classmethod
    def open(cls, context: ManagementContext, session: object, targets: tuple[ContactTarget, ...]) -> ContactReadScope:
        if not targets:
            raise ManagementError(_UNAVAILABLE)
        return cls(_binding(context, session), targets)

    def require_context(self, context: ManagementContext, session: object) -> None:
        if self.binding != _binding(context, session):
            raise ManagementError(_UNAVAILABLE)


def _timestamp(value: object) -> str | int | None:
    if type(value) is int and 0 <= value <= 2**53 - 1:
        return value
    if isinstance(value, str) and value.strip() and len(value) <= 64 and value.isprintable():
        return value
    return None


def contact_states(payload: object, scope: ContactReadScope) -> dict[str, Any]:
    """Report only confirmed contact values, with unknown for missing or duplicate rows."""
    if not isinstance(payload, Mapping) or payload.get("res") != "OK":
        raise ManagementError(_UNAVAILABLE)
    rows = payload.get("devices")
    if not isinstance(rows, list) or len(rows) > _LIMIT or any(not isinstance(row, Mapping) for row in rows):
        raise ManagementError(_UNAVAILABLE)
    zones = {target.zone for target in scope.targets}
    readings: dict[str, Mapping[str, Any] | None] = {}
    for row in rows:
        zone = row.get("zoneId")
        if isinstance(zone, str) and zone in zones:
            status = row.get("magneticState")
            readings[zone] = status if zone not in readings and isinstance(status, Mapping) else None
    contacts = {}
    for target in scope.targets:
        observation = readings.get(target.zone)
        value = observation.get("value") if observation is not None else None
        opened = value == "open" if isinstance(value, str) and value in ("open", "closed") else None
        reported = _timestamp(observation.get("timestamp")) if observation is not None and opened is not None else None
        contacts[target.reference] = {"open": opened, "reported_at": reported}
    return {"contacts": contacts}


def validate_contact_states(result: object, scope: ContactReadScope) -> dict[str, dict[str, Any]]:
    """Revalidate the exact projected result at the publication boundary."""
    if not isinstance(result, Mapping) or set(result) != {"contacts"}:
        raise ManagementError(_UNAVAILABLE)
    contacts = result["contacts"]
    if not isinstance(contacts, Mapping) or set(contacts) != {target.reference for target in scope.targets}:
        raise ManagementError(_UNAVAILABLE)
    rows = {}
    for key, row in contacts.items():
        if not isinstance(row, Mapping) or set(row) != {"open", "reported_at"}:
            raise ManagementError(_UNAVAILABLE)
        opened, reported = row["open"], row["reported_at"]
        if ((opened is not None and type(opened) is not bool)
                or reported is not None and (opened is None or _timestamp(reported) != reported)):
            raise ManagementError(_UNAVAILABLE)
        rows[key] = {"open": opened, "reported_at": reported}
    return rows
