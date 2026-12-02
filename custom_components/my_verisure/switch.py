"""Partial participation and chime controls with confirmed, nullable state.

Generated with ha-integration@aurora-smart-home v1.1.0
https://github.com/tonylofgren/aurora-smart-home
"""

from typing import Any, ClassVar

from homeassistant.components.switch import SwitchEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .core.application.management import ManagementAction as A
from .management_entities import DeviceManagementEntity, async_discover_controls
from .routine_management_entities import RoutineManagementEntity, async_discover_routine_controls


class RoutineNotificationSwitch(RoutineManagementEntity, SwitchEntity):
    """Observe the provider preference; unknown is never equivalent to false."""

    @property
    def is_on(self) -> bool | None:
        observation = self.observation()
        value = observation.get("value")
        return value if observation.get("state") == "confirmed" and type(value) is bool else None

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self.execute({"only_failures": True, "expected": self.is_on})

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self.execute({"only_failures": False, "expected": self.is_on})


class DeviceSettingSwitch(DeviceManagementEntity, SwitchEntity):
    """Never interpret an unobserved, pending or expired value as disabled."""

    controls: ClassVar[dict[str, A]] = {"partial_day": A.SET_SENSOR_MODES, "partial_night": A.SET_SENSOR_MODES, "chime": A.SET_DEVICE_CHIME}

    @property
    def is_on(self) -> bool | None:
        value = self.observation().get("value")
        return value if type(value) is bool else None

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self.execute({"enabled" if self.setting == "chime" else self.setting: True})

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self.execute({"enabled" if self.setting == "chime" else self.setting: False})


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback) -> None:
    async_discover_controls(hass, entry, async_add_entities, DeviceSettingSwitch)
    async_discover_routine_controls(hass, entry, async_add_entities, RoutineNotificationSwitch)
