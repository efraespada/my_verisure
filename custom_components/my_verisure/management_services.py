"""Authenticated Home Assistant actions for installation management."""

from __future__ import annotations

from functools import partial
from typing import Any

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant, ServiceCall, SupportsResponse, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.service import async_register_admin_service
import probatio

from .coordinator import MyVerisureDataUpdateCoordinator
from .core.application.exceptions import (
    MyVerisureAuthenticationError, MyVerisureError, MyVerisureServiceBlockedError,
)
from .core.application.management import (
    DEVICE_ACTIONS, PRIVATE_ACTIONS, WRITE_ACTIONS, ManagementAction, ManagementError, RoutineKind, validate_alias,
)
from .core.application.maintenance import CANCELLATION_REASONS
from .core.application.management_access import ManagementInterventionRequired, ManagementOrigin
from .core.application.private_history import ActivityPage, InboxPage
from .core.const import DOMAIN


_SERVICE_ACTIONS = tuple(action for action in ManagementAction if action not in PRIVATE_ACTIONS)


def _alias(value: str) -> str:
    try:
        return validate_alias(value)
    except ValueError as error:
        raise probatio.Invalid(str(error)) from None


def _partial_modes(data: dict[str, Any]) -> dict[str, Any]:
    if not {"partial_day", "partial_night"} & data.keys():
        raise probatio.Invalid("Provide partial_day or partial_night")
    return data


_WEEKLY_PROGRAM_FIELDS = {
    probatio.Required("name"): str,
    probatio.Required("start_date"): str,
    probatio.Required("end_date"): probatio.Any(str, None),
    probatio.Required("time"): str,
    probatio.Required("days"): str,
}


