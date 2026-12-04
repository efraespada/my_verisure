"""Transient, scoped observations for shared device management controls.

Generated with ha-integration@aurora-smart-home v1.1.0
https://github.com/tonylofgren/aurora-smart-home
"""

from __future__ import annotations

from collections.abc import Mapping
from copy import deepcopy
from dataclasses import dataclass
import re
from typing import Any

from .device_inventory import InventoryDevice, physical_inventory, physical_reference
from .management import ManagementAction as A, ManagementError, validate_alias

_FIELDS = {
    A.RENAME_DEVICE: ("alias",), A.SET_DEVICE_CHIME: ("chime",),
    A.GET_SENSOR_MODES: ("partial_day", "partial_night", "total"),
    A.SET_SENSOR_MODES: ("partial_day", "partial_night", "total"),
}


def _desired(action: A, values: Mapping[str, Any]) -> dict[str, Any]:
    valid = False
    if action is A.RENAME_DEVICE:
        if set(values) == {"alias"} and isinstance(values["alias"], str):
            try:
                validate_alias(values["alias"])
                valid = True
            except ValueError:
                pass
    elif action is A.SET_DEVICE_CHIME:
        valid = set(values) == {"enabled"} and type(values["enabled"]) is bool
    elif action is A.GET_SENSOR_MODES:
        valid = not values
    else:
        valid = bool(values) and not set(values) - {"partial_day", "partial_night"} and all(type(v) is bool for v in values.values())
    if not valid:
        raise ManagementError("Invalid device management intent")
    return dict(values)


@dataclass(frozen=True, repr=False)
class DeviceIntent:
    """An in-memory single-use intent; its private material is not repr output."""

    reference: str
    action: A
    session: str
    desired: tuple[tuple[str, Any], ...]


def _result(intent: DeviceIntent, result: Mapping[str, Any]) -> dict[str, Any] | None:
    desired = dict(intent.desired)
    if intent.action is A.RENAME_DEVICE:
        return {"alias": result["alias"]} if set(result) == {"alias"} and result["alias"] == desired["alias"] else None
    if intent.action is A.SET_DEVICE_CHIME:
        return {"chime": result["enabled"]} if set(result) == {"enabled"} and type(result["enabled"]) is bool and result["enabled"] is desired["enabled"] else None
    if set(result) != {"partial_day", "partial_night", "total"} or any(v is not None and type(v) is not bool for v in result.values()):
        return None
    if result["total"] is False:
        return None
    if intent.action is A.SET_SENSOR_MODES and (
        any(type(v) is not bool for v in result.values()) or result["total"] is not True
        or any(result[k] is not value for k, value in desired.items())
    ):
        return None
    return dict(result)


