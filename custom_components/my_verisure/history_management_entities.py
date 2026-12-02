"""Installation read buttons expose receipts/counts, never private history text.

Generated with ha-integration@aurora-smart-home v1.1.0
https://github.com/tonylofgren/aurora-smart-home
"""

from __future__ import annotations

from typing import Any

from homeassistant.components.button import ButtonEntity
from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .coordinator import MyVerisureDataUpdateCoordinator
from .core.application.management import ManagementAction as A
from .core.application.management_view import management_view
from .core.const import CONF_MANAGEMENT_ENABLED, DOMAIN
from .device import get_device_info

_ACTIONS = {"activity": A.LIST_ACTIVITY, "inbox_ALARM": A.LIST_INBOX, "inbox_EVENT": A.LIST_INBOX, "counts": A.GET_INBOX_COUNTS}


def _view(entry: ConfigEntry, coordinator: MyVerisureDataUpdateCoordinator, *, discovery: bool = False) -> dict[str, Any]:
    panel, capabilities = coordinator._panel_capabilities_from_stored_data()
    return management_view(coordinator.data, entry_id=entry.entry_id, installation_id=coordinator.installation_id,
        panel=panel, capabilities=capabilities, enabled=True if discovery else entry.options.get(CONF_MANAGEMENT_ENABLED), fresh=coordinator.last_update_success)


@callback
def async_discover_history_reads(hass: HomeAssistant, entry: ConfigEntry, add: AddEntitiesCallback) -> None:
    """Use cached positive grants, preserving the existing installation device."""
    coordinator: MyVerisureDataUpdateCoordinator = entry.runtime_data
    known: set[str] = set()

    @callback
    def reconcile() -> None:
        view = _view(entry, coordinator, discovery=True)
        sources = [source for source, action in _ACTIONS.items() if action.value in view["actions"] and source not in known]
        known.update(sources)
        if sources:
            add([HistoryReadButton(coordinator, entry, source) for source in sources])

    reconcile()
    entry.async_on_unload(coordinator.async_add_listener(reconcile))


class HistoryReadButton(CoordinatorEntity[MyVerisureDataUpdateCoordinator], ButtonEntity):
    """The initiating context reaches the same administrator response service."""

    _attr_has_entity_name = True
    _attr_entity_category = EntityCategory.CONFIG
    _attr_should_poll = False

    def __init__(self, coordinator: MyVerisureDataUpdateCoordinator, entry: ConfigEntry, source: str) -> None:
        super().__init__(coordinator)
        self._entry, self.source, self._busy = entry, source, False
        key = "history_read_" + source.lower()
        self._attr_translation_key = key
        self._attr_unique_id = f"{entry.entry_id}_{key}"
        self._attr_device_info = get_device_info(entry)

    @property
    def available(self) -> bool:
        device = dr.async_get(self.hass).async_get_device_by_identifier((DOMAIN, self._entry.entry_id), self._entry.entry_id)
        view = _view(self._entry, self.coordinator)
        return bool(
            not self._busy and not getattr(self.coordinator, "_closing", False)
            and self._entry.domain == DOMAIN and self._entry.state is ConfigEntryState.LOADED
            and getattr(self._entry, "runtime_data", None) is self.coordinator
            and self._entry.data.get("installation_id") == self.coordinator.installation_id
            and device is not None and not device.disabled and _ACTIONS[self.source].value in view["actions"]
        )

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        observation = self.coordinator.management_history().get("sources", {}).get(self.source, {})
        result = {key: observation[key] for key in ("state", "observed_at") if key in observation}
        if self.source == "counts":
            value = observation.get("value") if observation.get("state") == "confirmed" else None
            result["reported_unread"] = value.get("reported_unread") if isinstance(value, dict) else None
        return result

    async def async_press(self) -> None:
        if not self.available:
            raise HomeAssistantError("This Verisure history read is unavailable")
        self._busy = True
        values = {"category": self.source.split("_")[1]} if self.source.startswith("inbox_") else {}
        try:
            response = await self.hass.services.async_call(DOMAIN, _ACTIONS[self.source].value,
                {"config_entry_id": self._entry.entry_id, **values}, blocking=True, context=self._context, return_response=True)
            if isinstance(response, dict) and response.get("outcome") == "intervention_required":
                raise HomeAssistantError("Manual verification is required for this Verisure read", translation_domain=DOMAIN, translation_key="history_intervention_required")
        finally:
            self._busy = False
            if self.entity_id is not None:
                self.async_write_ha_state()
