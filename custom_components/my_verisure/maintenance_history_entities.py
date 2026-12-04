"""Open private completed visits from the installation device."""

from .coordinator import MyVerisureDataUpdateCoordinator
from .core.application.maintenance_history import MAINTENANCE_HISTORY_UNAVAILABLE
from .private_installation_entities import PrivateInstallationLinkButton


class MaintenanceHistoryButton(PrivateInstallationLinkButton):
    _attr_translation_key = "open_maintenance_history"
    unauthenticated = "Open the Verisure maintenance history as a Home Assistant administrator"
    unavailable = MAINTENANCE_HISTORY_UNAVAILABLE
    anchor = "#maintenance-history"
    notification = "maintenance_history"
    titles = ("Verisure maintenance history", "Historial de mantenimiento de Verisure")
    labels = ("Open maintenance history in My Verisure", "Abrir el historial de mantenimiento en My Verisure")

    @staticmethod
    def supported(coordinator: MyVerisureDataUpdateCoordinator) -> bool:
        return coordinator.maintenance_history_scope() is not None
