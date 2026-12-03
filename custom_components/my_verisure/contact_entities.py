"""Native contact observations and one shared on-demand read.

Generated with ha-integration@aurora-smart-home v1.1.0
https://github.com/tonylofgren/aurora-smart-home
"""

from __future__ import annotations

from typing import Any

from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from homeassistant.components.button import ButtonEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .coordinator import MyVerisureDataUpdateCoordinator
from .core.application.management import ManagementAction
from .core.const import DOMAIN


class ContactEntity(CoordinatorEntity[MyVerisureDataUpdateCoordinator]):
    """Keep the original physical registry identity and shared observation."""

    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(
        self, coordinator: MyVerisureDataUpdateCoordinator, reference: str | None,
    ) -> None:
        super().__init__(coordinator)
        self._entry = coordinator.config_entry
        self._reference = reference
        self._identifier = (DOMAIN, self._entry.entry_id if reference is None else reference)
        self._attr_device_info = dr.DeviceInfo(identifiers={self._identifier})
        self._attr_unique_id = f"{self._entry.entry_id}_{reference or 'installation'}_{self.translation_key}"

    @property
    def available(self) -> bool:
        registry = dr.async_get(self.hass)
        device = registry.async_get_device_by_identifier(self._identifier, self._entry.entry_id)
        if device is None or device.disabled:
            return False
        contacts = self.coordinator.management_contacts()["contacts"]
        return bool(contacts) if self._reference is None else self._reference in contacts


class ContactStatusSensor(ContactEntity, BinarySensorEntity):
    """A missing or stale report cannot become a closed contact."""

    _attr_translation_key = "reported_contact_state"
    _attr_device_class = BinarySensorDeviceClass.OPENING
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    @property
    def is_on(self) -> bool | None:
        return self.coordinator.management_contacts()["contacts"].get(self._reference, {}).get("open")

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        observation = self.coordinator.management_contacts()
        reading = observation["contacts"].get(self._reference, {})
        return {"observation_state": observation["state"], "observed_at": observation["observed_at"],
                "provider_reported_at": reading.get("reported_at")}


class ContactReadButton(ContactEntity, ButtonEntity):
    """Read the installation once even when started on a contact device."""

    _attr_translation_key = "read_contact_states"
    _attr_entity_category = EntityCategory.CONFIG
    _attr_icon = "mdi:door"

    async def async_press(self) -> None:
        if not self.available:
            raise HomeAssistantError("Current contact status is unavailable")
        result = await self.hass.services.async_call(
            DOMAIN, ManagementAction.GET_CONTACT_STATES.value,
            {"config_entry_id": self._entry.entry_id}, blocking=True, context=self._context, return_response=True,
        )
        if isinstance(result, dict) and result.get("outcome") == "intervention_required":
            raise HomeAssistantError("Manual verification is required for this Verisure read",
                                     translation_domain=DOMAIN, translation_key="history_intervention_required")


@callback
def async_discover_contact_controls(
    hass: HomeAssistant, entry: ConfigEntry, add: AddEntitiesCallback, factory: type[ContactEntity],
) -> None:
    coordinator = entry.runtime_data
    if not isinstance(coordinator, MyVerisureDataUpdateCoordinator):
        return
    registry = dr.async_get(hass)
    known: set[str | None] = set()

    @callback
    def reconcile() -> None:
        contacts = coordinator.management_contacts()["contacts"]
        if not contacts:
            return
        references: list[str | None] = list(contacts)
        if factory is ContactReadButton:
            references.insert(0, None)
        entities = []
        for reference in references:
            if reference in known:
                continue
            device = registry.async_get_device_by_identifier((DOMAIN, reference or entry.entry_id), entry.entry_id)
            if device is not None and not device.disabled:
                known.add(reference)
                entities.append(factory(coordinator, reference))
        if entities:
            add(entities)

    reconcile()
    entry.async_on_unload(coordinator.async_add_listener(reconcile))
