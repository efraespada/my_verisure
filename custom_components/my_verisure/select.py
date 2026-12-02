"""Confirmed delay choices attached to the existing installation device.

Generated with ha-integration@aurora-smart-home v1.1.0
https://github.com/tonylofgren/aurora-smart-home
"""

from homeassistant.components.select import SelectEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .core.application.panel_delay_change import LEGACY_DELAY_FIELDS
from .panel_management_entities import PanelManagementEntity, async_discover_panel_controls


class PanelDelaySelect(PanelManagementEntity, SelectEntity):
    """Edit one field against the full confirmed baseline of its concrete target."""

    @property
    def options(self) -> list[str]:
        return [str(value) for value in self.offered_options()]

    @property
    def current_option(self) -> str | None:
        observation = self.observation()
        return str(observation["value"]) if observation.get("state") == "confirmed" and type(observation.get("value")) is int else None

    async def async_select_option(self, option: str) -> None:
        if not self.available or type(option) is not str or option not in self.options:
            raise HomeAssistantError("Select an available Verisure panel time")
        baseline = self._baseline()
        row = self._row()
        if baseline is None or row is None:
            raise HomeAssistantError("Read the Verisure panel times again")
        values = {**baseline, self.setting: int(option), "expected": baseline} if self.setting in LEGACY_DELAY_FIELDS else {
            "partition_id": row["partition_id"], "mode_id": row["mode_id"], self.setting: int(option), "expected": baseline,
        }
        await self.execute(values)


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback) -> None:
    async_discover_panel_controls(hass, entry, async_add_entities, PanelDelaySelect)
