"""Authenticated installation management using the existing provider admission gate."""

from __future__ import annotations

import asyncio
from collections.abc import Mapping
import math
from typing import Any

from ..application.device_inventory import InventoryDevice
from ..application.exceptions import (
    MyVerisureAuthenticationError, MyVerisureServiceBlockedError,
)
from ..application.management import (
    DEVICE_ACTIONS, LEGACY_PANELS, ManagementAction, ManagementContext, ManagementError, RoutineKind,
    SensorModes, validate_alias,
    validate_delays, WifiNetwork,
)
from . import management_queries as q
from .base_client import BaseClient


_POLL_SECONDS = 5
_MAX_POLLS = 12
_OPERATION_SECONDS = 65
_WIFI_LEGACY_SETTLE_SECONDS = 15
_WIFI_CU_SETTLE_SECONDS = 7
_DELAY_FIELDS = {
    "entry_time_total": "entryTimeF",
    "exit_time_total": "exitTimeF",
    "entry_time_partial": "entryTimeP",
    "exit_time_partial": "exitTimeP",
}
_DELAY_VARIABLES = ("delayEnter", "delayExit", "delayEnterPartial", "delayExitPartial")
_SUPPORTED_MODES = frozenset({"TOTAL", "PARTIALDAY", "PARTIALNIGHT"})
_MAX_ROWS = 256
_UNCONFIRMED = "Verisure has not confirmed the operation. Check the current setting before repeating it."


def _records(value: object) -> list[dict[str, Any]]:
    """Bound collection data and require shaped rows."""
    if (
        not isinstance(value, list) or len(value) > _MAX_ROWS
        or any(not isinstance(item, dict) for item in value)
    ):
        raise ManagementError("Verisure returned an invalid management list")
    return value


def _scalar(value: object) -> bool:
    return (
        type(value) in (bool, int) or isinstance(value, float) and math.isfinite(value)
        or isinstance(value, str) and len(value) <= 128
    )


def _fields(row: Mapping[str, Any], names: tuple[str, ...]) -> dict[str, Any]:
    """Project only known short scalar values, preserving explicit false and null."""
    return {name: row[name] for name in names if name in row and (
        row[name] is None or _scalar(row[name])
    )}


def _schedule(row: Mapping[str, Any]) -> dict[str, Any]:
    result = _fields(row, (
        "description", "startDate", "endDate", "time", "repeat", "active", "alarmType", "action",
    ))
    days = row.get("days")
    if isinstance(days, list) and len(days) <= 7 and all(_scalar(day) for day in days):
        result["days"] = days
    return result


def _participation(payload: Mapping[str, Any]) -> SensorModes:
    modes = payload.get("armModes")
    if (
        not isinstance(modes, list) or not 1 <= len(modes) <= len(_SUPPORTED_MODES)
        or any(not isinstance(mode, str) or mode not in _SUPPORTED_MODES for mode in modes)
        or len(set(modes)) != len(modes) or "TOTAL" not in modes
    ):
        raise ManagementError("Sensor participation has an unrecognized format")
    return SensorModes("PARTIALDAY" in modes, "PARTIALNIGHT" in modes)


