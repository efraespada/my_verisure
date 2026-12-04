"""Link the installation card to the private panel exceptions view."""

from .coordinator import MyVerisureDataUpdateCoordinator
from .core.application.panel_exceptions import PANEL_EXCEPTIONS_UNAVAILABLE
from .private_installation_entities import PrivateInstallationLinkButton


class PanelExceptionsButton(PrivateInstallationLinkButton):
    _attr_translation_key = "open_panel_exceptions"
    unavailable = PANEL_EXCEPTIONS_UNAVAILABLE
    unauthenticated = "Open the Verisure panel exceptions as a Home Assistant administrator"
    anchor = "#panel-exceptions"
    notification = "panel_exceptions"
    titles = ("Verisure panel alerts", "Avisos del panel Verisure")
    labels = ("Open panel alerts in My Verisure", "Abrir avisos del panel en My Verisure")

    @staticmethod
    def supported(coordinator: MyVerisureDataUpdateCoordinator) -> bool:
        return coordinator.panel_exceptions_scope() is not None
