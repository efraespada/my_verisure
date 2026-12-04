"""Open the administrator's reported panel power view from the installation."""

from .coordinator import MyVerisureDataUpdateCoordinator
from .core.application.panel_power import POWER_UNAVAILABLE
from .private_installation_entities import PrivateInstallationLinkButton


class PanelPowerButton(PrivateInstallationLinkButton):
    _attr_translation_key = "open_panel_power"
    unavailable = POWER_UNAVAILABLE
    unauthenticated = "Open the Verisure panel power status as a Home Assistant administrator"
    anchor = "#panel-power"
    notification = "panel_power"
    titles = ("Verisure panel power", "Alimentación del panel Verisure")
    labels = ("Open panel power in My Verisure", "Abrir alimentación del panel en My Verisure")

    @staticmethod
    def supported(coordinator: MyVerisureDataUpdateCoordinator) -> bool:
        return bool(coordinator.management_panel_power())