class ManagementClient(BaseClient):
    """Own management wire formats and a bounded confirmation workflow."""

    _next_management_request = 0.0

    async def execute(
        self, action: ManagementAction, context: ManagementContext,
        device: InventoryDevice | None, values: Mapping[str, Any],
    ) -> dict[str, Any]:
        """Run one provider operation for a validated installation."""
        if (action in DEVICE_ACTIONS) != (device is not None) or not context.supports(action, device):
            raise ManagementError("This management action is unavailable for the selected device or panel")
        token, session = self._get_current_credentials()
        headers = self._get_session_headers(session, token)
        headers.update({
            "numinst": context.installation_id,
            "panel": context.panel,
            "x-capabilities": context.capabilities,
        })
        try:
            async with asyncio.timeout(_OPERATION_SECONDS):
                return await self._execute(action, context, device, values, headers, token, session["user"])
        except (MyVerisureAuthenticationError, MyVerisureServiceBlockedError):
            raise
        except TimeoutError:
            raise ManagementError(_UNCONFIRMED) from None

    async def _execute(
        self, action: ManagementAction, context: ManagementContext,
        device: InventoryDevice | None, values: Mapping[str, Any],
        headers: dict[str, str], token: str | None, user: str,
    ) -> dict[str, Any]:
        request = _ManagementRequest(self, headers, token, context)
        if device is not None:
            return await self._device_action(request, action, device, values)
        if action in (ManagementAction.GET_ENTRY_EXIT_DELAYS, ManagementAction.SET_ENTRY_EXIT_DELAYS):
            return await self._delays(request, context, action, values, user)
        if action is ManagementAction.GET_WIFI_CONFIGURATION:
            ssid = await self._wifi_ssid(request, context)
            return {"ssid": ssid.strip().rstrip("+")}
        if action is ManagementAction.SET_WIFI_CONFIGURATION:
            await self._set_wifi(request, context, values["network"])
            return {"confirmed": True}
        if action is ManagementAction.GET_COMFORT:
            return await self._comfort(request)
        if action is ManagementAction.LIST_ROUTINES:
            return await self._routines(request, context, RoutineKind(values.get("variant", "legacy")))

        query, collection, fields = {
            ManagementAction.LIST_KEYS: (q.KEYS, "keysList", ("alias", "keyType", "activate", "controlled")),
            ManagementAction.LIST_MAINTENANCE: (
                q.MAINTENANCE, "maintenances", ("date", "slot", "duration", "type", "suspended"),
            ),
            ManagementAction.LIST_MAINTENANCE_HISTORY: (
                q.MAINTENANCE_HISTORY, "maintenances", ("date", "callType"),
            ),
            ManagementAction.LIST_BATTERY_REPLACEMENTS: (
                q.BATTERIES, "DIYList", ("alias", "state", "remainingDays"),
            ),
        }[action]
        result = await request.read(query, expect_result=query is not q.KEYS)
        rows = _records(result.get(collection))
        return {"items": [_fields(row, fields) for row in rows]}

    async def _routines(
        self, request: _ManagementRequest, context: ManagementContext, kind: RoutineKind,
    ) -> dict[str, Any]:
        if not context.supports_routines(kind):
            raise ManagementError("The selected routines source is unavailable")
        if kind is RoutineKind.SMART:
            payload = await request.read(q.ROUTINES)
            items = []
            for row in _records(payload.get("scheduledTasks")):
                item = _fields(row, ("smartRoutineType", "schedulerType", "active"))
                for key in ("schedulerInfo", "reminderInfo"):
                    if isinstance(info := row.get(key), dict):
                        item[key] = _schedule(info)
                items.append(item)
            return {"items": items}
        query = {
            RoutineKind.LEGACY: q.LEGACY_ROUTINES,
            RoutineKind.REMINDERS: q.REMINDERS,
            RoutineKind.DOOR_LOCK: q.DOOR_LOCK_SCHEDULES,
        }[kind]
        payload = await request.read(query, expect_result=False)
        return {"items": [_schedule(row) for row in _records(payload.get("scheduleList"))]}

    async def _wifi_ssid(self, request: _ManagementRequest, context: ManagementContext) -> str:
        if context.panel in LEGACY_PANELS:
            result = await request.complete(q.LEGACY_WIFI_CONFIG, q.LEGACY_WIFI_CONFIG_STATUS)
        else:
            result = await request.read(q.WIFI_CONFIG)
        wifi = result.get("wifi")
        ssid = wifi.get("ssid") if isinstance(wifi, dict) else None
        if not isinstance(ssid, str) or len(ssid) > 128:
            raise ManagementError("Verisure did not report the configured Wi-Fi network")
        return ssid

    async def _set_wifi(
        self, request: _ManagementRequest, context: ManagementContext, network: WifiNetwork,
    ) -> None:
        if context.panel in LEGACY_PANELS:
            settings = {"ssid": network.ssid, "encryption": "WPA2"}
            await request.complete(q.SET_WIFI_LEGACY, q.SET_WIFI_LEGACY_STATUS, input=settings)
            await request.complete(
                q.SET_WIFI_LEGACY, q.SET_WIFI_LEGACY_STATUS,
                input={**settings, "password": network.passphrase},
            )
            await asyncio.sleep(_WIFI_LEGACY_SETTLE_SECONDS)
        else:
            await request.complete(
                q.SET_WIFI_CU, q.SET_WIFI_CU_STATUS,
                input={"ssid": network.ssid, "password": network.passphrase},
            )
            await asyncio.sleep(_WIFI_CU_SETTLE_SECONDS)
        reported = await self._wifi_ssid(request, context)
        if reported != network.ssid and (
            network.ssid.endswith("+") or reported.strip().rstrip("+") != network.ssid
        ):
            raise ManagementError(_UNCONFIRMED)

    async def _comfort(self, request: _ManagementRequest) -> dict[str, Any]:
        payload = await request.read(q.COMFORT)
        devices = payload.get("devices")
        forecast = payload.get("forecast")
        if devices is None and not isinstance(forecast, dict):
            raise ManagementError("Verisure returned no comfort data")
        readings = None
        if devices is not None:
            readings = []
            for device in _records(devices):
                result = _fields(device, ("alias",))
                status = device.get("status")
                if isinstance(status, dict):
                    result.update({
                        key: value for key, value in _fields(
                            status, ("temperature", "humidity", "airQualityCode"),
                        ).items() if value != -9999
                    })
                readings.append(result)
        weather = None
        if isinstance(forecast, dict):
            weather = _fields(forecast, ("currentHum", "currentTemp", "forecastCode"))
            if (days := forecast.get("forecastedDays")) is not None:
                weather["days"] = [
                    _fields(day, ("date", "forecastCode", "maxTemp", "minTemp"))
                    for day in _records(days)
                ]
        return {"devices": readings, "forecast": weather}

    async def _device_action(
        self, request: _ManagementRequest, action: ManagementAction,
        device: InventoryDevice, values: Mapping[str, Any],
    ) -> dict[str, Any]:
        if action is ManagementAction.RENAME_DEVICE:
            alias = validate_alias(values["alias"])
            await request.complete(q.RENAME, q.RENAME_STATUS, device=device.code, type=device.family, alias=alias)
            return {"alias": alias}
        if action is ManagementAction.SET_DEVICE_CHIME:
            await request.complete(
                q.SET_CHIME, q.SET_CHIME_STATUS, device=device.code,
                action="ACTIVATE" if values["enabled"] else "DEACTIVATE",
            )
            return {"enabled": values["enabled"]}
        current = _participation(await request.complete(q.SENSOR_MODES, q.SENSOR_MODES_STATUS, code=device.code))
        if action is ManagementAction.GET_SENSOR_MODES:
            return current.response()
        desired = SensorModes(
            values.get("partial_day", current.partial_day),
            values.get("partial_night", current.partial_night),
        )
        if desired != current:
            modes = ["ARM_TOTAL"]
            if desired.partial_day:
                modes.append("ARM_DAY")
            if desired.partial_night:
                modes.append("ARM_NIGHT")
            observed = _participation(await request.complete(
                q.SET_SENSOR_MODES, q.SET_SENSOR_MODES_STATUS, code=device.code, armModes=modes,
            ))
            if observed != desired:
                raise ManagementError(_UNCONFIRMED)
        return desired.response()

    async def _delays(
        self, request: _ManagementRequest, context: ManagementContext,
        action: ManagementAction, values: Mapping[str, Any], user: str,
    ) -> dict[str, Any]:
        if action is ManagementAction.SET_ENTRY_EXIT_DELAYS:
            validate_delays(context, values)
            variables = dict(zip(_DELAY_VARIABLES, (values[field] for field in _DELAY_FIELDS), strict=True))
            await request.complete(q.SET_LEGACY_DELAYS, q.SET_LEGACY_DELAYS_STATUS, **variables)
            return {field: values[field] for field in _DELAY_FIELDS}
        if context.panel not in LEGACY_PANELS:
            result = await request.read(q.PARTITION_DELAYS, user=user)
            contents = []
            for partition in _records(result.get("alarmPartitions")):
                projection = _fields(partition, ("id", "name"))
                projection["modes"] = [
                    _fields(mode, ("id", "label", "entryTime", "exitTime"))
                    for mode in _records(partition.get("armModes"))
                ]
                contents.append(projection)
            return {"partitions": contents}
        result = await request.complete(q.LEGACY_DELAYS, q.LEGACY_DELAYS_STATUS, user=user)
        modes = result.get("alarmModes")
        if not isinstance(modes, dict) or any(
            key not in modes or modes[key] is not None and type(modes[key]) is not int
            for key in _DELAY_FIELDS.values()
        ):
            raise ManagementError("Verisure returned invalid panel times")
        return {
            **{name: modes[key] for name, key in _DELAY_FIELDS.items()},
            "write_options": context.delay_options() if "511" in context.services else None,
        }


