"""Use ordinary panel connectivity to admit a scoped Wi-Fi measurement."""

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from hashlib import sha256
import json
from typing import Any, Literal, Protocol, TypedDict

from .management import LEGACY_PANELS, ManagementAction, ManagementContext, ManagementError
from .panel_observation import panel_snapshot_context, take_panel_sample

WIFI_SIGNAL_UNAVAILABLE = "The Verisure panel Wi-Fi signal is unavailable"
_LEVELS = {"1": 1, "2": 2, "3": 3, "4": 4}


class WifiConnectionSample(TypedDict):
    connected: bool
    observed_at: float


def wifi_connection_sample(connected: object, observed_at: float) -> WifiConnectionSample | None:
    return {"connected": connected, "observed_at": observed_at} if type(connected) is bool else None


def with_panel_wifi(data: dict[str, Any], sample: WifiConnectionSample | None) -> dict[str, Any]:
    return {**data, "panel_wifi": sample} if sample is not None else data


@dataclass(frozen=True, repr=False)
class WifiSignalScope:
    binding: str
    legacy: bool
    revision: int

    @classmethod
    def open(cls, context: ManagementContext, session: object, revision: int) -> "WifiSignalScope":
        if (not context.supports(ManagementAction.GET_WIFI_CONFIGURATION, None) or not context.capabilities
                or not isinstance(session, str) or not session):
            raise ManagementError(WIFI_SIGNAL_UNAVAILABLE)
        material = ("wifi-signal-v1", context.installation_id, context.panel, context.capabilities, session, revision)
        return cls(sha256(json.dumps(material).encode()).hexdigest(), context.panel in LEGACY_PANELS, revision)

    def require_context(self, context: ManagementContext, session: object) -> None:
        if self != self.open(context, session, self.revision):
            raise ManagementError(WIFI_SIGNAL_UNAVAILABLE)


@dataclass(frozen=True, repr=False)
class WifiConnectionReceipt:
    scope: WifiSignalScope
    observed_at: float

    def admits(self, scope: WifiSignalScope, now: float, valid_for: float) -> bool:
        return self.scope == scope and 0 <= now - self.observed_at < valid_for


def bind_wifi_connection(snapshot: dict[str, Any], installation_id: str, session: object, revision: int) -> None:
    """Keep only a confirmed current connection, with its original receipt and network revision."""
    snapshot.pop("panel_wifi_receipt", None)
    sample = take_panel_sample(snapshot, "panel_wifi")
    if not isinstance(sample, Mapping) or set(sample) != {"connected", "observed_at"} or sample["connected"] is not True:
        return
    observed = sample["observed_at"]
    if type(observed) not in (int, float) or not 0 <= observed <= 2**53 - 1:
        return
    context = panel_snapshot_context(snapshot, installation_id)
    if context is None:
        return
    try:
        scope = WifiSignalScope.open(context, session, revision)
    except ManagementError:
        return
    snapshot["panel_wifi_receipt"] = WifiConnectionReceipt(scope, observed)


class WifiSignal(TypedDict):
    state: Literal["measured", "disconnected", "unknown"]
    level: int | None


def wifi_signal(result: Mapping[str, object], scope: WifiSignalScope) -> WifiSignal:
    """Use the official four-level scale and the FAST router presence check."""
    status = result.get("status")
    router = result.get("connectedToRouter")
    if status == "0" or scope.legacy and router is False:
        return {"state": "disconnected", "level": None}
    if isinstance(status, str) and status in _LEVELS and (not scope.legacy or router is True):
        return {"state": "measured", "level": _LEVELS[status]}
    return {"state": "unknown", "level": None}


class WifiSignalRepository(Protocol):
    async def wifi_signal(
        self, context: ManagementContext, scope: WifiSignalScope, guard: Callable[[], None],
    ) -> WifiSignal:
        ...
