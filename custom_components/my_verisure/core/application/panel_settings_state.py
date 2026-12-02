"""Session-scoped per-resource panel delay observations and intent confirmation.

Generated with ha-integration@aurora-smart-home v1.1.0
https://github.com/tonylofgren/aurora-smart-home
"""

from __future__ import annotations

from collections.abc import Mapping
from copy import deepcopy
from dataclasses import dataclass
from hashlib import sha256
import json
import math
from typing import Any

from .management import LEGACY_PANELS, PARTITION_PANELS, ManagementAction as A, ManagementContext, ManagementError, valid_partition_id
from .panel_delay_change import LEGACY_DELAY_FIELDS, PARTITION_DELAY_FIELDS, LegacyDelayChange, PartitionDelayEdit

DELAY_ACTIONS = frozenset({A.GET_ENTRY_EXIT_DELAYS, A.SET_ENTRY_EXIT_DELAYS, A.SET_PARTITION_DELAYS})


def _time(value: Any) -> int | None:
    if value is not None and (type(value) is not int or not 0 <= value <= 9999):
        raise ManagementError("Verisure returned invalid panel times")
    return value


def _options(value: Any) -> dict[str, list[int]] | None:
    if value is None:
        return None
    if not isinstance(value, Mapping) or set(value) != {"entry", "exit"}:
        raise ManagementError("Verisure returned invalid panel time choices")
    result = {}
    for direction in ("entry", "exit"):
        choices = value[direction]
        if (
            not isinstance(choices, list) or len(choices) > 10000
            or any(type(item) is not int or not 0 <= item <= 9999 for item in choices)
            or len(set(choices)) != len(choices)
        ):
            raise ManagementError("Verisure returned invalid panel time choices")
        result[direction] = sorted(choices)
    return result


def panel_resource_reference(installation: str, panel: str, partition: str | None = None, mode: str | None = None) -> str:
    return "panel_" + sha256(json.dumps((installation, panel, partition, mode)).encode()).hexdigest()


def _label(value: Any, fallback: str) -> str:
    return value.strip() if isinstance(value, str) and value.strip() and len(value) <= 128 and value.isprintable() else fallback


def _descriptor(installation: str, panel: str, partition: str | None = None, mode: str | None = None) -> dict[str, Any]:
    return {"reference": panel_resource_reference(installation, panel, partition, mode),
            "kind": "legacy" if partition is None else "partitioned",
            "partition_id": partition, "mode_id": mode, "partition_name": partition, "mode_label": mode}


def _read_resources(installation: str, panel: str, response: Mapping[str, Any]) -> tuple[list[dict[str, Any]], dict[str, list[int]] | None]:
    if panel in LEGACY_PANELS:
        if set(response) != {*LEGACY_DELAY_FIELDS, "write_options"}:
            raise ManagementError("Verisure returned incomplete panel times")
        return [{**_descriptor(installation, panel), "values": {field: _time(response[field]) for field in LEGACY_DELAY_FIELDS}}], _options(response["write_options"])
    if "partitions" not in response or set(response) - {"partitions", "write_options"}:
        raise ManagementError("Verisure returned invalid partition settings")
    partitions = response["partitions"]
    if not isinstance(partitions, list) or len(partitions) > 512:
        raise ManagementError("Verisure returned invalid partition settings")
    rows: list[dict[str, Any]] = []
    partition_ids: set[str] = set()
    for partition in partitions:
        if not isinstance(partition, Mapping) or not isinstance(pid := partition.get("id"), str) or not valid_partition_id(pid) or pid in partition_ids:
            raise ManagementError("Verisure returned ambiguous partitions")
        partition_ids.add(pid)
        modes = partition.get("modes")
        if not isinstance(modes, list) or len(modes) > 512:
            raise ManagementError("Verisure returned invalid partition modes")
        mode_ids = set()
        for mode in modes:
            if not isinstance(mode, Mapping) or not isinstance(mid := mode.get("id"), str) or not valid_partition_id(mid) or mid in mode_ids:
                raise ManagementError("Verisure returned ambiguous partition modes")
            mode_ids.add(mid)
            if len(rows) >= 512:
                raise ManagementError("Verisure returned too many partition modes")
            rows.append({**_descriptor(installation, panel, pid, mid),
                         "partition_name": _label(partition.get("name"), pid), "mode_label": _label(mode.get("label"), mid),
                         "values": {"entry_time": _time(mode.get("entryTime")), "exit_time": _time(mode.get("exitTime"))}})
    return rows, _options(response.get("write_options"))


