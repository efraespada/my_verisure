"""Discover native links to the same private administrator views as the panel."""

from typing import ClassVar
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
from .core.const import DOMAIN
from .device import get_device_info


class PrivateInstallationLinkButton(CoordinatorEntity[MyVerisureDataUpdateCoordinator], ButtonEntity):
    _attr_entity_category = EntityCategory.CONFIG
    _attr_has_entity_name = True
    _attr_should_poll = False

    unauthenticated: ClassVar[str]
    unavailable: ClassVar[str]
    anchor: ClassVar[str]
    notification: ClassVar[str]
    titles: ClassVar[tuple[str, str]]
    labels: ClassVar[tuple[str, str]]

    def __init__(self, coordinator: MyVerisureDataUpdateCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator)
        self._entry = entry
        self._attr_device_info = get_device_info(entry)
        self._attr_unique_id = f"{entry.entry_id}_{self.translation_key}"

    @staticmethod
    def supported(coordinator: MyVerisureDataUpdateCoordinator) -> bool:
        raise NotImplementedError  # pragma: no cover

    @property
    def available(self) -> bool:
        return self.supported(self.coordinator)

    def link_anchor(self) -> str:
        return self.anchor

    async def async_press(self) -> None:
        context = self._context
        if context is None or context.user_id is None or context.parent_id is not None:
            raise HomeAssistantError(self.unauthenticated)
        user = await self.hass.auth.async_get_user(context.user_id)
        if user is None or not user.is_active or not user.is_admin or not self.available:
            raise HomeAssistantError(self.unavailable)
        path = "/my-verisure?" + urlencode({"config_entry_id": self._entry.entry_id}) + self.link_anchor()
        language = 1 if self.hass.config.language.split("-")[0] == "es" else 0
        async_create(self.hass, f"[{self.labels[language]}]({path})", title=self.titles[language],
                     notification_id=f"{DOMAIN}_{self.notification}_{self._entry.entry_id}")


@callback
def async_discover_private_installation_link(
    entry: ConfigEntry, add: AddEntitiesCallback, factory: type[PrivateInstallationLinkButton],
) -> None:
    coordinator = entry.runtime_data
    if not isinstance(coordinator, MyVerisureDataUpdateCoordinator):
        return
    added = False

    @callback
    def reconcile() -> None:
        nonlocal added
        if not added and factory.supported(coordinator):
            added = True
            add([factory(coordinator, entry)])

    reconcile()
    entry.async_on_unload(entry.async_on_state_change(reconcile))
    entry.async_on_unload(coordinator.async_add_listener(reconcile))