class _ManagementRequest:
    """Bind the entire dialogue to one session and pace its HTTP requests."""

    def __init__(
        self, client: ManagementClient, headers: dict[str, str], token: str | None,
        context: ManagementContext,
    ) -> None:
        self._client = client
        self._headers = headers
        self._token = token
        self._context = context

    async def _send(self, query: q.Query, values: Mapping[str, Any]) -> dict[str, Any]:
        loop = asyncio.get_running_loop()
        remaining = self._client._next_management_request - loop.time()
        if remaining > 0:
            await asyncio.sleep(remaining)
        if self._client._get_current_credentials()[0] != self._token:
            raise MyVerisureAuthenticationError("Verisure session changed during management")
        variables = {"numinst": self._context.installation_id, "panel": self._context.panel, **values}
        declared = {field.split(":")[0] for field in query.declarations.split(", ")}
        try:
            payload = await self._client._execute_query_direct(
                query.document, {key: value for key, value in variables.items() if key in declared},
                self._headers,
            )
        finally:
            self._client._next_management_request = loop.time() + _POLL_SECONDS
        if self._client._get_current_credentials()[0] != self._token:
            raise MyVerisureAuthenticationError("Verisure session changed during management")
        data = payload.get("data") if isinstance(payload, dict) and "errors" not in payload else None
        result = data.get(query.root) if isinstance(data, dict) else None
        if not isinstance(result, dict):
            raise ManagementError(_UNCONFIRMED)
        return result

    async def read(self, query: q.Query, *, expect_result: bool = True, **values: Any) -> dict[str, Any]:
        payload = await self._send(query, values)
        if expect_result and payload.get("res") != "OK":
            raise ManagementError(_UNCONFIRMED)
        return payload

    async def complete(self, query: q.Query, status: q.Query, **values: Any) -> dict[str, Any]:
        initial = await self._send(query, values)
        reference = initial.get("referenceId")
        if initial.get("res") not in ("OK", "WAIT") or not isinstance(reference, str) or not 0 < len(reference) <= 256:
            raise ManagementError(_UNCONFIRMED)
        for counter in range(1, _MAX_POLLS + 1):
            result = await self._send(status, {**values, "referenceId": reference, "counter": counter})
            if result.get("res") == "OK":
                return result
            if result.get("res") != "WAIT":
                break
        raise ManagementError(_UNCONFIRMED)
