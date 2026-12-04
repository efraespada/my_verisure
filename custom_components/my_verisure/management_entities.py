"""Shared physical-device control discovery and authenticated execution.

Generated with ha-integration@aurora-smart-home v1.1.0
https://github.com/tonylofgren/aurora-smart-home
"""

from __future__ import annotations

from typing import Any, ClassVar

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.entity import DeviceInfo, EntityCategory
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .coordinator import MyVerisureDataUpdateCoordinator
from .core.application.management import ManagementAction as A
from .core.application.management_view import management_view
from .core.const import CONF_MANAGEMENT_ENABLED, DOMAIN


def _view(entry: ConfigEntry, coordinator: MyVerisureDataUpdateCoordinator, *, discovery: bool = False) -> dict[str, Any]:
    panel, capabilities = coordinator._panel_capabilities_from_stored_data()
    return management_view(
        coordinator.data, entry_id=entry.entry_id, installation_id=coordinator.installation_id,
        panel=panel, capabilities=capabilities,
        enabled=True if discovery else entry.options.get(CONF_MANAGEMENT_ENABLED),
        fresh=coordinator.last_update_success,
    )


@callback
def async_discover_controls(
    hass: HomeAssistant, entry: ConfigEntry, add: AddEntitiesCallback,
    factory: type[DeviceManagementEntity],
) -> None:
    """Discover supported entities from existing snapshots; never query a device."""
    coordinator: MyVerisureDataUpdateCoordinator = entry.runtime_data
    known: set[tuple[str, str]] = set()

    @callback
    def reconcile() -> None:
        entities = []
        for row in _view(entry, coordinator, discovery=True)["devices"]:
            for setting, action in factory.controls.items():
                identity = row["reference"], setting
                if identity not in known and action.value in row["actions"]:
                    known.add(identity)
                    entities.append(factory(coordinator, entry, row["reference"], setting))
        if entities:
            add(entities)

    reconcile()
    entry.async_on_unload(coordinator.async_add_listener(reconcile))


class DeviceManagementEntity(CoordinatorEntity[MyVerisureDataUpdateCoordinator]):
    """A thin presentation adapter; service admission remains authoritative."""

    controls: ClassVar[dict[str, A]] = {}
    _attr_has_entity_name = True
    _attr_entity_category = EntityCategory.CONFIG
    _attr_should_poll = False

    def __init__(self, coordinator: MyVerisureDataUpdateCoordinator, entry: ConfigEntry, reference: str, setting: str) -> None:
        super().__init__(coordinator)
        self._entry = entry
        self.reference = reference
        self.setting = setting
        self._busy = False
        self._attr_translation_key = f"device_{setting}"
        self._attr_unique_id = f"{entry.entry_id}_{reference}_{setting}"
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, reference)})

    def _row(self) -> dict[str, Any] | None:
        return next((row for row in _view(self._entry, self.coordinator)["devices"] if row["reference"] == self.reference), None)

    def _target(self) -> dr.DeviceEntry | None:
        device = dr.async_get(self.hass).async_get_device_by_identifier((DOMAIN, self.reference), self._entry.entry_id)
        return device if device is not None and not device.disabled else None

    @property
    def available(self) -> bool:
        row = self._row()
        return bool(
            not self._busy and not getattr(self.coordinator, "_closing", False)
            and row is not None and self.controls[self.setting].value in row["actions"]
            and self._target() is not None
        )

    def observation(self) -> dict[str, Any]:
        return self.coordinator.management_device_settings(self.reference).get(self.setting, {})

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {"observation": self.observation()}

    async def execute(self, values: dict[str, Any]) -> None:
        """Keep the initiating context and route through the shared admin service."""
        target = self._target()
        if not self.available or target is None:
            raise HomeAssistantError("This Verisure device control is unavailable")
        self._busy = True
        try:
            await self.hass.services.async_call(
                DOMAIN, self.controls[self.setting].value, {"device_id": target.id, **values},
                blocking=True, context=self._context,
                return_response=self.controls[self.setting] is A.GET_SENSOR_MODES,
            )
        finally:
            self._busy = False
            if self.entity_id is not None:
                self.async_write_ha_state()