_FIELDS: dict[ManagementAction, dict[Any, Any]] = {
    ManagementAction.LIST_ACTIVITY: {
        probatio.Optional("cursor"): str,
        probatio.Optional("offset"): probatio.All(int, probatio.Range(min=0, max=10000)),
        probatio.Optional("limit"): probatio.All(int, probatio.Range(min=1, max=30)),
        probatio.Optional("date_from"): str,
        probatio.Optional("date_to"): str,
        probatio.Optional("signal_types"): [int],
    },
    ManagementAction.LIST_INBOX: {
        probatio.Optional("cursor"): str,
        probatio.Optional("category"): probatio.In(("ALARM", "EVENT")),
        probatio.Optional("page"): probatio.All(int, probatio.Range(min=0, max=9999)),
    },
    ManagementAction.RENAME_DEVICE: {probatio.Required("alias"): probatio.All(str, _alias)},
    ManagementAction.SET_SENSOR_MODES: {
        probatio.Optional("partial_day"): bool,
        probatio.Optional("partial_night"): bool,
    },
    ManagementAction.SET_DEVICE_CHIME: {probatio.Required("enabled"): bool},
    ManagementAction.RENAME_KEY: {
        probatio.Required("key_ref"): str,
        probatio.Required("alias"): str,
    },
    ManagementAction.GET_BATTERY_DELIVERY: {probatio.Required("case_ref"): str},
    ManagementAction.GET_BATTERY_DELIVERY_HISTORY: {probatio.Required("case_ref"): str},
    ManagementAction.SET_ROUTINE_NOTIFICATIONS: {probatio.Required("only_failures"): bool, probatio.Optional("expected"): bool},
    ManagementAction.RENAME_REMINDER: {
        probatio.Required("reminder_ref"): str,
        probatio.Required("name"): str,
        probatio.Optional("expected"): str,
    },
    ManagementAction.SET_REMINDER_ACTIVE: {
        probatio.Required("reminder_ref"): str,
        probatio.Required("active"): bool,
        probatio.Required("expected"): str,
    },
    ManagementAction.SET_REMINDER_SCHEDULE: {
        probatio.Required("reminder_ref"): str,
        probatio.Required("expected"): str,
        probatio.Required("start_date"): str,
        probatio.Required("end_date"): probatio.Any(str, None),
        probatio.Required("time"): str,
        probatio.Required("days"): str,
    },
    ManagementAction.CREATE_REMINDER: {
        probatio.Required("expected"): str,
        probatio.Required("name"): str,
        probatio.Required("condition"): probatio.In(("TOTAL", "PARCIAL", "PERIMETRAL")),
        probatio.Required("start_date"): str,
        probatio.Required("end_date"): probatio.Any(str, None),
        probatio.Required("time"): str,
        probatio.Required("days"): str,
    },
    ManagementAction.DELETE_REMINDER: {
        probatio.Required("reminder_ref"): str,
        probatio.Required("expected"): str,
    },
    ManagementAction.ACTIVATE_SMART_ROUTINE: {
        probatio.Required("routine_ref"): str,
        probatio.Required("expected"): str,
    },
    ManagementAction.SET_PROGRAM_ACTIVE: {
        probatio.Required("program_ref"): str,
        probatio.Required("expected"): str,
        probatio.Required("active"): bool,
    },
    ManagementAction.EDIT_PROGRAM: {
        probatio.Required("program_ref"): str,
        probatio.Required("expected"): str,
        **_WEEKLY_PROGRAM_FIELDS,
    },
    ManagementAction.CREATE_PROGRAM: {
        probatio.Required("expected"): str,
        probatio.Required("mode"): str,
        **_WEEKLY_PROGRAM_FIELDS,
    },
    ManagementAction.DELETE_PROGRAM: {
        probatio.Required("program_ref"): str,
        probatio.Required("expected"): str,
        probatio.Required("roster"): str,
    },
    ManagementAction.LIST_ROUTINES: {
        probatio.Optional("variant", default=RoutineKind.LEGACY.value): probatio.In(
            [kind.value for kind in RoutineKind],
        ),
    },
    ManagementAction.SET_ENTRY_EXIT_DELAYS: {
        **{
            probatio.Required(field): probatio.All(int, probatio.Range(min=0, max=9999))
            for field in ("entry_time_total", "exit_time_total", "entry_time_partial", "exit_time_partial")
        },
        probatio.Optional("expected"): probatio.Schema({
            probatio.Required(field): probatio.All(int, probatio.Range(min=0, max=9999))
            for field in ("entry_time_total", "exit_time_total", "entry_time_partial", "exit_time_partial")
        }),
    },
    ManagementAction.SET_PARTITION_DELAYS: {
        probatio.Required("partition_id"): str,
        probatio.Required("mode_id"): str,
        probatio.Optional("entry_time"): probatio.All(int, probatio.Range(min=0, max=9999)),
        probatio.Optional("exit_time"): probatio.All(int, probatio.Range(min=0, max=9999)),
        probatio.Optional("expected"): probatio.Schema({
            probatio.Required(field): probatio.All(int, probatio.Range(min=0, max=9999))
            for field in ("entry_time", "exit_time")
        }),
    },
    ManagementAction.GET_COMFORT_THRESHOLDS: {probatio.Required("device_ref"): str},
    ManagementAction.LIST_MAINTENANCE_SLOTS: {
        probatio.Required("appointment_ref"): str,
        probatio.Required("date_from"): str,
        probatio.Optional("expected_revision"): str,
    },
    ManagementAction.SCHEDULE_MAINTENANCE: {
        probatio.Required("appointment_ref"): str,
        probatio.Required("date"): str,
        probatio.Required("slot"): str,
        probatio.Required("confirm"): bool,
        probatio.Optional("expected_revision"): str,
    },
    ManagementAction.CANCEL_MAINTENANCE: {
        probatio.Required("appointment_ref"): str,
        probatio.Required("reason"): probatio.In(CANCELLATION_REASONS),
        probatio.Required("confirm"): bool,
        probatio.Optional("expected_revision"): str,
    },
    ManagementAction.SET_COMFORT_THRESHOLDS: {
        probatio.Required("device_ref"): str,
        **{
            probatio.Required(field): probatio.All(int, probatio.Range(min=0, max=maximum))
            for field, maximum in (
                ("temperature_min", 40), ("temperature_max", 40),
                ("humidity_min", 100), ("humidity_max", 100),
            )
        },
    },
}


