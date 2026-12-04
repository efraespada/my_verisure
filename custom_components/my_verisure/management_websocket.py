"""Administrator-only, local management catalog for presentation consumers.

Generated with ha-integration@aurora-smart-home v1.1.0
https://github.com/tonylofgren/aurora-smart-home
"""

from __future__ import annotations

from typing import Any, cast
from . import user_pin_config_flow as pin_forms

from homeassistant.components import websocket_api
from homeassistant.config_entries import ConfigEntry, ConfigEntryState, ConfigFlowContext
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr
import probatio

from .coordinator import MyVerisureDataUpdateCoordinator
from .credential_recovery import credential_recovery_available, start_credential_recovery
from .core.application.management import PARTITION_PANELS, ManagementAction, ManagementError
from .core.application.management_access import ManagementVerificationRequired
from .core.application.key_activity import KeyActivityPage
from .core.application.inbox_read_state import InboxSelection
from .core.application.management_view import management_view
from .core.const import CONF_MANAGEMENT_ENABLED, DOMAIN
from .core.application.exceptions import MyVerisureError
from .keyring import async_sync_keyring, key_activation_device_allowed, key_activity_device_allowed, key_assignment_device_allowed, key_device_identity, key_tracking_device_allowed
from .history_management_entities import inbox_installation_available


def entry_coordinator(entry: ConfigEntry[Any] | None) -> MyVerisureDataUpdateCoordinator | None:
    if entry is None or entry.domain != DOMAIN or entry.state is not ConfigEntryState.LOADED:
        return None
    coordinator = getattr(entry, "runtime_data", None)
    if not isinstance(coordinator, MyVerisureDataUpdateCoordinator):
        return None
    installation_id = entry.data.get("installation_id")
    if (
        not isinstance(installation_id, str) or not installation_id
        or coordinator.config_entry is not entry
        or coordinator.installation_id != installation_id
        or getattr(coordinator, "_closing", False) is not False
    ):
        return None
    return coordinator


