"""Register local key cards and bind private forms to their device IDs.

Generated with ha-integration@aurora-smart-home v1.1.0
https://github.com/tonylofgren/aurora-smart-home
"""

from __future__ import annotations

from collections.abc import Callable
import re
from typing import Any, Literal
from urllib.parse import urlencode

from homeassistant.components.button import ButtonEntity
from homeassistant.components.persistent_notification import async_create
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.dispatcher import async_dispatcher_connect, async_dispatcher_send
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .coordinator import MyVerisureDataUpdateCoordinator
from .core.application.management import ManagementAction, ManagementError
from .core.application.management_links import management_panel_link
from .core.const import DOMAIN

_IDENTITY = re.compile(r"[a-f0-9]{64}")
_DEVICE_ID = re.compile(r"[a-f0-9]{32}")
KeyAction = Literal["name", "activation", "assignment", "activity", "tracking"]


def _parent_identifier(entry: ConfigEntry) -> tuple[str, str]:
    return DOMAIN, f"keyring:{entry.entry_id}"


def _signal(entry: ConfigEntry) -> str:
    return f"{DOMAIN}_keyring_{entry.entry_id}"


@callback
def key_device_identity(hass: HomeAssistant, entry: ConfigEntry, device_id: object) -> str | None:
    """Resolve only an enabled child of this entry's Keyring."""
    if not isinstance(device_id, str) or _DEVICE_ID.fullmatch(device_id) is None:
        return None
    registry = dr.async_get(hass)
    parent = registry.async_get_device_by_identifier(_parent_identifier(entry), entry.entry_id)
    device = registry.async_get(device_id)
    if (parent is None or parent.disabled or not isinstance(device, dr.ChildDeviceEntry)
            or device.parent_device_id != parent.id or device.config_entry_id != entry.entry_id or device.disabled):
        return None
    identities = [
        identity for domain, identity in device.identifiers
        if domain == DOMAIN and _IDENTITY.fullmatch(identity) is not None
    ]
    return identities[0] if len(identities) == 1 else None


def key_device_panel_path(entry_id: str, device_id: str) -> str:
    """Link contains only HA registry identifiers and performs no action on load."""
    return "/my-verisure?" + urlencode({"config_entry_id": entry_id, "key_device_id": device_id})


async def async_read_keyring(coordinator: MyVerisureDataUpdateCoordinator) -> list[dict[str, Any]]:
    result = await coordinator.async_manage_installation(ManagementAction.LIST_KEYRING, frozenset(), {})
    return result["items"]


async def async_sync_keyring(coordinator: MyVerisureDataUpdateCoordinator, guard: Callable[[], None]) -> dict[str, Any]:
    """Refresh once and project private observations to the initiating administrator."""
    guard()
    items = await async_read_keyring(coordinator)
    guard()
    allow_rename = coordinator.keyring_form_context().supports(ManagementAction.RENAME_KEY, None)
    try:
        coordinator.key_tracking_context()
    except ManagementError:
        allow_tracking = False
    else:
        allow_tracking = True
    hass, entry = coordinator.hass, coordinator.config_entry
    registry = dr.async_get(hass)
    parent = registry.async_get_or_create(
        config_entry_id=entry.entry_id,
        identifiers={_parent_identifier(entry)},
        translation_key="keyring",
        manufacturer="Verisure",
        entry_type=dr.DeviceEntryType.SERVICE,
        configuration_url=management_panel_link(entry.entry_id),
    )
    rows = []
    rename_devices = set()
    activation_devices = set()
    assignment_devices = set()
    activity_devices = set()
    tracking_devices = set()
    for item in items:
        identity = item["identity"]
        child_id = None
        if isinstance(identity, str) and _IDENTITY.fullmatch(identity) is not None and not parent.disabled:
            child = registry.async_get_or_create_child(
                config_entry_id=entry.entry_id,
                identifiers={(DOMAIN, identity)},
                parent_device_id=parent.id,
                translation_key="keyring_item",
                translation_placeholders={"reference": identity[:8]},
            )
            if not child.disabled:
                child_id = child.id
        can_rename = False
        if allow_rename and child_id is not None and item["edit_ref"] is not None:
            can_rename = True
            rename_devices.add(child_id)
        can_track = allow_tracking and child_id is not None and item["tracking_candidate"] is True
        rows.append({"device_id": child_id, "alias": item["alias"], "kind": item["kind"],
                     "active": item["active"], "can_rename": can_rename,
                     "can_change_activation": child_id is not None and item["can_change_activation"] is True,
                     "can_assign": child_id is not None and item["can_assign"] is True,
                     "can_read_activity": child_id is not None and item["can_read_activity"] is True,
                     "tracking": item["tracking"], "can_change_tracking": can_track})
        if child_id is not None and item["can_change_activation"] is True:
            activation_devices.add(child_id)
        if child_id is not None and item["can_assign"] is True:
            assignment_devices.add(child_id)
        if child_id is not None and item["can_read_activity"] is True:
            activity_devices.add(child_id)
        if child_id is not None and can_track:
            tracking_devices.add(child_id)
    coordinator.publish_key_edit_devices(frozenset(activation_devices), frozenset(assignment_devices),
                                         frozenset(activity_devices), frozenset(tracking_devices), rename=frozenset(rename_devices))
    async_dispatcher_send(hass, _signal(entry))
    return {"entry_id": entry.entry_id, "keyring_id": parent.id, "items": rows}


