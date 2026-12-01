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
    GET_WIFI_CONFIGURATION = "get_wifi_configuration"
    SET_WIFI_CONFIGURATION = "set_wifi_configuration"
    GET_COMFORT = "get_comfort"
    LIST_KEYS = "list_keys"
    LIST_MAINTENANCE = "list_maintenance"
    LIST_MAINTENANCE_HISTORY = "list_maintenance_history"
    LIST_BATTERY_REPLACEMENTS = "list_battery_replacements"
    LIST_ROUTINES = "list_routines"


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

WRITE_ACTIONS = frozenset({
    ManagementAction.RENAME_DEVICE, ManagementAction.SET_SENSOR_MODES,
    ManagementAction.SET_DEVICE_CHIME, ManagementAction.SET_ENTRY_EXIT_DELAYS,
    ManagementAction.SET_WIFI_CONFIGURATION,
})

LEGACY_PANELS = frozenset({"SDVFAST", "SDVFSW"})
PARTITION_PANELS = frozenset({
    "SDVECUW", "SDVECUD", "SDVECU", "SDVECU-W", "SDVECU-D", "MODPRO",
})


@dataclass(frozen=True)
class ManagementContext:
    """Current authorization and capabilities for one installation."""

    installation_id: str
    panel: str
    capabilities: str
    services: Mapping[str, Mapping[str, Any]]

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
        return cls(installation_id, panel, capabilities, active_services)

    def supports(self, action: ManagementAction, device: InventoryDevice | None) -> bool:
        """Check positive entitlements before using a management operation."""
        if action in DEVICE_ACTIONS:
            if (
                device is None or not device.code or not device.active
                or self.panel not in LEGACY_PANELS or "508" not in self.services
            ):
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
        if action is ManagementAction.GET_ENTRY_EXIT_DELAYS:
            return self.panel in LEGACY_PANELS | PARTITION_PANELS and bool(
                {"403", "511"} & self.services.keys()
            )
        if action in (ManagementAction.GET_WIFI_CONFIGURATION, ManagementAction.SET_WIFI_CONFIGURATION):
            return self.panel in LEGACY_PANELS | PARTITION_PANELS and "509" in self.services
        service = {
            ManagementAction.LIST_KEYS: "40",
            ManagementAction.LIST_BATTERY_REPLACEMENTS: "66",
            ManagementAction.GET_COMFORT: "68",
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
        """Use the verified legacy options or the service's complete overrides."""
        attributes = self.attributes("511")
        if not attributes:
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
class SensorModes:
    """Independent partial-mode participation for a legacy sensor."""

    partial_day: bool
    partial_night: bool

    def response(self) -> dict[str, bool]:
        return {"partial_day": self.partial_day, "partial_night": self.partial_night, "total": True}


@dataclass(frozen=True)
class WifiNetwork:
    """Network credentials scoped to a single private management flow."""

    ssid: str
    passphrase: str = field(repr=False)

    def __post_init__(self) -> None:
        if (
            not self.ssid.strip() or not self.ssid.isprintable()
            or len(self.ssid.encode("utf-8")) > 32
        ):
            raise ValueError("Invalid Wi-Fi network name")
        if not (
            re.fullmatch(r"[ -~]{8,63}", self.passphrase)
            or re.fullmatch(r"[a-fA-F0-9]{64}", self.passphrase)
        ):
            raise ValueError("Invalid WPA2 passphrase")
