"""Open the same private settings from the installation and the lock card."""

from .coordinator import MyVerisureDataUpdateCoordinator
from .core.application.smart_lock_settings import SMART_LOCK_SETTINGS_UNAVAILABLE
from .private_installation_entities import PrivateInstallationDeviceLinkButton


class SmartLockSettingsButton(PrivateInstallationDeviceLinkButton):
    _attr_translation_key = "open_smart_lock_settings"
    _attr_icon = "mdi:lock-clock"
    unauthenticated = "Open the Verisure lock settings as a Home Assistant administrator"
    unavailable = SMART_LOCK_SETTINGS_UNAVAILABLE
    anchor = "#smart-lock-settings"
    notification = "smart_lock_settings"
    titles = ("Verisure lock settings", "Ajustes de las cerraduras Verisure")
    labels = ("Open lock settings in My Verisure", "Abrir los ajustes de las cerraduras en My Verisure")

    @staticmethod
    def references(coordinator: MyVerisureDataUpdateCoordinator) -> tuple[str, ...]:
        scope = coordinator.smart_lock_settings_scope()
        return tuple(target.reference for target in scope.targets) if scope is not None else ()

    def link_anchor(self) -> str:
        return self.anchor if self._reference is None else f"{self.anchor}-{self._reference.removeprefix('physical_')}"
