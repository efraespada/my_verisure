"""Installation routine controls; schedule definitions stay in the admin catalog.

Generated with ha-integration@aurora-smart-home v1.1.0
https://github.com/tonylofgren/aurora-smart-home
"""

from __future__ import annotations

from typing import Any, ClassVar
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


def _view(entry: ConfigEntry, coordinator: MyVerisureDataUpdateCoordinator, *, discovery: bool = False) -> dict[str, Any]:
    panel, capabilities = coordinator._panel_capabilities_from_stored_data()
    return management_view(coordinator.data, entry_id=entry.entry_id, installation_id=coordinator.installation_id,
        panel=panel, capabilities=capabilities, enabled=True if discovery else entry.options.get(CONF_MANAGEMENT_ENABLED), fresh=coordinator.last_update_success)


@callback
def async_discover_routine_controls(hass: HomeAssistant, entry: ConfigEntry, add: AddEntitiesCallback, factory: type[RoutineManagementEntity]) -> None:
    """Use cached entitlements; discovery never creates observations or queries."""
    coordinator: MyVerisureDataUpdateCoordinator = entry.runtime_data
    known: set[str] = set()

    @callback
    def reconcile() -> None:
        view = _view(entry, coordinator, discovery=True)
        targets = factory.sources(view)
        entities = []
        for source in targets:
            if source not in known:
                known.add(source)
                entities.append(factory(coordinator, entry, source))
        if entities:
            add(entities)

    reconcile()
    entry.async_on_unload(coordinator.async_add_listener(reconcile))


class RoutineManagementEntity(CoordinatorEntity[MyVerisureDataUpdateCoordinator]):
    """Keep the initiating context and the exact displayed preference baseline."""

    read_control: ClassVar[bool] = False
    control_key: ClassVar[str] = "routine_notifications"
    _attr_has_entity_name = True
    _attr_entity_category = EntityCategory.CONFIG
    _attr_should_poll = False

    def __init__(self, coordinator: MyVerisureDataUpdateCoordinator, entry: ConfigEntry, source: str) -> None:
        super().__init__(coordinator)
        self._entry, self.source, self._busy = entry, source, False
        key = f"routine_read_{source}" if self.read_control else self.control_key
        self._attr_translation_key = key
        self._attr_unique_id = f"{entry.entry_id}_{key}"
        self._attr_device_info = get_device_info(entry)

    @property
    def action(self) -> A:
        return A.LIST_ROUTINES if self.read_control else A.SET_ROUTINE_NOTIFICATIONS

    @classmethod
    def sources(cls, view: dict[str, Any]) -> list[str]:
        if cls.read_control:
            return view["routine_sources"]
        return ["legacy"] if A.SET_ROUTINE_NOTIFICATIONS.value in view["actions"] else []

    def observation(self) -> dict[str, Any]:
        view = self.coordinator.management_routines()
        return view.get("sources", {}).get(self.source, {}) if self.read_control else view.get("notification_preference", {})

    def _target(self) -> dr.DeviceEntry | None:
        device = dr.async_get(self.hass).async_get_device_by_identifier((DOMAIN, self._entry.entry_id), self._entry.entry_id)
        return device if device is not None and not device.disabled else None

    def _entry_available(self, view: dict[str, Any]) -> bool:
        return bool(
            not self._busy and not getattr(self.coordinator, "_closing", False)
            and self._entry.domain == DOMAIN and self._entry.state is ConfigEntryState.LOADED
            and getattr(self._entry, "runtime_data", None) is self.coordinator
            and self._entry.data.get("installation_id") == self.coordinator.installation_id
            and self.action.value in view["actions"] and self._target() is not None
        )

    @property
    def available(self) -> bool:
        view = _view(self._entry, self.coordinator)
        observation = self.observation()
        return self._entry_available(view) and (
            self.source in view["routine_sources"] if self.read_control
            else observation.get("state") == "confirmed" and type(observation.get("value")) is bool
        )

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        observation = self.observation()
        return {key: observation[key] for key in ("state", "observed_at") if key in observation} if self.read_control else {"observation": observation}

    async def execute(self, values: dict[str, Any]) -> None:
        if not self.available:
            raise HomeAssistantError("This Verisure routine control is unavailable")
        self._busy = True
        try:
            response = await self.hass.services.async_call(DOMAIN, self.action.value,
                {"config_entry_id": self._entry.entry_id, **values}, blocking=True, context=self._context, return_response=True)
            if isinstance(response, dict) and response.get("outcome") == "intervention_required":
                raise HomeAssistantError("Manual verification is required for this Verisure change", translation_domain=DOMAIN, translation_key="routine_intervention_required")
        finally:
            self._busy = False
            if self.entity_id is not None:
                self.async_write_ha_state()


class RoutineEditorButton(RoutineManagementEntity, ButtonEntity):
    """Link an installation device to the authorized routine editor."""

    editor_action: ClassVar[A]
    editor_source: ClassVar[str]
    anchor: ClassVar[str]
    labels: ClassVar[tuple[str, str]]
    notification_key: ClassVar[str]

    @property
    def action(self) -> A:
        return self.editor_action

    @classmethod
    def sources(cls, view: dict[str, Any]) -> list[str]:
        return [cls.editor_source] if cls.editor_action.value in view["actions"] else []

    @property
    def available(self) -> bool:
        return self._entry_available(_view(self._entry, self.coordinator))

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {}

    async def async_press(self) -> None:
        context = self._context
        if context is None or context.user_id is None or context.parent_id is not None:
            raise HomeAssistantError("Open routine management as a Home Assistant administrator")
        user = await self.hass.auth.async_get_user(context.user_id)
        if user is None or not user.is_active or not user.is_admin or not self.available:
            raise HomeAssistantError("Verisure routine management is unavailable")
        path = "/my-verisure?" + urlencode({"config_entry_id": self._entry.entry_id}) + self.anchor
        spanish = self.hass.config.language.split("-")[0] == "es"
        label = self.labels[0] if spanish else self.labels[1]
        async_create(self.hass, f"[{label}]({path})", title=label, notification_id=f"{DOMAIN}_{self.notification_key}_{self._entry.entry_id}")


class ConectameEditorButton(RoutineEditorButton):
    control_key = "open_conectame_editor"
    editor_action = A.SET_REMINDER_ACTIVE
    editor_source = "protect_me"
    anchor = "#conectame-reminders"
    labels = ("Gestionar avisos de Conéctame", "Manage Conéctame reminders")
    notification_key = "conectame"


class SmartRoutineEditorButton(RoutineEditorButton):
    control_key = "open_smart_routine_editor"
    editor_action = A.ACTIVATE_SMART_ROUTINE
    editor_source = "smart"
    anchor = "#routine-smart"
    labels = ("Revisar Smart Routines", "Review Smart Routines")
    notification_key = "smart_routines"


class LegacyProgramEditorButton(RoutineEditorButton):
    control_key = "open_legacy_program_editor"
    editor_action = A.SET_PROGRAM_ACTIVE
    editor_source = "legacy"
    anchor = "#routine-legacy"
    labels = ("Gestionar programas semanales", "Manage weekly programs")
    notification_key = "legacy_programs"
