"""Register the physical devices discovered by an installation entry."""

from __future__ import annotations

from collections.abc import Mapping
from hashlib import sha256
import json
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator

from .core.application.device_inventory import InventoryDevice, physical_inventory
from .core.const import DOMAIN

_MODELS = {
    "CENT": "Control panel",
    "MG": "ShockSensor",
    "VK": "Key reader",
    "YP": "Photo detector",
    "YR": "Perimeter photo detector",
}


def registry_identifier(
    entry_id: str, installation_id: str, device: InventoryDevice,
) -> tuple[str, str]:
    """Derive the same opaque device reference for discovery and targeting."""
    material = json.dumps((entry_id, installation_id, *device.identity))
    key = sha256(material.encode("utf-8")).hexdigest()
    return DOMAIN, f"physical_{key}"


@callback
def async_track_physical_devices(
    hass: HomeAssistant,
    entry: ConfigEntry,
    coordinator: DataUpdateCoordinator[dict[str, Any]],
) -> None:
    """Keep the per-entry device registry current with completed snapshots."""
    registry = dr.async_get(hass)
    hub = registry.async_get_device_by_identifier((DOMAIN, entry.entry_id), entry.entry_id)
    installation_id = entry.data.get("installation_id")
    if hub is None or not isinstance(installation_id, str):
        return

    @callback
    def reconcile() -> None:
        snapshot = coordinator.data
        if not coordinator.last_update_success or not isinstance(snapshot, Mapping):
            return
        for device in physical_inventory(snapshot, installation_id):
            model = _MODELS.get(device.family, device.family)
            registry.async_get_or_create(
                config_entry_id=entry.entry_id,
                identifiers={registry_identifier(entry.entry_id, installation_id, device)},
                manufacturer="Verisure",
                model=model,
                name=device.alias or model,
                via_device_id=hub.id,
            )

    reconcile()
    entry.async_on_unload(coordinator.async_add_listener(reconcile))
