"""Open keypad sound settings from the installation and the eligible keypad."""

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import Event, callback
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .coordinator import MyVerisureDataUpdateCoordinator
from .core.application.svk_sound import SVK_SOUND_UNAVAILABLE
from .core.const import DOMAIN
from .private_installation_entities import PrivateInstallationLinkButton


class SvkSoundButton(PrivateInstallationLinkButton):
    _attr_translation_key = "open_svk_sound"
    _attr_icon = "mdi:volume-high"
    unauthenticated = "Open the Verisure sound levels as a Home Assistant administrator"
    unavailable = SVK_SOUND_UNAVAILABLE
    anchor = "#svk-sound"
    notification = "svk_sound"
    titles = ("Verisure keypad sound levels", "Volumen de los teclados Verisure")
    labels = ("Open keypad sound levels in My Verisure", "Abrir el volumen de los teclados en My Verisure")

    def __init__(self, coordinator: MyVerisureDataUpdateCoordinator, entry: ConfigEntry, reference: str | None) -> None:
        super().__init__(coordinator, entry)
        self._reference = reference
        if reference is not None:
            self._attr_device_info = dr.DeviceInfo(identifiers={(DOMAIN, reference)})
            self._attr_unique_id = f"{entry.entry_id}_{reference}_{self.translation_key}"

    @property
    def available(self) -> bool:
        scope = self.coordinator.svk_sound_scope()
        return scope is not None and (self._reference is None or any(target.reference == self._reference for target in scope.targets))

    def link_anchor(self) -> str:
        return self.anchor if self._reference is None else f"{self.anchor}-{self._reference.removeprefix('physical_')}"


@callback
def async_discover_svk_sound(entry: ConfigEntry, add: AddEntitiesCallback) -> None:
    coordinator = entry.runtime_data
    if not isinstance(coordinator, MyVerisureDataUpdateCoordinator):
        return
    known: set[str | None] = set()
    hass = coordinator.hass
    registry = dr.async_get(hass)

    @callback
    def reconcile() -> None:
        scope = coordinator.svk_sound_scope()
        if scope is None:
            return
        references = [None, *(target.reference for target in scope.targets)]
        buttons = [SvkSoundButton(coordinator, entry, reference) for reference in references if reference not in known]
        known.update(references)
        if buttons:
            add(buttons)

    @callback
    def registry_changed(event: Event[dr.EventDeviceRegistryUpdatedData]) -> None:
        device = registry.async_get(event.data["device_id"])
        if device is not None and device.config_entry_id == entry.entry_id:
            reconcile()

    reconcile()
    entry.async_on_unload(entry.async_on_state_change(reconcile))
    entry.async_on_unload(coordinator.async_add_listener(reconcile))
    entry.async_on_unload(hass.bus.async_listen(dr.EVENT_DEVICE_REGISTRY_UPDATED, registry_changed))
