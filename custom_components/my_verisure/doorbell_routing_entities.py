"""Open the installation doorbell result from compatible key readers."""

from .coordinator import MyVerisureDataUpdateCoordinator
from .core.application.doorbell_routing import DOORBELL_UNAVAILABLE
from .private_installation_entities import PrivateInstallationDeviceLinkButton


class DoorbellRoutingButton(PrivateInstallationDeviceLinkButton):
    _attr_translation_key = "open_doorbell_routing"
    _attr_icon = "mdi:doorbell"
    unauthenticated = "Open the Verisure doorbell destinations as a Home Assistant administrator"
    unavailable = DOORBELL_UNAVAILABLE
    anchor = "#doorbell-routing"
    notification = "doorbell_routing"
    titles = ("Verisure doorbell destinations", "Destinos del timbre Verisure")
    labels = ("Open doorbell destinations in My Verisure", "Abrir los destinos del timbre en My Verisure")

    @staticmethod
    def references(coordinator: MyVerisureDataUpdateCoordinator) -> tuple[str, ...]:
        scope = coordinator.doorbell_scope()
        return scope.readers if scope is not None else ()
