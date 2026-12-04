"""Open Conéctame installation status from the installation card."""

from .coordinator import MyVerisureDataUpdateCoordinator
from .core.application.conectame_status import CONECTAME_STATUS_UNAVAILABLE
from .private_installation_entities import PrivateInstallationLinkButton


class ConectameStatusButton(PrivateInstallationLinkButton):
    _attr_translation_key = "open_conectame_status"
    unauthenticated = "Open the Conéctame service status as a Home Assistant administrator"
    unavailable = CONECTAME_STATUS_UNAVAILABLE
    anchor = "#conectame-status"
    notification = "conectame_status"
    titles = ("Conéctame service status", "Estado del servicio Conéctame")
    labels = ("Open Conéctame in My Verisure", "Abrir el estado de Conéctame en My Verisure")

    @staticmethod
    def supported(coordinator: MyVerisureDataUpdateCoordinator) -> bool:
        return coordinator.conectame_status_scope() is not None