class DeviceManagementState:
    """Bounded observations, isolated by session and single-use intent identity."""

    def __init__(self) -> None:
        self._session: str | None = None
        self._records: dict[str, dict[str, dict[str, Any]]] = {}
        self._pending: dict[str, DeviceIntent] = {}
        self.revision = 0

    def clear(self) -> None:
        if self._records or self._pending or self._session is not None:
            self.revision += 1
        self._records.clear()
        self._pending.clear()
        self._session = None

    def synchronize(self, session: object) -> bool:
        valid = isinstance(session, str) and 0 < len(session) <= 1024
        if session != self._session or not valid:
            self.clear()
            self._session = session if isinstance(session, str) and valid else None
        return valid

    def begin(self, reference: str, action: A, desired: Mapping[str, Any], session: str | None) -> DeviceIntent:
        if not isinstance(action, A) or action not in _FIELDS or not isinstance(reference, str) or not re.fullmatch(r"physical_[a-f0-9]{64}", reference) or not self.synchronize(session):
            raise ManagementError("Device management scope is unavailable")
        assert isinstance(session, str)
        token = DeviceIntent(reference, action, session, tuple(_desired(action, desired).items()))
        if reference not in self._records and len(self._records) >= 512:
            oldest = next(iter(self._records))
            self._records.pop(oldest)
            self._pending.pop(oldest, None)
        self._pending[reference] = token
        fields = self._records.setdefault(reference, {})
        for field in _FIELDS[action]:
            previous = fields.get(field, {}).get("last_confirmed")
            fields[field] = {"state": "pending", "value": None, "source": None, "observed_at": None, "expires_at": None, "last_confirmed": previous}
        return token

    def _current(self, intent: DeviceIntent) -> bool:
        return self._session == intent.session and self._pending.get(intent.reference) is intent

    def fail(self, intent: DeviceIntent) -> bool:
        if not self._current(intent):
            return False
        self._pending.pop(intent.reference)
        for field in _FIELDS[intent.action]:
            self._records[intent.reference][field]["state"] = "unconfirmed"
        return True

    def confirm(self, intent: DeviceIntent, result: Mapping[str, Any], *, now: float, observed_at: float) -> bool:
        if not self._current(intent):
            return False
        values = _result(intent, result) if isinstance(result, Mapping) else None
        if values is None:
            self.fail(intent)
            return False
        self._pending.pop(intent.reference)
        source = "device_program" if intent.action in {A.GET_SENSOR_MODES, A.SET_SENSOR_MODES} else (
            "inventory" if intent.action is A.RENAME_DEVICE else "panel_confirmation"
        )
        for field, value in values.items():
            previous = self._records[intent.reference][field].get("last_confirmed")
            self._records[intent.reference][field] = {
                "state": "unknown" if value is None else "confirmed", "value": value,
                "source": source, "observed_at": observed_at,
                "expires_at": None if field == "alias" else now + 300,
                "last_confirmed": previous if value is None else {"value": value, "source": source, "observed_at": observed_at},
            }
        return True

    def expire(self, *, now: float) -> None:
        for record in self._records.values():
            for value in record.values():
                deadline = value["expires_at"]
                if deadline is not None and now >= deadline:
                    value.update(state="stale", value=None, expires_at=None)
                    self.revision += 1

    def next_expiry(self) -> float | None:
        deadlines = [v["expires_at"] for record in self._records.values() for v in record.values() if v["expires_at"] is not None]
        return min(deadlines) if deadlines else None

    def view(self, reference: str, session: str | None, *, now: float) -> dict[str, Any]:
        self.synchronize(session)
        self.expire(now=now)
        return {field: {k: deepcopy(v) for k, v in observation.items() if k != "expires_at"}
                for field, observation in self._records.get(reference, {}).items()}

    def reconcile_aliases(self, snapshot: Mapping[str, Any], entry_id: str, installation_id: str, session: str | None, *, observed_at: float) -> None:
        self.synchronize(session)
        inventory = {physical_reference(entry_id, installation_id, item): item for item in physical_inventory(snapshot, installation_id)}
        for reference in tuple(self._records):
            device = inventory.get(reference)
            if device is None:
                self._records.pop(reference)
                self._pending.pop(reference, None)
            elif "alias" in self._records[reference]:
                pending = self._pending.get(reference)
                if pending is not None and pending.action is A.RENAME_DEVICE:
                    self._pending.pop(reference)
                alias = device.alias if device.alias is not None and len(device.alias) <= 128 and device.alias.isprintable() else None
                self._records[reference]["alias"] = {
                    "state": "confirmed" if alias is not None else "unknown", "value": alias,
                    "source": "inventory", "observed_at": observed_at, "expires_at": None,
                    "last_confirmed": self._records[reference]["alias"].get("last_confirmed") if alias is None else {"value": alias, "source": "inventory", "observed_at": observed_at},
                }


def merge_confirmed_alias(snapshot: Mapping[str, Any], installation_id: str, device: InventoryDevice, alias: str) -> dict[str, Any] | None:
    """Copy the exact resource, never redirect an update to an ambiguous row."""
    inventory = physical_inventory(snapshot, installation_id)
    if not device.code or sum(record.identity == device.identity and record.code == device.code for record in inventory) != 1 or sum(record.code == device.code for record in inventory) != 1:
        return None
    detail = snapshot["detailed_installation"]
    installation = detail["installation"]
    rows = [
        {**row, "name": alias} if isinstance(row, Mapping) and (
            row.get("id_service"), row.get("type"), row.get("id")
        ) == device.identity else row
        for row in installation["devices"]
    ]
    return {**snapshot, "detailed_installation": {**detail, "installation": {**installation, "devices": rows}}}
