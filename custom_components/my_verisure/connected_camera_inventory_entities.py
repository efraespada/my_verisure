"""Native link to the private camera inventory for this installation."""

from .coordinator import MyVerisureDataUpdateCoordinator
from .core.application.connected_camera_inventory import CAMERA_INVENTORY_UNAVAILABLE
from .private_installation_entities import PrivateInstallationLinkButton


class ConnectedCameraInventoryButton(PrivateInstallationLinkButton):
    _attr_translation_key = "open_connected_camera_inventory"
    unauthenticated = "Open the Verisure camera inventory as a Home Assistant administrator"
    unavailable = CAMERA_INVENTORY_UNAVAILABLE
    anchor = "#connected-camera-inventory"
    notification = "connected_camera_inventory"
    titles = ("Verisure camera inventory", "Inventario de cámaras Verisure")
    labels = ("Open camera inventory in My Verisure", "Abrir el inventario de cámaras en My Verisure")

    @staticmethod
    def supported(coordinator: MyVerisureDataUpdateCoordinator) -> bool:
        return coordinator.camera_inventory_scope() is not None
