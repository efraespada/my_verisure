"""Open private Comfort from the native installation device."""

from .coordinator import MyVerisureDataUpdateCoordinator
from .core.application.comfort_observation import COMFORT_UNAVAILABLE
from .private_installation_entities import PrivateInstallationLinkButton


class ComfortButton(PrivateInstallationLinkButton):
    _attr_translation_key = "open_comfort"
    unauthenticated = "Open Verisure Comfort as a Home Assistant administrator"
    unavailable = COMFORT_UNAVAILABLE
    anchor = "#comfort"
    notification = "comfort"
    titles = ("Verisure Comfort and weather", "Confort y clima de Verisure")
    labels = ("Open Comfort and weather in My Verisure", "Abrir Confort y clima en My Verisure")

    @staticmethod
    def supported(coordinator: MyVerisureDataUpdateCoordinator) -> bool:
        return coordinator.comfort_scope() is not None
