"""Open the private system details from the installation card."""

from .coordinator import MyVerisureDataUpdateCoordinator
from .core.application.system_information import SYSTEM_INFORMATION_UNAVAILABLE
from .private_installation_entities import PrivateInstallationLinkButton


class SystemInformationButton(PrivateInstallationLinkButton):
    _attr_translation_key = "open_system_information"
    unauthenticated = "Open the Verisure system information as a Home Assistant administrator"
    unavailable = SYSTEM_INFORMATION_UNAVAILABLE
    anchor = "#system-information"
    notification = "system_information"
    titles = ("Verisure system information", "Información del sistema Verisure")
    labels = ("Open system information in My Verisure", "Abrir la información del sistema en My Verisure")

    @staticmethod
    def supported(coordinator: MyVerisureDataUpdateCoordinator) -> bool:
        return coordinator.system_information_scope() is not None
