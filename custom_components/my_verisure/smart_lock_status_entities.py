"""Open the private status view from the installation and its lock devices."""

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import Event, callback
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .coordinator import MyVerisureDataUpdateCoordinator
from .core.application.smart_lock_status import SMART_LOCK_STATUS_UNAVAILABLE
from .core.const import DOMAIN
from .private_installation_entities import PrivateInstallationLinkButton


class SmartLockStatusButton(PrivateInstallationLinkButton):
    _attr_translation_key = "open_smart_lock_status"
    _attr_icon = "mdi:lock-outline"
    unauthenticated = "Open the Verisure smart lock status as a Home Assistant administrator"
    unavailable = SMART_LOCK_STATUS_UNAVAILABLE
    anchor = "#smart-lock-status"
    notification = "smart_lock_status"
    titles = ("Verisure smart lock status", "Estado de cerraduras Verisure")
    labels = ("Open smart lock status in My Verisure", "Abrir el estado de cerraduras en My Verisure")

    def __init__(self, coordinator: MyVerisureDataUpdateCoordinator, entry: ConfigEntry, reference: str | None) -> None:
        super().__init__(coordinator, entry)
        self._reference = reference
        if reference is not None:
            self._attr_device_info = dr.DeviceInfo(identifiers={(DOMAIN, reference)})
            self._attr_unique_id = f"{entry.entry_id}_{reference}_{self.translation_key}"

    @property
    def available(self) -> bool:
        scope = self.coordinator.smart_lock_status_scope()
        return scope is not None and (self._reference is None or any(target.reference == self._reference for target in scope.targets))


@callback
def async_discover_smart_lock_status(entry: ConfigEntry, add: AddEntitiesCallback) -> None:
    coordinator = entry.runtime_data
    if not isinstance(coordinator, MyVerisureDataUpdateCoordinator):
        return
    known: set[str | None] = set()
    hass = coordinator.hass
    registry = dr.async_get(hass)

    @callback
    def reconcile() -> None:
        scope = coordinator.smart_lock_status_scope()
        if scope is None:
            return
        references = [None, *(target.reference for target in scope.targets)]
        buttons = [SmartLockStatusButton(coordinator, entry, reference) for reference in references if reference not in known]
        known.update(references)
        if buttons:
            add(buttons)

    @callback
    def registry_changed(event: Event[dr.EventDeviceRegistryUpdatedData]) -> None:
        device = registry.async_get(event.data["device_id"])
        if device is not None and entry.entry_id in device.config_entries:
            reconcile()

    reconcile()
    entry.async_on_unload(entry.async_on_state_change(reconcile))
    entry.async_on_unload(coordinator.async_add_listener(reconcile))
    entry.async_on_unload(hass.bus.async_listen(dr.EVENT_DEVICE_REGISTRY_UPDATED, registry_changed))