@callback
def management_catalog(hass: HomeAssistant, entry_id: str | None) -> dict[str, Any]:
    """Use current entry/registry state and cached provider capabilities only."""
    entries = [
        {"entry_id": entry.entry_id, "title": entry.title, "ready": entry_coordinator(entry) is not None,
         "credential_recovery": credential_recovery_available(entry)}
        for entry in hass.config_entries.async_entries(DOMAIN)
    ]
    if entry_id is None:
        return {"entries": entries, "selected": None}
    entry = hass.config_entries.async_get_entry(entry_id)
    coordinator = entry_coordinator(entry)
    if entry is None or coordinator is None:
        raise HomeAssistantError("Selected Verisure installation is unavailable")
    panel, capabilities = coordinator._panel_capabilities_from_stored_data()
    view = management_view(
        coordinator.data, entry_id=entry.entry_id, installation_id=coordinator.installation_id,
        panel=panel, capabilities=capabilities,
        enabled=entry.options.get(CONF_MANAGEMENT_ENABLED), fresh=coordinator.last_update_success,
    )
    registry = dr.async_get(hass)
    if "user_pin_read" in view["private_actions"] and pin_forms.PIN_CHANGE_CONFIRMATION_APPROVED is True:
        view["private_actions"].append("user_pin_change")
    if "list_inbox" in view["actions"] and inbox_installation_available(coordinator):
        view["private_actions"].append("inbox_read_state")
    devices = []
    for row in view["devices"]:
        device = registry.async_get_device_by_identifier((DOMAIN, row["reference"]), entry.entry_id)
        if device is not None and not device.disabled:
            devices.append({**row, "device_id": device.id, "settings": coordinator.management_device_settings(row["reference"])})
    users = coordinator.legacy_users_scope() if view["reason"] is None else None
    long_term = coordinator.long_term_schedule_scope()
    action_plan = coordinator.action_plan_scope()
    language = coordinator.contact_language_scope()
    alias = coordinator.installation_alias_scope()
    cameras = coordinator.camera_inventory_scope()
    locks = coordinator.smart_lock_status_scope()
    lock_settings = coordinator.smart_lock_settings_scope()
    suspensions = coordinator.sensor_suspensions_scope()
    activity_photos = coordinator.activity_photo_scope()
    activity_export = coordinator.activity_export_scope()
    information = coordinator.system_information_scope()
    maintenance_history = coordinator.maintenance_history_scope()
    keypad_sound = coordinator.svk_sound_scope()
    doorbell = coordinator.doorbell_scope() if view["reason"] is None else None
    reader_quick_locking = coordinator.reader_quick_locking_scope() if view["reason"] is None else None
    conectame = coordinator.conectame_status_scope()
    incidents = coordinator.incident_history_scope()
    invoices = coordinator.invoice_scope()
    contract = coordinator.contract_access()
    wifi_signal = coordinator.wifi_signal_scope()
    return {"entries": entries, "selected": {**view, "entry_id": entry.entry_id, "devices": devices,
                                             "panel_delays": coordinator.management_panel_settings(), "routines": coordinator.management_routines(),
                                             "history": coordinator.management_history(),
                                             "contact_states": coordinator.management_contacts() if "get_contact_states" in view["actions"] else {},
                                             "panel_power": coordinator.management_panel_power(),
                                             "panel_exceptions_scope": coordinator.panel_exceptions_scope(),
                                             "last_remote_revision": coordinator.management_remote_revision() if "get_last_remote_revision" in view["actions"] else {},
                                             "remote_revision_report_ref": coordinator.remote_revision_report_reference() if "get_last_remote_revision" in view["actions"] else None,
                                             "legacy_users_scope": users.binding if users is not None else None,
                                             "long_term_schedule_scope": long_term.binding if long_term is not None else None,
                                             "action_plan_scope": action_plan.binding if action_plan is not None else None,
                                             "contact_language_scope": language.binding if language is not None else None,
                                             "installation_alias_scope": alias.binding if alias is not None else None,
                                             "camera_inventory_scope": cameras.binding if cameras is not None else None,
                                             "smart_lock_status_scope": locks.binding if locks is not None else None,
                                             "smart_lock_settings_scope": lock_settings.binding if lock_settings is not None else None,
                                             "smart_lock_assistant_edit": lock_settings is not None and panel in PARTITION_PANELS,
                                             "smart_lock_settings_devices": [target.reference for target in lock_settings.targets] if lock_settings is not None else [],
                                             "sensor_suspensions_scope": suspensions.binding if suspensions is not None else None,
                                             "sensor_suspensions_devices": [target.reference for target in suspensions.targets] if suspensions is not None else [],
                                             "activity_photo_scope": activity_photos.binding if activity_photos is not None else None,
                                             "activity_export_scope": activity_export.binding if activity_export is not None else None,
                                             "activity_photo_detections": bool(activity_photos and activity_photos.allows_detections),
                                             "system_information_scope": information.binding if information is not None else None,
                                             "maintenance_history_scope": maintenance_history.binding if maintenance_history is not None else None,
                                             "svk_sound_scope": keypad_sound.binding if keypad_sound is not None else None,
                                             "svk_sound_devices": [target.reference for target in keypad_sound.targets] if keypad_sound is not None else [],
                                             "doorbell_scope": doorbell.binding if doorbell is not None else None,
                                             "reader_quick_locking_scope": reader_quick_locking.binding if reader_quick_locking is not None else None,
                                             "reader_quick_locking_devices": [target.reference for target in reader_quick_locking.targets] if reader_quick_locking is not None else [],
                                             "conectame_status_scope": conectame.binding if conectame is not None else None,
                                             "incident_history_scope": incidents.binding if incidents is not None else None,
                                             "incident_photo_detections": bool(incidents and incidents.allows_detections),
                                             "invoice_scope": invoices.binding if invoices is not None else None,
                                             "contract_scope": contract.binding if contract is not None else None,
                                             "wifi_signal_scope": wifi_signal.binding if wifi_signal is not None else None,
                                             "key_activity_view": coordinator.key_activity_view()}}


@websocket_api.websocket_command(probatio.All(probatio.Schema({
    "type": "my_verisure/management/catalog",
}, extra=probatio.ALLOW_EXTRA)))
@websocket_api.require_admin
@callback
def websocket_management_catalog(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any],
) -> None:
    """Serve the same bounded catalog to the panel and focused device controls."""
    # HA's generic schema errors echo invalid values to responses and logs.
    # Validate this endpoint's fields here so even misplaced secrets are not echoed.
    if set(msg) - {"id", "type", "config_entry_id"} or (
        "config_entry_id" in msg and (
            not isinstance(msg["config_entry_id"], str)
            or not 1 <= len(msg["config_entry_id"]) <= 128
        )
    ):
        connection.send_error(msg["id"], "invalid_format", "Unsupported management catalog request")
        return
    connection.send_result(msg["id"], management_catalog(hass, msg.get("config_entry_id")))


