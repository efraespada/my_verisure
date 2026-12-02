"""Installation delay control discovery and context-preserving service execution.

Generated with ha-integration@aurora-smart-home v1.1.0
https://github.com/tonylofgren/aurora-smart-home
"""

from __future__ import annotations

from typing import Any, ClassVar

from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .coordinator import MyVerisureDataUpdateCoordinator
from .core.application.management import ManagementAction as A
from .core.application.management_view import management_view
from .core.application.panel_delay_change import LEGACY_DELAY_FIELDS, PARTITION_DELAY_FIELDS
from .core.application.panel_settings_state import panel_resource_reference
from .core.const import CONF_MANAGEMENT_ENABLED, DOMAIN
from .device import get_device_info


def panel_control_view(entry: ConfigEntry, coordinator: MyVerisureDataUpdateCoordinator, *, discovery: bool = False) -> dict[str, Any]:
    panel, capabilities = coordinator._panel_capabilities_from_stored_data()
    return management_view(coordinator.data, entry_id=entry.entry_id, installation_id=coordinator.installation_id,
                           panel=panel, capabilities=capabilities, enabled=True if discovery else entry.options.get(CONF_MANAGEMENT_ENABLED),
                           fresh=coordinator.last_update_success)


@callback
def async_discover_panel_controls(hass: HomeAssistant, entry: ConfigEntry, add: AddEntitiesCallback, factory: type[PanelManagementEntity]) -> None:
    """Use cached entitlements and explicit observations, never a discovery read."""
    coordinator: MyVerisureDataUpdateCoordinator = entry.runtime_data
    known: set[tuple[str, str]] = set()

    @callback
    def reconcile() -> None:
        view = panel_control_view(entry, coordinator, discovery=True)
        targets = []
        if factory.read_control:
            if A.GET_ENTRY_EXIT_DELAYS.value in view["actions"]:
                targets = [("delays", "read_delays")]
        elif A.SET_ENTRY_EXIT_DELAYS.value in view["actions"]:
            targets = [(panel_resource_reference(coordinator.installation_id, view["panel"]), setting) for setting in LEGACY_DELAY_FIELDS]
        elif A.SET_PARTITION_DELAYS.value in view["actions"]:
            targets = [(row["reference"], setting) for row in coordinator.management_panel_settings().get("resources", []) for setting in PARTITION_DELAY_FIELDS]
        entities = []
        for reference, setting in targets:
            identity = reference, setting
            if identity not in known:
                known.add(identity)
                entities.append(factory(coordinator, entry, reference, setting))
        if entities:
            add(entities)

    reconcile()
    entry.async_on_unload(coordinator.async_add_listener(reconcile))


class PanelManagementEntity(CoordinatorEntity[MyVerisureDataUpdateCoordinator]):
    """A thin presentation adapter for the existing installation device."""

    read_control: ClassVar[bool] = False
    _attr_has_entity_name = True
    _attr_entity_category = EntityCategory.CONFIG
    _attr_should_poll = False

    def __init__(self, coordinator: MyVerisureDataUpdateCoordinator, entry: ConfigEntry, reference: str, setting: str) -> None:
        super().__init__(coordinator)
        self._entry, self.reference, self.setting = entry, reference, setting
        self._busy = False
        self._attr_translation_key = f"panel_{setting}"
        self._attr_unique_id = f"{entry.entry_id}_{reference}_{setting}"
        self._attr_device_info = get_device_info(entry)
        self._update_labels()

    def _row(self) -> dict[str, Any] | None:
        return next((row for row in self.coordinator.management_panel_settings().get("resources", []) if row["reference"] == self.reference), None)

    def _update_labels(self) -> None:
        if self.setting in PARTITION_DELAY_FIELDS:
            row = self._row()
            placeholders = {"partition": row["partition_name"], "mode": row["mode_label"]} if row is not None else {"partition": "?", "mode": "?"}
            if placeholders != getattr(self, "_attr_translation_placeholders", None):
                self._attr_translation_placeholders = placeholders
                self.__dict__.pop("name", None)

    @callback
    def _handle_coordinator_update(self) -> None:
        self._update_labels()
        super()._handle_coordinator_update()

    @property
    def action(self) -> A:
        if self.read_control:
            return A.GET_ENTRY_EXIT_DELAYS
        return A.SET_ENTRY_EXIT_DELAYS if self.setting in LEGACY_DELAY_FIELDS else A.SET_PARTITION_DELAYS

    def _target(self) -> dr.DeviceEntry | None:
        device = dr.async_get(self.hass).async_get_device_by_identifier((DOMAIN, self._entry.entry_id), self._entry.entry_id)
        return device if device is not None and not device.disabled else None

    def _baseline(self) -> dict[str, int] | None:
        row = self._row()
        fields = LEGACY_DELAY_FIELDS if self.setting in LEGACY_DELAY_FIELDS else PARTITION_DELAY_FIELDS
        if row is None:
            return None
        settings = row["settings"]
        choices = panel_control_view(self._entry, self.coordinator)["delay_write_options"]
        if choices is None or any(settings[field]["state"] != "confirmed" or type(settings[field]["value"]) is not int
                                  or settings[field]["value"] not in choices["entry" if field.startswith("entry") else "exit"] for field in fields):
            return None
        return {field: settings[field]["value"] for field in fields}

    @property
    def available(self) -> bool:
        view = panel_control_view(self._entry, self.coordinator)
        return bool(
            not self._busy and not getattr(self.coordinator, "_closing", False)
            and self._entry.state is ConfigEntryState.LOADED and self._entry.runtime_data is self.coordinator
            and self._entry.data.get("installation_id") == self.coordinator.installation_id
            and self.action.value in view["actions"] and self._target() is not None
            and (self.read_control or self._baseline() is not None and self.offered_options())
        )

    def offered_options(self) -> list[int]:
        choices = panel_control_view(self._entry, self.coordinator)["delay_write_options"]
        return choices["entry" if self.setting.startswith("entry") else "exit"] if choices is not None else []

    def observation(self) -> dict[str, Any]:
        row = self._row()
        return row["settings"][self.setting] if row is not None else {}

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {"observation": self.observation(), "unit_of_measurement": "s"}

    async def execute(self, values: dict[str, Any]) -> None:
        if not self.available:
            raise HomeAssistantError("This Verisure panel control is unavailable")
        self._busy = True
        try:
            await self.hass.services.async_call(DOMAIN, self.action.value, {"config_entry_id": self._entry.entry_id, **values},
                                              blocking=True, context=self._context, return_response=True)
        finally:
            self._busy = False
            if self.entity_id is not None:
                self.async_write_ha_state()
