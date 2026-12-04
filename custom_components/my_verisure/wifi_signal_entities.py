"""Open the same Wi-Fi signal measurement from the installation device."""

from .coordinator import MyVerisureDataUpdateCoordinator
from .core.application.wifi_signal import WIFI_SIGNAL_UNAVAILABLE
from .private_installation_entities import PrivateInstallationLinkButton


class WifiSignalButton(PrivateInstallationLinkButton):
    _attr_translation_key = "open_verisure_wifi_signal"
    unauthenticated = "Open Wi-Fi signal as a Home Assistant administrator"
    unavailable = WIFI_SIGNAL_UNAVAILABLE
    anchor = "#wifi-signal"
    notification = "wifi_signal"
    titles = ("Verisure panel Wi-Fi signal", "Señal Wi-Fi del panel Verisure")
    labels = ("Open Wi-Fi signal in My Verisure", "Abrir señal Wi-Fi en My Verisure")

    @staticmethod
    def supported(coordinator: MyVerisureDataUpdateCoordinator) -> bool:
        return coordinator.wifi_signal_scope() is not None
