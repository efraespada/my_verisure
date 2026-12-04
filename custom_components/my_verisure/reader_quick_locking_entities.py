"""Link the installation and compatible readers to the same private read."""

from .coordinator import MyVerisureDataUpdateCoordinator
from .core.application.reader_quick_locking import QUICK_LOCKING_UNAVAILABLE
from .private_installation_entities import PrivateInstallationDeviceLinkButton


class ReaderQuickLockingButton(PrivateInstallationDeviceLinkButton):
    _attr_translation_key = "open_reader_quick_locking"
    _attr_icon = "mdi:door-closed"
    unauthenticated = "Open the Verisure reader settings as a Home Assistant administrator"
    unavailable = QUICK_LOCKING_UNAVAILABLE
    anchor = "#reader-quick-locking"
    notification = "reader_quick_locking"
    titles = ("Verisure reader closing settings", "Cierre de puerta en lectores Verisure")
    labels = ("Open reader closing settings in My Verisure", "Abrir el cierre de puerta en My Verisure")

    @staticmethod
    def references(coordinator: MyVerisureDataUpdateCoordinator) -> tuple[str, ...]:
        scope = coordinator.reader_quick_locking_scope()
        return tuple(target.reference for target in scope.targets) if scope is not None else ()
