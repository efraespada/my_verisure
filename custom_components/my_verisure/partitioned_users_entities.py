"""Open the private partitioned user view from the installation device."""

from .coordinator import MyVerisureDataUpdateCoordinator
from .core.application.partitioned_installation_users import PARTITIONED_USERS_UNAVAILABLE
from .private_installation_entities import PrivateInstallationLinkButton


class PartitionedUsersButton(PrivateInstallationLinkButton):
    _attr_translation_key = "open_partitioned_installation_users"
    unauthenticated = "Open Verisure installation users as a Home Assistant administrator"
    unavailable = PARTITIONED_USERS_UNAVAILABLE
    anchor = "#installation-users"
    notification = "partitioned_users"
    titles = ("Verisure installation users", "Usuarios de la instalación Verisure")
    labels = ("Open installation users in My Verisure", "Abrir usuarios de la instalación en My Verisure")

    @staticmethod
    def supported(coordinator: MyVerisureDataUpdateCoordinator) -> bool:
        return coordinator.partitioned_users_scope() is not None