@callback
def async_setup_management_catalog(hass: HomeAssistant) -> None:
    """Register a HA-owned command without entry listeners or remote requests."""
    websocket_api.async_register_command(hass, websocket_management_catalog)
    websocket_api.async_register_command(hass, websocket_keyring_read)
    websocket_api.async_register_command(hass, websocket_keyring_rename)
    websocket_api.async_register_command(hass, websocket_keyring_activation)
    websocket_api.async_register_command(hass, websocket_keyring_assignment)
    websocket_api.async_register_command(hass, websocket_keyring_activity)
    websocket_api.async_register_command(hass, websocket_keyring_tracking)
    websocket_api.async_register_command(hass, websocket_inbox_read_state)
    websocket_api.async_register_command(hass, websocket_credential_recovery)


@websocket_api.websocket_command(probatio.All(probatio.Schema({"type": "my_verisure/credentials/recover"}, extra=probatio.ALLOW_EXTRA)))
@websocket_api.require_admin
@callback
def websocket_credential_recovery(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    entry_id = msg.get("config_entry_id")
    if set(msg) != {"id", "type", "config_entry_id"} or not isinstance(entry_id, str) or not 1 <= len(entry_id) <= 128:
        connection.send_error(msg["id"], "invalid_format", "Unsupported credential recovery request")
        return
    start_credential_recovery(hass, hass.config_entries.async_get_entry(entry_id), connection.user)
    connection.send_result(msg["id"])


def _keyring_coordinator(hass: HomeAssistant, msg: dict[str, Any], fields: set[str]) -> MyVerisureDataUpdateCoordinator | None:
    entry_id = msg.get("config_entry_id")
    if set(msg) != {"id", "type", "config_entry_id", *fields} or not isinstance(entry_id, str) or not 1 <= len(entry_id) <= 128:
        return None
    return entry_coordinator(hass.config_entries.async_get_entry(entry_id))


@websocket_api.websocket_command(probatio.All(probatio.Schema({"type": "my_verisure/inbox/read_state"}, extra=probatio.ALLOW_EXTRA)))
@websocket_api.require_admin
@websocket_api.async_response
async def websocket_inbox_read_state(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    coordinator = _keyring_coordinator(hass, msg, {"selection"})
    try:
        if coordinator is None or not connection.user.is_active:
            raise ManagementError("The private inbox is unavailable")
        selection = InboxSelection.parse(msg["selection"])
    except ManagementError:
        connection.send_error(msg["id"], "inbox_read_unavailable", "The private inbox is unavailable")
        return
    context = cast(ConfigFlowContext, {
        "source": "reconfigure", "entry_id": coordinator.config_entry.entry_id,
        "my_verisure_inbox_selection": selection, "my_verisure_inbox_user": connection.user.id,
    })
    result = await hass.config_entries.flow.async_init(DOMAIN, context=context)
    connection.send_result(msg["id"], {key: result[key] for key in ("type", "handler", "flow_id", "reason") if key in result})


@websocket_api.websocket_command(probatio.All(probatio.Schema({"type": "my_verisure/keyring/read"}, extra=probatio.ALLOW_EXTRA)))
@websocket_api.require_admin
@websocket_api.async_response
async def websocket_keyring_read(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    coordinator = _keyring_coordinator(hass, msg, set())
    try:
        if coordinator is not None:
            result = await async_sync_keyring(coordinator)
            connection.send_result(msg["id"], result)
            return
    except MyVerisureError:
        pass
    connection.send_error(msg["id"], "keyring_unavailable", "The private key inventory is unavailable")


@websocket_api.websocket_command(probatio.All(probatio.Schema({"type": "my_verisure/keyring/rename"}, extra=probatio.ALLOW_EXTRA)))
@websocket_api.require_admin
@websocket_api.async_response
async def websocket_keyring_rename(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    coordinator = _keyring_coordinator(hass, msg, {"device_id"})
    if (coordinator is None or not coordinator.management_action_available(ManagementAction.RENAME_KEY)
            or key_device_identity(hass, coordinator.config_entry, msg["device_id"]) is None):
        connection.send_error(msg["id"], "keyring_unavailable", "The private key control is unavailable")
        return
    await _start_key_flow(hass, connection, msg, coordinator, "my_verisure_key_device_id")


@websocket_api.websocket_command(probatio.All(probatio.Schema({"type": "my_verisure/keyring/activation"}, extra=probatio.ALLOW_EXTRA)))
@websocket_api.require_admin
@websocket_api.async_response
async def websocket_keyring_activation(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    coordinator = _keyring_coordinator(hass, msg, {"device_id"})
    if coordinator is None or not key_activation_device_allowed(coordinator, msg["device_id"]):
        connection.send_error(msg["id"], "keyring_unavailable", "The private key control is unavailable")
        return
    await _start_key_flow(hass, connection, msg, coordinator, "my_verisure_key_activation_device_id")


@websocket_api.websocket_command(probatio.All(probatio.Schema({"type": "my_verisure/keyring/assignment"}, extra=probatio.ALLOW_EXTRA)))
@websocket_api.require_admin
@websocket_api.async_response
async def websocket_keyring_assignment(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    coordinator = _keyring_coordinator(hass, msg, {"device_id"})
    if coordinator is None or not key_assignment_device_allowed(coordinator, msg["device_id"]):
        connection.send_error(msg["id"], "keyring_unavailable", "The private key control is unavailable")
        return
    await _start_key_flow(hass, connection, msg, coordinator, "my_verisure_key_assignment_device_id")


@websocket_api.websocket_command(probatio.All(probatio.Schema({"type": "my_verisure/keyring/tracking"}, extra=probatio.ALLOW_EXTRA)))
@websocket_api.require_admin
@websocket_api.async_response
async def websocket_keyring_tracking(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    coordinator = _keyring_coordinator(hass, msg, {"device_id"})
    if coordinator is None or not key_tracking_device_allowed(coordinator, msg["device_id"]):
        connection.send_error(msg["id"], "keyring_unavailable", "The private key control is unavailable")
        return
    await _start_key_flow(hass, connection, msg, coordinator, "my_verisure_key_tracking_device_id")


@websocket_api.websocket_command(probatio.All(probatio.Schema({"type": "my_verisure/keyring/activity"}, extra=probatio.ALLOW_EXTRA)))
@websocket_api.require_admin
@websocket_api.async_response
async def websocket_keyring_activity(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    public = "The private key activity page is unavailable"
    coordinator = _keyring_coordinator(hass, msg, {"device_id", "page"})
    if coordinator is None or not key_activity_device_allowed(coordinator, device := msg["device_id"]):
        connection.send_error(msg["id"], "key_activity_unavailable", public)
        return
    reference = key_device_identity(hass, coordinator.config_entry, device)
    assert reference is not None

    def guard() -> None:
        if (not connection.user.is_active or not connection.user.is_admin
                or not key_activity_device_allowed(coordinator, device)
                or key_device_identity(hass, coordinator.config_entry, device) != reference):
            raise ManagementError(public)

    try:
        values = msg["page"]
        if not isinstance(values, dict):
            raise ManagementError(public)
        page = KeyActivityPage.parse(values)
        scope = coordinator.key_activity_view()
        rows = await coordinator.async_key_activity(reference, page, guard)
    except ManagementVerificationRequired:
        connection.send_error(msg["id"], "key_activity_verification_required", "Verification is required in Verisure")
    except MyVerisureError:
        connection.send_error(msg["id"], "key_activity_unavailable", public)
    else:
        connection.send_result(msg["id"], {"entry_id": coordinator.config_entry.entry_id, "device_id": device,
                                           "scope": scope, **rows})


async def _start_key_flow(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any],
                          coordinator: MyVerisureDataUpdateCoordinator, target_field: str) -> None:
    context = cast(ConfigFlowContext, {"source": "reconfigure", "entry_id": coordinator.config_entry.entry_id,
                                       target_field: msg["device_id"]})
    result = await hass.config_entries.flow.async_init(DOMAIN, context=context)
    connection.send_result(msg["id"], {key: result[key] for key in ("type", "handler", "flow_id", "reason") if key in result})
