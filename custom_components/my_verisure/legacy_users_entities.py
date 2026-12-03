"""Native entry point for the private secondary-account view."""

from urllib.parse import urlencode

from homeassistant.components.button import ButtonEntity
from homeassistant.components.persistent_notification import async_create
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .coordinator import MyVerisureDataUpdateCoordinator
from .core.application.legacy_installation_users import LEGACY_USERS_UNAVAILABLE
from .core.const import DOMAIN
from .device import get_device_info


class LegacyUsersButton(CoordinatorEntity[MyVerisureDataUpdateCoordinator], ButtonEntity):
    _attr_translation_key = "open_legacy_installation_users"
    _attr_entity_category = EntityCategory.CONFIG
    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, coordinator: MyVerisureDataUpdateCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator)
        self._entry = entry
        self._attr_device_info = get_device_info(entry)
        self._attr_unique_id = f"{entry.entry_id}_{self.translation_key}"

    @property
    def available(self) -> bool:
        return self.coordinator.legacy_users_scope() is not None

    async def async_press(self) -> None:
        context = self._context
        if context is None or context.user_id is None or context.parent_id is not None:
            raise HomeAssistantError("Open secondary accounts as a Home Assistant administrator")
        user = await self.hass.auth.async_get_user(context.user_id)
        if user is None or not user.is_active or not user.is_admin or not self.available:
            raise HomeAssistantError(LEGACY_USERS_UNAVAILABLE)
        path = "/my-verisure?" + urlencode({"config_entry_id": self._entry.entry_id}) + "#secondary-accounts"
        spanish = self.hass.config.language.split("-")[0] == "es"
        title = "Cuentas secundarias de Verisure" if spanish else "Verisure secondary accounts"
        text = "Abrir cuentas secundarias en My Verisure" if spanish else "Open secondary accounts in My Verisure"
        async_create(self.hass, f"[{text}]({path})", title=title, notification_id=f"{DOMAIN}_legacy_users_{self._entry.entry_id}")


@callback
def async_discover_legacy_users(entry: ConfigEntry, add: AddEntitiesCallback) -> None:
    coordinator = entry.runtime_data
    if not isinstance(coordinator, MyVerisureDataUpdateCoordinator):
        return
    added = False

    @callback
    def reconcile() -> None:
        nonlocal added
        if not added and coordinator.legacy_users_scope() is not None:
            added = True
            add([LegacyUsersButton(coordinator, entry)])

    reconcile()
    entry.async_on_unload(coordinator.async_add_listener(reconcile))
