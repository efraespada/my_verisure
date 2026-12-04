"""Project an installation snapshot to physical inventory records."""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping
from dataclasses import dataclass
from hashlib import sha256
import json
from typing import Any


@dataclass(frozen=True)
class InventoryDevice:
    """An identifiable unit, independent of telemetry and remote controls."""

    identity: tuple[str, str, str]
    family: str
    alias: str | None
    code: str | None
    active: bool


def physical_reference(entry_id: str, installation_id: str, device: InventoryDevice) -> str:
    """Preserve the deployed opaque identity across HA presentation adapters."""
    material = json.dumps((entry_id, installation_id, *device.identity))
    return "physical_" + sha256(material.encode("utf-8")).hexdigest()


def inventory_rows(
    snapshot: Mapping[str, Any] | None,
    installation_id: str,
) -> tuple[Mapping[str, Any], ...]:
    detail = (snapshot or {}).get("detailed_installation")
    installation = detail.get("installation") if isinstance(detail, Mapping) else None
    if not isinstance(installation, Mapping) or installation.get("numinst") != installation_id:
        return ()
    records = installation.get("devices")
    if not isinstance(records, list):
        return ()
    return tuple(row for row in records if isinstance(row, Mapping))


def physical_inventory(
    snapshot: Mapping[str, Any] | None,
    installation_id: str,
) -> tuple[InventoryDevice, ...]:
    """Read identifiable rows from the installation bound to this entry."""
    candidates = []
    for row in inventory_rows(snapshot, installation_id):
        service, family, device_id = (
            row.get("id_service"), row.get("type"), row.get("id")
        )
        if not (
            isinstance(service, str) and service.strip()
            and isinstance(family, str) and family.strip()
            and isinstance(device_id, str) and device_id.strip()
        ):
            continue
        alias = row.get("name")
        code = row.get("code")
        candidates.append(InventoryDevice(
            (service, family, device_id),
            family,
            alias.strip() or None if isinstance(alias, str) else None,
            code if isinstance(code, str) and code.strip() else None,
            row.get("is_active") is True,
        ))

    counts = Counter(device.identity for device in candidates)
    return tuple(device for device in candidates if counts[device.identity] == 1)
