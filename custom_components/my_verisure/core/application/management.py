"""Installation management capabilities and validation independent of Home Assistant."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from enum import StrEnum
import re
from typing import Any, Protocol

from .device_inventory import InventoryDevice
from .exceptions import MyVerisureError


class ManagementError(MyVerisureError):
    """Local validation or confirmation failure safe to display in Home Assistant."""


class ManagementAction(StrEnum):
    """Fixed management operations exposed by the integration."""

    RENAME_DEVICE = "rename_device"
    GET_SENSOR_MODES = "get_sensor_modes"
    SET_SENSOR_MODES = "set_sensor_modes"
    SET_DEVICE_CHIME = "set_device_chime"
    GET_ENTRY_EXIT_DELAYS = "get_entry_exit_delays"
    SET_ENTRY_EXIT_DELAYS = "set_entry_exit_delays"
    SET_PARTITION_DELAYS = "set_partition_delays"
    GET_WIFI_CONFIGURATION = "get_wifi_configuration"
    SET_WIFI_CONFIGURATION = "set_wifi_configuration"
    GET_COMFORT = "get_comfort"
    GET_CONTACT_STATES = "get_contact_states"
    GET_LAST_REMOTE_REVISION = "get_last_remote_revision"
    GET_COMFORT_THRESHOLDS = "get_comfort_thresholds"
    SET_COMFORT_THRESHOLDS = "set_comfort_thresholds"
    LIST_KEYS = "list_keys"
    LIST_KEYRING = "list_keyring"
    RENAME_KEY = "rename_key"
    SEND_KEY_RENAME_SMS = "send_key_rename_sms"
    CONFIRM_KEY_RENAME = "confirm_key_rename"
    LIST_INSTALLATION_USERS = "list_installation_users"
    LIST_MAINTENANCE = "list_maintenance"
    LIST_MAINTENANCE_SLOTS = "list_maintenance_slots"
    SCHEDULE_MAINTENANCE = "schedule_maintenance"
    CANCEL_MAINTENANCE = "cancel_maintenance"
    LIST_MAINTENANCE_HISTORY = "list_maintenance_history"
    LIST_BATTERY_REPLACEMENTS = "list_battery_replacements"
    GET_BATTERY_DELIVERY = "get_battery_delivery"
    GET_BATTERY_DELIVERY_HISTORY = "get_battery_delivery_history"
    LIST_ROUTINES = "list_routines"
    ACTIVATE_SMART_ROUTINE = "activate_smart_routine"
    SET_PROGRAM_ACTIVE = "set_program_active"
    EDIT_PROGRAM = "edit_program"
    CREATE_PROGRAM = "create_program"
    DELETE_PROGRAM = "delete_program"
    SET_ROUTINE_NOTIFICATIONS = "set_routine_notifications"
    RENAME_REMINDER = "rename_reminder"
    SET_REMINDER_ACTIVE = "set_reminder_active"
    SET_REMINDER_SCHEDULE = "set_reminder_schedule"
    CREATE_REMINDER = "create_reminder"
    DELETE_REMINDER = "delete_reminder"
    LIST_ACTIVITY = "list_activity"
    LIST_INBOX = "list_inbox"
    GET_INBOX_COUNTS = "get_inbox_counts"


class RoutineKind(StrEnum):
    """Scheduling sources identified in the official client."""

    SMART = "smart"
    LEGACY = "legacy"
    REMINDERS = "protect_me"
    DOOR_LOCK = "door_lock"


class ManagementRepository(Protocol):
    """Port for executing one authenticated management intent."""

    async def execute(
        self, action: ManagementAction, context: ManagementContext,
        device: InventoryDevice | None, values: Mapping[str, Any],
    ) -> dict[str, Any]:
        """Return the confirmed result or raise an application error."""
        ...


DEVICE_ACTIONS = frozenset({
    ManagementAction.RENAME_DEVICE, ManagementAction.GET_SENSOR_MODES,
    ManagementAction.SET_SENSOR_MODES, ManagementAction.SET_DEVICE_CHIME,
})

KEY_RENAME_ACTIONS = frozenset({
    ManagementAction.RENAME_KEY, ManagementAction.SEND_KEY_RENAME_SMS, ManagementAction.CONFIRM_KEY_RENAME,
})

PRIVATE_ACTIONS = frozenset({
    ManagementAction.SET_WIFI_CONFIGURATION, ManagementAction.SEND_KEY_RENAME_SMS,
    ManagementAction.CONFIRM_KEY_RENAME, ManagementAction.LIST_KEYRING,
})

REMINDER_EDIT_ACTIONS = frozenset({
    ManagementAction.RENAME_REMINDER, ManagementAction.SET_REMINDER_ACTIVE, ManagementAction.SET_REMINDER_SCHEDULE,
})
REMINDER_WRITE_ACTIONS = REMINDER_EDIT_ACTIONS | {ManagementAction.CREATE_REMINDER, ManagementAction.DELETE_REMINDER}
PROGRAM_EDIT_ACTIONS = frozenset({ManagementAction.SET_PROGRAM_ACTIVE, ManagementAction.EDIT_PROGRAM})
PROGRAM_WRITE_ACTIONS = PROGRAM_EDIT_ACTIONS | {ManagementAction.CREATE_PROGRAM, ManagementAction.DELETE_PROGRAM}
LEGACY_PROGRAM_ACTIONS = ("ARMDAY", "ARMNIGHT", "PERI")

WRITE_ACTIONS = frozenset({
    ManagementAction.RENAME_DEVICE, ManagementAction.SET_SENSOR_MODES,
    ManagementAction.SET_DEVICE_CHIME, ManagementAction.SET_ENTRY_EXIT_DELAYS,
    ManagementAction.SET_PARTITION_DELAYS, ManagementAction.SET_WIFI_CONFIGURATION,
    ManagementAction.SET_COMFORT_THRESHOLDS,
    ManagementAction.SCHEDULE_MAINTENANCE, ManagementAction.CANCEL_MAINTENANCE,
    *KEY_RENAME_ACTIONS, ManagementAction.SET_ROUTINE_NOTIFICATIONS, ManagementAction.ACTIVATE_SMART_ROUTINE,
    *PROGRAM_WRITE_ACTIONS, *REMINDER_WRITE_ACTIONS,
})

APPOINTMENT_ACTIONS = frozenset({
    ManagementAction.LIST_MAINTENANCE_SLOTS,
    ManagementAction.SCHEDULE_MAINTENANCE,
    ManagementAction.CANCEL_MAINTENANCE,
})

LEGACY_PANELS = frozenset({"SDVFAST", "SDVFSW"})
PARTITION_PANELS = frozenset({
    "SDVECUW", "SDVECUD", "SDVECU", "SDVECU-W", "SDVECU-D", "MODPRO",
})


def _revision_identifier(value: object) -> str | None:
    if isinstance(value, str) and 0 < len(value) <= 128 and value.strip() and value.isprintable():
        return value
    return None


@dataclass(frozen=True)
class ManagementContext:
    """Current authorization and capabilities for one installation."""

    installation_id: str
    panel: str
    capabilities: str
    services: Mapping[str, Mapping[str, Any]]
    inst_ibs: str | None = field(default=None, repr=False)

    @classmethod
    def from_snapshot(
        cls, snapshot: Mapping[str, Any], installation_id: str,
        panel: str, capabilities: str,
    ) -> ManagementContext:
        """Accept only a matching owner snapshot, with positive service entitlements."""
        detail = snapshot.get("detailed_installation")
        installation = detail.get("installation") if isinstance(detail, Mapping) else None
        if (
            not isinstance(installation, Mapping)
            or installation.get("numinst") != installation_id
            or installation.get("role") != "OWNER"
        ):
            raise ManagementError("Installation management requires the Verisure owner role")
        services = installation.get("services")
        active_services: dict[str, Mapping[str, Any]] = {}
        if isinstance(services, list):
            for service in services:
                if not isinstance(service, Mapping):
                    continue
                code = service.get("id_service")
                if isinstance(code, str) and service.get("active") is True and service.get("visible") is True:
                    active_services[code] = service
        return cls(installation_id, panel, capabilities, active_services, _revision_identifier(installation.get("instIbs")))

    def supports(self, action: ManagementAction, device: InventoryDevice | None) -> bool:
        """Check positive entitlements before using a management operation."""
        if action in DEVICE_ACTIONS:
            if (
                device is None or not device.code
                or self.panel not in LEGACY_PANELS or "508" not in self.services
            ):
                return False
            if action is not ManagementAction.GET_SENSOR_MODES and not device.active:
                return False
            if action is ManagementAction.RENAME_DEVICE:
                return True
            if action is ManagementAction.SET_DEVICE_CHIME:
                return device.family == "MG"
            return (
                device.identity[0] != "41" and device.family in {"MG", "YP"}
                and ("DevicesPanelConfg", "1") in self.attributes("508")
            )

        if action is ManagementAction.SET_ENTRY_EXIT_DELAYS:
            return self.panel in LEGACY_PANELS and "511" in self.services
        if action is ManagementAction.SET_PARTITION_DELAYS:
            return self.panel in PARTITION_PANELS and "511" in self.services
        if action is ManagementAction.GET_CONTACT_STATES:
            return self.panel in LEGACY_PANELS | PARTITION_PANELS and "531" in self.services
        if action is ManagementAction.GET_LAST_REMOTE_REVISION:
            return (self.panel in LEGACY_PANELS | PARTITION_PANELS and "97" in self.services
                    and bool({"66", "67"} & self.services.keys()) and _revision_identifier(self.inst_ibs) is not None)
        if action is ManagementAction.GET_ENTRY_EXIT_DELAYS:
            return self.panel in LEGACY_PANELS | PARTITION_PANELS and bool(
                {"403", "511"} & self.services.keys()
            )
        if action in (ManagementAction.GET_WIFI_CONFIGURATION, ManagementAction.SET_WIFI_CONFIGURATION):
            return self.panel in LEGACY_PANELS | PARTITION_PANELS and "509" in self.services
        if action in APPOINTMENT_ACTIONS:
            return "67" in self.services
        if action in KEY_RENAME_ACTIONS:
            return self.panel in LEGACY_PANELS and "40" in self.services
        if action is ManagementAction.LIST_KEYRING:
            return self.panel in LEGACY_PANELS | PARTITION_PANELS and "40" in self.services
        if action is ManagementAction.LIST_INSTALLATION_USERS:
            return self.panel in PARTITION_PANELS
        if action in REMINDER_WRITE_ACTIONS:
            return self.panel in LEGACY_PANELS and self.supports_routines(RoutineKind.REMINDERS)
        if action is ManagementAction.ACTIVATE_SMART_ROUTINE:
            return self.panel in LEGACY_PANELS | PARTITION_PANELS and "60" in self.services
        if action is ManagementAction.CREATE_PROGRAM:
            return bool(self.program_actions())
        if action in PROGRAM_WRITE_ACTIONS:
            return self.panel in LEGACY_PANELS and self.supports_routines(RoutineKind.LEGACY)
        if action in (ManagementAction.LIST_ACTIVITY, ManagementAction.LIST_INBOX, ManagementAction.GET_INBOX_COUNTS):
            history_service = "506" if action is ManagementAction.LIST_ACTIVITY else "89"
            return self.panel in LEGACY_PANELS | PARTITION_PANELS and history_service in self.services
        service = {
            ManagementAction.LIST_KEYS: "40",
            ManagementAction.LIST_BATTERY_REPLACEMENTS: "66",
            ManagementAction.GET_BATTERY_DELIVERY: "66",
            ManagementAction.GET_BATTERY_DELIVERY_HISTORY: "66",
            ManagementAction.SET_ROUTINE_NOTIFICATIONS: "60",
            ManagementAction.GET_COMFORT: "68",
            ManagementAction.GET_COMFORT_THRESHOLDS: "68",
            ManagementAction.SET_COMFORT_THRESHOLDS: "68",
            ManagementAction.LIST_MAINTENANCE_HISTORY: "95",
        }.get(action)
        if action is ManagementAction.LIST_ROUTINES:
            return bool({"60", "62", "524"} & self.services.keys())
        # Appointment availability is determined by the installation response.
        return action is ManagementAction.LIST_MAINTENANCE or service in self.services

    def supports_routines(self, kind: RoutineKind) -> bool:
        """Check the entitlement of the selected scheduling source."""
        if kind is RoutineKind.DOOR_LOCK:
            return {"519", "524"} <= self.services.keys()
        if kind is RoutineKind.REMINDERS:
            return "62" in self.services
        if kind is RoutineKind.SMART:
            return bool({"60", "62"} & self.services.keys())
        return "60" in self.services

    def reminder_conditions(self) -> tuple[str, ...]:
        """Return the official legacy creation choices for this installation."""
        if not self.supports(ManagementAction.CREATE_REMINDER, None):
            return ()
        return ("TOTAL", "PARCIAL", "PERIMETRAL") if "33" in self.services else ("TOTAL", "PARCIAL")

    def program_actions(self) -> tuple[str, ...]:
        """Return the supported actions listed by the legacy Scheduler service."""
        if self.panel not in LEGACY_PANELS or not self.supports_routines(RoutineKind.LEGACY):
            return ()
        parameters = self.services["60"].get("attributes")
        attributes = parameters.get("attributes") if isinstance(parameters, Mapping) else None
        if not isinstance(attributes, list):
            return ()
        names = [entry.get("name") for entry in attributes if isinstance(entry, Mapping)]
        return tuple(action for action in LEGACY_PROGRAM_ACTIONS if action in names)

    def attributes(self, service: str) -> tuple[tuple[str, str], ...]:
        """Get the string-valued generic configuration of an entitled service."""
        config = self.services.get(service, {}).get("generic_config")
        attributes = config.get("attributes") if isinstance(config, Mapping) else None
        if not isinstance(attributes, list):
            return ()
        return tuple(
            (item["key"], item["value"])
            for item in attributes
            if isinstance(item, Mapping)
            and isinstance(item.get("key"), str)
            and isinstance(item.get("value"), str)
        )

    def delay_options(self) -> dict[str, list[int]]:
        """Use the panel's default options or the service's overrides."""
        attributes = self.attributes("511")
        if not attributes:
            if self.panel in PARTITION_PANELS:
                return {"entry": [30, 60, 90, 120], "exit": [30, 60, 90, 120]}
            return {"entry": [30, 45, 60], "exit": [60, 75, 90, 120]}
        options: dict[str, set[int]] = {"entry": set(), "exit": set()}
        for key, value in attributes:
            direction = "entry" if "entry" in key else "exit" if "exit" in key else None
            if direction is not None and re.fullmatch(r"[0-9]{1,4}", value):
                options[direction].add(int(value))
        return {direction: sorted(values) for direction, values in options.items()}


def validate_alias(value: str) -> str:
    """Apply the legacy device name rules to a requested edit."""
    if not re.fullmatch(r"[a-zA-Z0-9 ]{1,11}", value) or not value.strip():
        raise ValueError("Use 1–11 letters, numbers or spaces")
    return value


def validate_key_alias(value: object, max_length: int = 25) -> str:
    """Validate an explicit alias using the official key or remote length limit."""
    if (
        not isinstance(value, str) or not value.strip() or not value.isprintable()
        or len(value.encode("utf-16-le")) // 2 > max_length
    ):
        raise ManagementError(f"Use a key alias with 1–{max_length} characters")
    return value


def management_reference(value: object, source: str) -> str:
    """Validate an opaque reference returned by an authorized inventory action."""
    if not isinstance(value, str) or re.fullmatch(r"[a-f0-9]{64}", value) is None:
        raise ManagementError(f"Use a reference from {source}")
    return value


def validate_delays(context: ManagementContext, values: Mapping[str, Any]) -> None:
    """Require each requested time to be an offered choice."""
    options = context.delay_options()
    if any(
        type(values.get(field)) is not int or values[field] not in options[direction]
        for field, direction in (
            ("entry_time_total", "entry"), ("exit_time_total", "exit"),
            ("entry_time_partial", "entry"), ("exit_time_partial", "exit"),
        )
    ):
        raise ManagementError("Time is not offered for this panel")


@dataclass(frozen=True)
class PartitionDelayChange:
    """One explicit entry or exit time edit for a discovered mode."""

    partition_id: str
    mode_id: str
    entry_time: int | None
    exit_time: int | None

    @classmethod
    def parse(
        cls, context: ManagementContext, values: Mapping[str, Any],
    ) -> PartitionDelayChange:
        partition_id = values.get("partition_id")
        mode_id = values.get("mode_id")
        if not isinstance(partition_id, str) or not valid_partition_id(partition_id):
            raise ManagementError("Select a valid partition ID")
        if not isinstance(mode_id, str) or not valid_partition_id(mode_id):
            raise ManagementError("Select a valid partition mode ID")
        if not {"entry_time", "exit_time"} & values.keys():
            raise ManagementError("Provide entry_time or exit_time")
        options = context.delay_options()
        for setting in ("entry_time", "exit_time"):
            if setting in values and (
                type(values[setting]) is not int
                or values[setting] not in options[setting.removesuffix("_time")]
            ):
                raise ManagementError("Time is not offered for this panel")
        return cls(partition_id, mode_id, values.get("entry_time"), values.get("exit_time"))


def valid_partition_id(value: str) -> bool:
    """Accept bounded provider partition and mode references."""
    return re.fullmatch(r"[a-zA-Z0-9_-]{1,48}", value) is not None


@dataclass(frozen=True)
class ComfortThresholds:
    """Ranges accepted by the official temperature and humidity editor."""

    temperature_min: int
    temperature_max: int
    humidity_min: int
    humidity_max: int

    @classmethod
    def parse(cls, values: Mapping[str, Any]) -> ComfortThresholds:
        for measure, limit in (("temperature", 40), ("humidity", 100)):
            minimum = values.get(f"{measure}_min")
            maximum = values.get(f"{measure}_max")
            if (
                type(minimum) is not int or type(maximum) is not int
                or not 0 <= minimum < maximum <= limit
            ):
                raise ManagementError(f"Invalid {measure} thresholds")
        return cls(**{
            field: values[field]
            for field in ("temperature_min", "temperature_max", "humidity_min", "humidity_max")
        })

    def response(self) -> dict[str, int]:
        return {
            "temperature_min": self.temperature_min, "temperature_max": self.temperature_max,
            "humidity_min": self.humidity_min, "humidity_max": self.humidity_max,
        }


@dataclass(frozen=True)
class SensorModes:
    """Independent partial-mode participation for a legacy sensor."""

    partial_day: bool
    partial_night: bool

    def response(self) -> dict[str, bool]:
        return {"partial_day": self.partial_day, "partial_night": self.partial_night, "total": True}


@dataclass(frozen=True, repr=False)
class WifiNetwork:
    """Network credentials scoped to a single private management flow."""

    ssid: str
    passphrase: str = field(repr=False)

    def __post_init__(self) -> None:
        if (
            not isinstance(self.ssid, str) or not self.ssid.strip() or not self.ssid.isprintable()
            or len(self.ssid.encode("utf-8")) > 32
        ):
            raise ValueError("Invalid Wi-Fi network name")
        if not (
            isinstance(self.passphrase, str) and (
                re.fullmatch(r"[ -~]{8,63}", self.passphrase)
                or re.fullmatch(r"[a-fA-F0-9]{64}", self.passphrase)
            )
        ):
            raise ValueError("Invalid WPA2 passphrase")
