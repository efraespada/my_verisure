"""Device aliases backed by the shared installation management service.

Generated with ha-integration@aurora-smart-home v1.1.0
https://github.com/tonylofgren/aurora-smart-home
"""

from typing import ClassVar

from homeassistant.components.text import TextEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .core.application.management import ManagementAction as A, validate_alias
from .management_entities import DeviceManagementEntity, async_discover_controls


class DeviceAliasText(DeviceManagementEntity, TextEntity):
    """Edit Verisure's label without changing a local HA device name or area."""

    controls: ClassVar[dict[str, A]] = {"alias": A.RENAME_DEVICE}
    _attr_native_min = 1
    _attr_native_max = 11
    _attr_pattern = r"[a-zA-Z0-9 ]{1,11}"

    @property
    def native_value(self) -> str | None:
        observation = self.observation()
        if observation:
            value = observation.get("value")
        else:
            row = self._row()
            value = row.get("alias") if row else None
        if isinstance(value, str):
            try:
                return validate_alias(value)
            except ValueError:
                pass
        return None

    async def async_set_value(self, value: str) -> None:
        await self.execute({"alias": value})


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback) -> None:
    async_discover_controls(hass, entry, async_add_entities, DeviceAliasText)
