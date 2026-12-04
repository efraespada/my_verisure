"""Take private samples out of alarm zones and identify their owner context."""

from collections.abc import Mapping
from typing import Any

from .management import ManagementContext, ManagementError


def take_panel_sample(snapshot: dict[str, Any], key: str) -> object:
    alarm = snapshot.get("alarm_status")
    if not isinstance(alarm, Mapping):
        return None
    zones = alarm.get("data")
    if not isinstance(zones, Mapping) or key not in zones:
        return None
    data = dict(zones)
    sample = data.pop(key)
    snapshot["alarm_status"] = {**alarm, "data": data}
    return sample


def panel_snapshot_context(snapshot: dict[str, Any], installation_id: str) -> ManagementContext | None:
    detail = snapshot.get("detailed_installation")
    installation = detail.get("installation") if isinstance(detail, Mapping) else None
    if not isinstance(installation, Mapping):
        return None
    panel, capabilities = installation.get("panel"), installation.get("capabilities")
    if not isinstance(panel, str) or not isinstance(capabilities, str):
        return None
    try:
        return ManagementContext.from_snapshot(snapshot, installation_id, panel, capabilities)
    except ManagementError:
        return None
