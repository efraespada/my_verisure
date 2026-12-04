"""Start the Home Assistant repair for one configured Verisure login."""

from __future__ import annotations

from homeassistant.auth.models import User
from homeassistant.components.button import ButtonEntity
from homeassistant.config_entries import SOURCE_RECONFIGURE, ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError

from .core.const import CONF_INSTALLATION_ID, CONF_USER, DOMAIN
from .device import get_device_info


@callback
def credential_recovery_available(entry: ConfigEntry | None) -> bool:
    return bool(entry is not None and entry.domain == DOMAIN and not entry.disabled_by
                and all(isinstance(value, str) and value.strip()
                        for value in (entry.data.get(CONF_USER), entry.data.get(CONF_INSTALLATION_ID))))


@callback
def start_credential_recovery(hass: HomeAssistant, entry: ConfigEntry | None, user: User | None) -> None:
    if user is None or not user.is_active or not user.is_admin or entry is None or not credential_recovery_available(entry):
        raise HomeAssistantError("Verisure credential recovery is unavailable")
    if any(entry.async_get_active_flows(hass, {SOURCE_RECONFIGURE})):
        raise HomeAssistantError("Close the installation configuration before opening credential recovery")
    entry.async_start_reauth(hass)


class CredentialRecoveryButton(ButtonEntity):
    _attr_has_entity_name = True
    _attr_translation_key = "open_credential_recovery"
    _attr_icon = "mdi:account-key-outline"
    _attr_entity_category = EntityCategory.CONFIG
    _attr_should_poll = False

    def __init__(self, entry: ConfigEntry) -> None:
        self._entry = entry
        self._attr_device_info = get_device_info(entry)
        self._attr_unique_id = f"{entry.entry_id}_{self.translation_key}"

    @property
    def available(self) -> bool:
        return credential_recovery_available(self._entry)

    async def async_press(self) -> None:
        context = self._context
        if context is None or context.user_id is None or context.parent_id is not None:
            raise HomeAssistantError("Open Verisure credential recovery as a Home Assistant administrator")
        user = await self.hass.auth.async_get_user(context.user_id)
        start_credential_recovery(self.hass, self.hass.config_entries.async_get_entry(self._entry.entry_id), user)
