"""Project current panel power without another request or a stored session secret."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from hashlib import sha256
import json
from typing import Any, Literal, TypedDict, cast

from .management import LEGACY_PANELS, PARTITION_PANELS, ManagementContext, ManagementError


POWER_UNAVAILABLE = "The Verisure panel power status is unavailable"
PowerState = Literal["mains", "restored", "battery", "no_mains"]
_POWER: dict[str, PowerState] = {"P": "mains", "R": "restored", "W": "battery", "N": "no_mains"}


class PanelPowerSample(TypedDict):
    power: PowerState
    observed_at: float


def panel_power_sample(value: object, now: float) -> PanelPowerSample | None:
    """Use only the official status codes and the time when HA received them."""
    state = _POWER.get(value) if isinstance(value, str) else None
    return {"power": state, "observed_at": now} if state is not None else None


def with_panel_power(data: dict[str, Any], power: PanelPowerSample | None) -> dict[str, Any]:
    """Preserve the alarm result when the provider did not report power."""
    return {**data, "panel_power": power} if power is not None else data


def panel_power_scope(context: ManagementContext, session: object) -> str | None:
    if (context.panel not in LEGACY_PANELS | PARTITION_PANELS or "97" not in context.services
            or not context.capabilities or not isinstance(session, str) or not session):
        return None
    material = ("panel-power-v1", context.installation_id, context.panel, context.capabilities, session)
    return sha256(json.dumps(material).encode()).hexdigest()


@dataclass(frozen=True, repr=False)
class PanelPowerReceipt:
    scope: str
    power: PowerState
    observed_at: float


def _snapshot_scope(snapshot: dict[str, Any], installation_id: str, session: object) -> str | None:
    detail = snapshot.get("detailed_installation")
    installation = detail.get("installation") if isinstance(detail, Mapping) else None
    if not isinstance(installation, Mapping):
        return None
    panel, capabilities = installation.get("panel"), installation.get("capabilities")
    if not isinstance(panel, str) or not isinstance(capabilities, str):
        return None
    try:
        context = ManagementContext.from_snapshot(snapshot, installation_id, panel, capabilities)
    except ManagementError:
        return None
    return panel_power_scope(context, session)


def bind_panel_power(snapshot: dict[str, Any], installation_id: str, session: object) -> None:
    """Move the optional diagnostic out of the alarm zones of an accepted read."""
    snapshot.pop("panel_power_receipt", None)
    alarm = snapshot.get("alarm_status")
    if not isinstance(alarm, Mapping):
        return
    zones = alarm.get("data")
    if not isinstance(zones, Mapping) or "panel_power" not in zones:
        return
    data = dict(zones)
    sample = data.pop("panel_power")
    snapshot["alarm_status"] = {**alarm, "data": data}
    if not isinstance(sample, Mapping) or set(sample) != {"power", "observed_at"}:
        return
    value, observed = sample["power"], sample["observed_at"]
    if (not isinstance(value, str) or value not in _POWER.values()
            or type(observed) not in (int, float) or not 0 <= observed <= 2**53 - 1):
        return
    scope = _snapshot_scope(snapshot, installation_id, session)
    if scope is not None:
        snapshot["panel_power_receipt"] = PanelPowerReceipt(scope, cast(PowerState, value), observed)


def panel_power_view(receipt: object, scope: str | None, now: float, valid_for: float) -> dict[str, str | float]:
    """Show a current receipt only while it belongs to the same eligible session."""
    if scope is None:
        return {}
    if not isinstance(receipt, PanelPowerReceipt) or receipt.scope != scope:
        return {"state": "unknown"}
    if not 0 <= now - receipt.observed_at < valid_for:
        return {"state": "stale"}
    return {"state": "reported", "power": receipt.power, "observed_at": receipt.observed_at,
            "expires_at": receipt.observed_at + valid_for}