def management_service_schema(action: ManagementAction) -> probatio.Schema:
    """Build the field schema shared by service registration and metadata tests."""
    target = "device_id" if action in DEVICE_ACTIONS else "config_entry_id"
    return probatio.Schema({probatio.Required(target): str, **_FIELDS.get(action, {})})


async def _handle(
    hass: HomeAssistant, action: ManagementAction, call: ServiceCall,
) -> dict[str, Any] | None:
    origin = (
        ManagementOrigin.AUTOMATION
        if not call.context.user_id or call.context.parent_id is not None
        else ManagementOrigin.INTERACTIVE
    )
    values = dict(call.data)
    references: frozenset[tuple[str, str]] = frozenset()
    if action in DEVICE_ACTIONS:
        device = dr.async_get(hass).async_get(values.pop("device_id"))
        if device is None or device.disabled or device.config_entry_id is None:
            raise HomeAssistantError("Select one available My Verisure device")
        references = frozenset(device.identifiers)
        if not any(domain == DOMAIN and value.startswith("physical_") for domain, value in references):
            raise HomeAssistantError("Select a physical My Verisure device")
        entry_id = device.config_entry_id
    else:
        entry_id = values.pop("config_entry_id")
    entry = hass.config_entries.async_get_entry(entry_id)
    coordinator = getattr(entry, "runtime_data", None)
    if (
        entry is None or entry.domain != DOMAIN or entry.state is not ConfigEntryState.LOADED
        or not isinstance(coordinator, MyVerisureDataUpdateCoordinator)
    ):
        raise HomeAssistantError("Selected Verisure installation is unavailable")
    try:
        if action is ManagementAction.LIST_ACTIVITY and "cursor" not in values:
            ActivityPage.parse(values)
        if action is ManagementAction.LIST_INBOX and "cursor" not in values:
            InboxPage.parse(values)
        response = await coordinator.async_manage_installation(action, references, values, origin=origin)
    except ManagementInterventionRequired as error:
        if call.return_response:
            return error.response()
        raise HomeAssistantError(
            str(error), translation_domain=DOMAIN,
            translation_key="management_confirmation_intervention_required" if error.operation_accepted else "management_intervention_required",
        ) from None
    except MyVerisureServiceBlockedError:
        raise HomeAssistantError("Verisure temporarily blocked requests. Wait before retrying.") from None
    except MyVerisureAuthenticationError:
        raise HomeAssistantError("Verisure authentication is required.") from None
    except ManagementError as error:
        raise HomeAssistantError(str(error)) from None
    except MyVerisureError:
        raise HomeAssistantError("Verisure could not confirm this management action.") from None
    return response if call.return_response else None


@callback
def async_setup_management_services(hass: HomeAssistant) -> None:
    """Validate supplied users as admins and enforce entry-scoped admission."""
    for action in _SERVICE_ACTIONS:
        schema = management_service_schema(action)
        handler = partial(_handle, hass, action)
        if action is ManagementAction.SET_SENSOR_MODES:
            schema = probatio.Schema(probatio.All(schema, _partial_modes))
        async_register_admin_service(
            hass, DOMAIN, action.value, handler, schema,
            SupportsResponse.OPTIONAL if action in WRITE_ACTIONS else SupportsResponse.ONLY,
        )


@callback
def async_unload_management_services(hass: HomeAssistant) -> None:
    """Remove management actions when the last integration instance unloads."""
    for action in _SERVICE_ACTIONS:
        hass.services.async_remove(DOMAIN, action.value)
