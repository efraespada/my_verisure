"""Native installation controls for the same on-demand remote inspection read."""

from datetime import date
from typing import Any

from homeassistant.components.button import ButtonEntity
from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .coordinator import MyVerisureDataUpdateCoordinator
from .core.application.management import ManagementAction
from .core.application.remote_revision import revision_date
from .core.const import DOMAIN
from .device import get_device_info


class RemoteRevisionEntity(CoordinatorEntity[MyVerisureDataUpdateCoordinator]):
    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, coordinator: MyVerisureDataUpdateCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator)
        self._entry = entry
        self._attr_device_info = get_device_info(entry)
        self._attr_unique_id = f"{entry.entry_id}_{self.translation_key}"

    @property
    def available(self) -> bool:
        device = dr.async_get(self.hass).async_get_device_by_identifier((DOMAIN, self._entry.entry_id), self._entry.entry_id)
        return bool(device is not None and not device.disabled and self.coordinator.management_remote_revision())


class RemoteRevisionSensor(RemoteRevisionEntity, SensorEntity):
    """Keep the provider calendar date and HA receipt separate."""

    _attr_translation_key = "last_remote_revision"
    _attr_device_class = SensorDeviceClass.DATE
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    @property
    def native_value(self) -> date | None:
        return revision_date(self.coordinator.management_remote_revision().get("date"))

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        observation = self.coordinator.management_remote_revision()
        return {"observation_state": observation.get("state"), "observed_at": observation.get("observed_at")}


class RemoteRevisionButton(RemoteRevisionEntity, ButtonEntity):
    """Pass the caller context to the shared administrator action."""

    _attr_translation_key = "read_last_remote_revision"
    _attr_entity_category = EntityCategory.CONFIG

    async def async_press(self) -> None:
        if not self.available:
            raise HomeAssistantError("Current remote inspection date is unavailable")
        result = await self.hass.services.async_call(
            DOMAIN, ManagementAction.GET_LAST_REMOTE_REVISION.value, {"config_entry_id": self._entry.entry_id},
            blocking=True, context=self._context, return_response=True,
        )
        if isinstance(result, dict) and result.get("outcome") == "intervention_required":
            raise HomeAssistantError("Manual verification is required for this Verisure read",
                                     translation_domain=DOMAIN, translation_key="history_intervention_required")


@callback
def async_discover_remote_revision(
    hass: HomeAssistant, entry: ConfigEntry, add: AddEntitiesCallback, factory: type[RemoteRevisionEntity],
) -> None:
    coordinator = entry.runtime_data
    if not isinstance(coordinator, MyVerisureDataUpdateCoordinator):
        return
    registry = dr.async_get(hass)
    added = False

    @callback
    def reconcile() -> None:
        nonlocal added
        if added or not coordinator.management_remote_revision():
            return
        device = registry.async_get_device_by_identifier((DOMAIN, entry.entry_id), entry.entry_id)
        if device is not None and not device.disabled:
            added = True
            add([factory(coordinator, entry)])

    reconcile()
    entry.async_on_unload(coordinator.async_add_listener(reconcile))