@callback
def key_rename_device_allowed(coordinator: MyVerisureDataUpdateCoordinator, device_id: object) -> bool:
    return (coordinator.key_rename_device_available(device_id)
            and key_device_identity(coordinator.hass, coordinator.config_entry, device_id) is not None)


@callback
def key_activation_device_allowed(coordinator: MyVerisureDataUpdateCoordinator, device_id: object) -> bool:
    return (coordinator.key_activation_device_available(device_id)
            and key_device_identity(coordinator.hass, coordinator.config_entry, device_id) is not None)


@callback
def key_assignment_device_allowed(coordinator: MyVerisureDataUpdateCoordinator, device_id: object) -> bool:
    return (coordinator.key_assignment_device_available(device_id)
            and key_device_identity(coordinator.hass, coordinator.config_entry, device_id) is not None)


@callback
def key_activity_device_allowed(coordinator: MyVerisureDataUpdateCoordinator, device_id: object) -> bool:
    return (coordinator.key_activity_device_available(device_id)
            and key_device_identity(coordinator.hass, coordinator.config_entry, device_id) is not None)


@callback
def key_tracking_device_allowed(coordinator: MyVerisureDataUpdateCoordinator, device_id: object) -> bool:
    return (coordinator.key_tracking_device_available(device_id)
            and key_device_identity(coordinator.hass, coordinator.config_entry, device_id) is not None)


async def async_key_rename_options(
    coordinator: MyVerisureDataUpdateCoordinator, device_id: object,
) -> dict[str, str]:
    hass, entry = coordinator.hass, coordinator.config_entry
    if not coordinator.management_action_available(ManagementAction.RENAME_KEY):
        return {}
    identity = key_device_identity(hass, entry, device_id)
    if identity is None:
        return {}
    items = await async_read_keyring(coordinator)
    if key_device_identity(hass, entry, device_id) != identity:
        return {}
    matches = [item for item in items if item["identity"] == identity and item["edit_ref"] is not None]
    if len(matches) != 1:
        return {}
    item = matches[0]
    return {item["edit_ref"]: item["alias"] or identity[:8]}


