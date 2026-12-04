"""Installation history buttons expose receipts or link to a private view.

Generated with ha-integration@aurora-smart-home v1.1.0
https://github.com/tonylofgren/aurora-smart-home
"""

from __future__ import annotations

from typing import Any
from urllib.parse import urlencode

from homeassistant.components.button import ButtonEntity
from homeassistant.components.persistent_notification import async_create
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
_ACTIVITY_REVIEW = "activity_review"
_INBOX_REVIEW = "inbox_review"
_INCIDENTS = "incidents"
_PRIVATE_LINKS = {
    _ACTIVITY_REVIEW: ("Verisure activity", "Actividad de Verisure", "Open private activity", "Abrir la actividad privada"),
    _INBOX_REVIEW: ("Inbox read state", "Estado de lectura del buzón", "Open the private inbox", "Abrir el buzón privado"),
    _INCIDENTS: ("Verisure incident history", "Historial de incidencias de Verisure", "Open incident history", "Abrir historial de incidencias"),
}


def _view(entry: ConfigEntry, coordinator: MyVerisureDataUpdateCoordinator, *, discovery: bool = False) -> dict[str, Any]:
    panel, capabilities = coordinator._panel_capabilities_from_stored_data()
    return management_view(coordinator.data, entry_id=entry.entry_id, installation_id=coordinator.installation_id,
        panel=panel, capabilities=capabilities, enabled=True if discovery else entry.options.get(CONF_MANAGEMENT_ENABLED), fresh=coordinator.last_update_success)


def inbox_installation_available(coordinator: MyVerisureDataUpdateCoordinator) -> bool:
    entry = coordinator.config_entry
    device = dr.async_get(coordinator.hass).async_get_device_by_identifier((DOMAIN, entry.entry_id), entry.entry_id)
    return bool(device is not None and not device.disabled and coordinator.inbox_review_available())


@callback
def async_discover_history_reads(hass: HomeAssistant, entry: ConfigEntry, add: AddEntitiesCallback) -> None:
    """Use cached positive grants, preserving the existing installation device."""
    coordinator: MyVerisureDataUpdateCoordinator = entry.runtime_data
    known: set[str] = set()

    @callback
    def reconcile() -> None:
        view = _view(entry, coordinator, discovery=True)
        sources = [source for source, action in _ACTIONS.items() if action.value in view["actions"] and source not in known]
        if A.LIST_ACTIVITY.value in view["actions"] and _ACTIVITY_REVIEW not in known:
            sources.append(_ACTIVITY_REVIEW)
        if A.LIST_INBOX.value in view["actions"] and _INBOX_REVIEW not in known:
            sources.append(_INBOX_REVIEW)
        if (_INCIDENTS not in known and isinstance(coordinator, MyVerisureDataUpdateCoordinator)
                and coordinator.incident_history_scope() is not None):
            sources.append(_INCIDENTS)
        known.update(sources)
        if sources:
            add([HistoryReadButton(coordinator, entry, source) for source in sources])

    reconcile()
    entry.async_on_unload(coordinator.async_add_listener(reconcile))
    entry.async_on_unload(entry.async_on_state_change(reconcile))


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
        if self.source == _INBOX_REVIEW:
            return inbox_installation_available(self.coordinator)
        if self.source == _INCIDENTS:
            return self.coordinator.incident_history_scope() is not None
        device = dr.async_get(self.hass).async_get_device_by_identifier((DOMAIN, self._entry.entry_id), self._entry.entry_id)
        view = _view(self._entry, self.coordinator)
        action = A.LIST_ACTIVITY if self.source == _ACTIVITY_REVIEW else _ACTIONS[self.source]
        return bool(
            not self._busy and not getattr(self.coordinator, "_closing", False)
            and self._entry.domain == DOMAIN and self._entry.state is ConfigEntryState.LOADED
            and getattr(self._entry, "runtime_data", None) is self.coordinator
            and self._entry.data.get("installation_id") == self.coordinator.installation_id
            and device is not None and not device.disabled and action.value in view["actions"]
        )

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        if self.source in _PRIVATE_LINKS:
            return {}
        observation = self.coordinator.management_history().get("sources", {}).get(self.source, {})
        result = {key: observation[key] for key in ("state", "observed_at") if key in observation}
        if self.source == "counts":
            value = observation.get("value") if observation.get("state") == "confirmed" else None
            result["reported_unread"] = value.get("reported_unread") if isinstance(value, dict) else None
        return result

    async def async_press(self) -> None:
        if not self.available:
            raise HomeAssistantError("This Verisure history read is unavailable")
        if self.source in _PRIVATE_LINKS:
            await self._open_private_history()
            return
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

    async def _open_private_history(self) -> None:
        context = self._context
        if context is None or context.user_id is None or context.parent_id is not None:
            raise HomeAssistantError("Open private history as a Home Assistant administrator")
        user = await self.hass.auth.async_get_user(context.user_id)
        if user is None or not user.is_active or not user.is_admin or not self.available:
            raise HomeAssistantError("The private history is unavailable")
        query = {"config_entry_id": self._entry.entry_id}
        if self.source == _INBOX_REVIEW:
            query["inbox"] = "1"
            anchor, notification = "", "inbox"
        elif self.source == _ACTIVITY_REVIEW:
            anchor, notification = "#inbox-history", "activity"
        else:
            anchor, notification = "#incident-history", "incidents"
        path = "/my-verisure?" + urlencode(query) + anchor
        spanish = self.hass.config.language.split("-")[0] == "es"
        title_en, title_es, text_en, text_es = _PRIVATE_LINKS[self.source]
        title, text = (title_es, text_es) if spanish else (title_en, text_en)
        async_create(self.hass, f"[{text}]({path})", title=title, notification_id=f"{DOMAIN}_{notification}_{self._entry.entry_id}")