def _empty(state: str = "unknown", previous: Mapping[str, Any] | None = None) -> dict[str, Any]:
    return {"state": state, "value": None, "source": None, "observed_at": None, "expires_at": None,
            "last_confirmed": previous.get("last_confirmed") if previous is not None else None}


def _observed(value: int | None, source: str, previous: Mapping[str, Any], now: float, wall: float) -> dict[str, Any]:
    return {"state": "unknown" if value is None else "confirmed", "value": value, "source": source,
            "observed_at": wall, "expires_at": now + 300,
            "last_confirmed": previous["last_confirmed"] if value is None else {"value": value, "source": source, "observed_at": wall}}


def _public(observation: Mapping[str, Any]) -> dict[str, Any]:
    return {key: deepcopy(value) for key, value in observation.items() if key != "expires_at"}


@dataclass(frozen=True, repr=False)
class PanelSettingsIntent:
    scope: tuple[str, str, str]
    action: A
    reference: str | None
    desired: tuple[tuple[str, Any], ...]
    options: tuple[tuple[str, tuple[int, ...]], ...]


class PanelSettingsState:
    """One entry's bounded panel settings; no network, HA or persistence."""

    def __init__(self) -> None:
        self._scope: tuple[str, str, str] | None = None
        self._records: dict[str, dict[str, Any]] = {}
        self._options: dict[str, list[int]] | None = None
        self._pending: PanelSettingsIntent | None = None
        self._read = _empty()
        self.revision = 0

    def clear(self) -> None:
        if self._scope is not None or self._records or self._pending is not None:
            self.revision += 1
        self._scope = None
        self._records.clear()
        self._options = None
        self._pending = None
        self._read = _empty()

    def synchronize(self, installation: object, panel: object, session: object) -> bool:
        valid = (isinstance(installation, str) and 0 < len(installation) <= 128
                 and isinstance(panel, str) and panel in LEGACY_PANELS | PARTITION_PANELS
                 and isinstance(session, str) and 0 < len(session) <= 1024)
        scope = (str(installation), str(panel), str(session)) if valid else None
        if scope != self._scope or not valid:
            self.clear()
            self._scope = scope
        return valid

    def begin(self, context: ManagementContext, session: object, action: A, desired: Mapping[str, Any]) -> PanelSettingsIntent:
        if not isinstance(action, A) or action not in DELAY_ACTIONS or not context.supports(action, None) or not self.synchronize(context.installation_id, context.panel, session):
            raise ManagementError("Panel settings scope is unavailable")
        assert self._scope is not None
        options = _options(context.delay_options())
        assert options is not None
        reference = None
        wanted: tuple[tuple[str, Any], ...] = ()
        descriptor = None
        if action is A.GET_ENTRY_EXIT_DELAYS:
            if desired:
                raise ManagementError("Unsupported panel read fields")
        elif action is A.SET_ENTRY_EXIT_DELAYS:
            wanted = LegacyDelayChange.parse(context, desired).desired
            descriptor = _descriptor(context.installation_id, context.panel)
        else:
            edit = PartitionDelayEdit.parse(context, desired)
            values = dict(edit.expected or ())
            values.update({field: desired[field] for field in PARTITION_DELAY_FIELDS if field in desired})
            wanted = tuple({"partition_id": edit.change.partition_id, "mode_id": edit.change.mode_id, **values}.items())
            descriptor = _descriptor(context.installation_id, context.panel, edit.change.partition_id, edit.change.mode_id)
        if self._pending is not None:
            self.fail(self._pending)
        if descriptor is not None:
            reference = descriptor["reference"]
            fields = LEGACY_DELAY_FIELDS if action is A.SET_ENTRY_EXIT_DELAYS else PARTITION_DELAY_FIELDS
            self._records.setdefault(reference, {**descriptor, "settings": {field: _empty() for field in fields}})
        token = PanelSettingsIntent(self._scope, action, reference, wanted, tuple((key, tuple(value)) for key, value in options.items()))
        for row in self._targets(token):
            row["settings"] = {field: _empty("pending", observation) for field, observation in row["settings"].items()}
        if action is A.GET_ENTRY_EXIT_DELAYS:
            self._read = _empty("pending", self._read)
        self._pending = token
        self.revision += 1
        return token

    def _targets(self, token: PanelSettingsIntent) -> list[dict[str, Any]]:
        return list(self._records.values()) if token.reference is None else [self._records[token.reference]]

    def _current(self, token: PanelSettingsIntent) -> bool:
        return self._pending is token and self._scope == token.scope

    def fail(self, token: PanelSettingsIntent) -> bool:
        if not self._current(token):
            return False
        for row in self._targets(token):
            for observation in row["settings"].values():
                observation["state"] = "unconfirmed"
        if token.action is A.GET_ENTRY_EXIT_DELAYS:
            self._read["state"] = "unconfirmed"
        self._pending = None
        self.revision += 1
        return True

    def confirm(self, token: PanelSettingsIntent, result: Mapping[str, Any], *, now: float, observed_at: float) -> bool:
        if not self._current(token):
            return False
        try:
            if any(type(value) not in (int, float) or not math.isfinite(value) or value < 0 for value in (now, observed_at)) or not isinstance(result, Mapping):
                raise ManagementError("Panel observation is unavailable")
            installation, panel, _ = token.scope
            source = "panel_configuration" if panel in LEGACY_PANELS else "alarm_partitions"
            options = {key: list(value) for key, value in token.options}
            if token.action is A.GET_ENTRY_EXIT_DELAYS:
                rows, offered = _read_resources(installation, panel, result)
            elif token.action is A.SET_ENTRY_EXIT_DELAYS:
                if dict(token.desired) != result:
                    raise ManagementError("Panel result does not match the edit")
                rows, offered = _read_resources(installation, panel, {**result, "write_options": options})
            else:
                wanted = dict(token.desired)
                if set(result) != {"partition_id", "mode_id", *PARTITION_DELAY_FIELDS} or any(result[key] != value for key, value in wanted.items()):
                    raise ManagementError("Partition result does not match the edit")
                assert token.reference is not None
                existing = self._records[token.reference]
                rows = [{key: value for key, value in existing.items() if key != "settings"}]
                rows[0]["values"] = {field: _time(result[field]) for field in PARTITION_DELAY_FIELDS}
                offered = options
            fresh = {}
            for row in rows:
                reference = row["reference"]
                old = self._records.get(reference, {}).get("settings", {})
                fresh[reference] = {key: value for key, value in row.items() if key != "values"}
                fresh[reference]["settings"] = {field: _observed(value, source, old.get(field, _empty()), now, observed_at) for field, value in row["values"].items()}
            if token.action is A.GET_ENTRY_EXIT_DELAYS:
                self._records = fresh
            else:
                self._records.update(fresh)
            if token.action is not A.SET_PARTITION_DELAYS:
                self._read = _observed(len(rows), source, self._read, now, observed_at)
            self._options = offered
            self._pending = None
            self.revision += 1
            return True
        except ManagementError:
            self.fail(token)
            return False

    def expire(self, *, now: float) -> None:
        for observation in [self._read, *(item for row in self._records.values() for item in row["settings"].values())]:
            if observation["expires_at"] is not None and now >= observation["expires_at"]:
                observation.update(state="stale", value=None, expires_at=None)
                self.revision += 1

    def next_expiry(self) -> float | None:
        deadlines = [item["expires_at"] for item in [self._read, *(item for row in self._records.values() for item in row["settings"].values())] if item["expires_at"] is not None]
        return min(deadlines) if deadlines else None

    def view(self, installation: object, panel: object, session: object, *, now: float) -> dict[str, Any]:
        self.synchronize(installation, panel, session)
        self.expire(now=now)
        kind = None if self._scope is None else "legacy" if self._scope[1] in LEGACY_PANELS else "partitioned"
        return {"kind": kind, "read": _public(self._read), "write_options": deepcopy(self._options),
                "resources": [{**{key: deepcopy(value) for key, value in row.items() if key != "settings"},
                               "settings": {field: _public(value) for field, value in row["settings"].items()}}
                              for row in self._records.values()]}
