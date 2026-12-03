"""Native entry point for the private secondary-account view."""

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import callback
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .coordinator import MyVerisureDataUpdateCoordinator
from .core.application.legacy_installation_users import LEGACY_USERS_UNAVAILABLE
from .private_installation_entities import PrivateInstallationLinkButton, async_discover_private_installation_link


class LegacyUsersButton(PrivateInstallationLinkButton):
    _attr_translation_key = "open_legacy_installation_users"
    unauthenticated = "Open secondary accounts as a Home Assistant administrator"
    unavailable = LEGACY_USERS_UNAVAILABLE
    anchor = "#secondary-accounts"
    notification = "legacy_users"
    titles = ("Verisure secondary accounts", "Cuentas secundarias de Verisure")
    labels = ("Open secondary accounts in My Verisure", "Abrir cuentas secundarias en My Verisure")

    @staticmethod
    def supported(coordinator: MyVerisureDataUpdateCoordinator) -> bool:
        return coordinator.legacy_users_scope() is not None


@callback
def async_discover_legacy_users(entry: ConfigEntry, add: AddEntitiesCallback) -> None:
    async_discover_private_installation_link(entry, add, LegacyUsersButton)
