"""Open keypad sound settings from the installation and the eligible keypad."""

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import callback
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .coordinator import MyVerisureDataUpdateCoordinator
from .core.application.svk_sound import SVK_SOUND_UNAVAILABLE
from .private_installation_entities import PrivateInstallationDeviceLinkButton, async_discover_private_device_links


class SvkSoundButton(PrivateInstallationDeviceLinkButton):
    _attr_translation_key = "open_svk_sound"
    _attr_icon = "mdi:volume-high"
    unauthenticated = "Open the Verisure sound levels as a Home Assistant administrator"
    unavailable = SVK_SOUND_UNAVAILABLE
    anchor = "#svk-sound"
    notification = "svk_sound"
    titles = ("Verisure keypad sound levels", "Volumen de los teclados Verisure")
    labels = ("Open keypad sound levels in My Verisure", "Abrir el volumen de los teclados en My Verisure")

    @staticmethod
    def references(coordinator: MyVerisureDataUpdateCoordinator) -> tuple[str, ...]:
        scope = coordinator.svk_sound_scope()
        return tuple(target.reference for target in scope.targets) if scope is not None else ()

    def link_anchor(self) -> str:
        return self.anchor if self._reference is None else f"{self.anchor}-{self._reference.removeprefix('physical_')}"


@callback
def async_discover_svk_sound(entry: ConfigEntry, add: AddEntitiesCallback) -> None:
    async_discover_private_device_links(entry, add, SvkSoundButton)