class KeyringActionButton(CoordinatorEntity[MyVerisureDataUpdateCoordinator], ButtonEntity):
    """Child cards offer the shared private form through a local navigation link."""

    _attr_has_entity_name = True
    _attr_entity_category = EntityCategory.CONFIG
    _labels = {
        "name": ("Name in Verisure", "Nombre en Verisure", "mdi:tag-edit-outline"),
        "activation": ("Activation in Verisure", "Activación en Verisure", "mdi:key-change"),
        "assignment": ("Assign key in Verisure", "Asignar llave en Verisure", "mdi:account-key-outline"),
        "activity": ("Key activity in Verisure", "Actividad de la llave en Verisure", "mdi:history"),
        "tracking": ("Key tracking and alerts", "Seguimiento y avisos de la llave", "mdi:bell-cog-outline"),
    }

    def __init__(self, coordinator: MyVerisureDataUpdateCoordinator, device: dr.ChildDeviceEntry,
                 identity: str, *, action: KeyAction) -> None:
        super().__init__(coordinator)
        self._entry = coordinator.config_entry
        self._device_id = device.id
        self._action = action
        suffix = "verisure_" + action
        self._attr_translation_key = "key_" + suffix
        self._attr_icon = self._labels[action][2]
        self._attr_unique_id = f"{self._entry.entry_id}_{identity}_{suffix}"
        self._attr_device_info = dr.ChildDeviceInfo(identifiers=device.identifiers, parent_device_id=device.parent_device_id)

    @property
    def available(self) -> bool:
        if self._action == "activation":
            return key_activation_device_allowed(self.coordinator, self._device_id)
        if self._action == "assignment":
            return key_assignment_device_allowed(self.coordinator, self._device_id)
        if self._action == "activity":
            return key_activity_device_allowed(self.coordinator, self._device_id)
        if self._action == "tracking":
            return key_tracking_device_allowed(self.coordinator, self._device_id)
        return key_rename_device_allowed(self.coordinator, self._device_id)

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self.async_on_remove(async_dispatcher_connect(self.hass, _signal(self._entry), self.async_write_ha_state))

    async def async_press(self) -> None:
        context = self._context
        if context is None or context.user_id is None or context.parent_id is not None:
            raise HomeAssistantError("Open this private control as a Home Assistant administrator")
        user = await self.hass.auth.async_get_user(context.user_id)
        if user is None or not user.is_active or not user.is_admin or not self.available:
            raise HomeAssistantError("The private key control is unavailable")
        path = key_device_panel_path(self._entry.entry_id, self._device_id)
        spanish = self.hass.config.language.split("-")[0] == "es"
        title = self._labels[self._action][int(spanish)]
        if self._action == "activity":
            text = "Abrir la actividad de la llave" if spanish else "Open key activity"
        else:
            text = "Abrir el editor privado de la llave" if spanish else "Open the private key editor"
        async_create(self.hass, f"[{text}]({path})", title=title, notification_id=f"{DOMAIN}_keyring_{self._entry.entry_id}")


@callback
def async_discover_key_controls(hass: HomeAssistant, entry: ConfigEntry, add: AddEntitiesCallback) -> None:
    coordinator: MyVerisureDataUpdateCoordinator = entry.runtime_data
    registry = dr.async_get(hass)
    known: set[tuple[str, KeyAction]] = set()

    @callback
    def reconcile() -> None:
        parent = registry.async_get_device_by_identifier(_parent_identifier(entry), entry.entry_id)
        if parent is None:
            return
        buttons = []
        for device in dr.async_entries_for_parent_device(registry, parent.id):
            identity = key_device_identity(hass, entry, device.id)
            if identity is None:
                continue
            actions: tuple[tuple[KeyAction, bool], ...] = (
                ("name", coordinator.key_rename_device_available(device.id)), ("activation", coordinator.key_activation_device_available(device.id)),
                ("assignment", coordinator.key_assignment_device_available(device.id)),
                ("activity", coordinator.key_activity_device_available(device.id)),
                ("tracking", coordinator.key_tracking_device_available(device.id)),
            )
            for action, allowed in actions:
                pair = (device.id, action)
                if allowed and pair not in known:
                    known.add(pair)
                    buttons.append(KeyringActionButton(coordinator, device, identity, action=action))
        if buttons:
            add(buttons)

    entry.async_on_unload(async_dispatcher_connect(hass, _signal(entry), reconcile))
    reconcile()
