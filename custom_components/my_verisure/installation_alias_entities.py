"""Native installation link to the Verisure alias workflow."""

from .coordinator import MyVerisureDataUpdateCoordinator
from .core.application.installation_alias import INSTALLATION_ALIAS_UNAVAILABLE
from .private_installation_entities import PrivateInstallationLinkButton


class InstallationAliasButton(PrivateInstallationLinkButton):
    _attr_translation_key = "open_installation_alias"
    unauthenticated = "Open the Verisure installation alias as a Home Assistant administrator"
    unavailable = INSTALLATION_ALIAS_UNAVAILABLE
    anchor = "#installation-alias"
    notification = "installation_alias"
    titles = ("Verisure installation alias", "Alias de la instalación en Verisure")
    labels = ("Open the installation alias in My Verisure", "Abrir el alias de la instalación en My Verisure")

    @staticmethod
    def supported(coordinator: MyVerisureDataUpdateCoordinator) -> bool:
        return coordinator.installation_alias_scope() is not None
