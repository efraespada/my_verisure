"""Project short-lived panel exceptions from an accepted alarm status read."""

from dataclasses import dataclass
from hashlib import sha256
import json
import re
from typing import Any, Literal, NamedTuple, TypedDict
from unicodedata import category

from .management import LEGACY_PANELS, PARTITION_PANELS, ManagementContext
from .panel_observation import panel_snapshot_context, take_panel_sample

PANEL_EXCEPTIONS_UNAVAILABLE = "The Verisure panel exceptions are unavailable"
_LIMIT = 128
_SAMPLE = "panel_exceptions"
PANEL_EXCEPTIONS_RECEIPT = "panel_exceptions_receipt"
ExceptionKind = Literal["open_zone", "tamper", "low_battery", "ac_fault", "supervision", "battery_fault", "unknown"]
_KINDS: dict[str, ExceptionKind] = {
    "0": "open_zone", "1": "tamper", "2": "low_battery", "3": "ac_fault", "4": "supervision", "5": "battery_fault",
    "61303": "open_zone", "alarm-manager.usm3": "open_zone",
}


class _ExceptionRow(NamedTuple):
    kind: ExceptionKind
    alias: str | None
    device_type: str | None


class PanelExceptionsSample(NamedTuple):
    rows: tuple[_ExceptionRow, ...]
    incomplete: bool
    observed_at: float


class PanelExceptionView(TypedDict):
    kind: ExceptionKind
    alias: str | None
    device_type: str | None


class _PanelExceptionsUnavailable(TypedDict):
    state: Literal["unknown", "stale"]


class _PanelExceptionsReported(TypedDict):
    state: Literal["reported"]
    alerts: list[PanelExceptionView]
    incomplete: bool
    observed_at: float
    expires_at: float


PanelExceptionsView = _PanelExceptionsReported | _PanelExceptionsUnavailable


def _read_alias(value: object) -> str | None:
    if (isinstance(value, str) and 0 < len(value) <= _LIMIT and value.strip()
            and all(category(char)[0] != "C" and (char == " " or not char.isspace()) for char in value)):
        return value
    return None


def panel_exceptions_sample(value: object, now: float) -> PanelExceptionsSample | None:
    """Keep unknown codes as alerts and mark missing rows as incomplete."""
    if not isinstance(value, list):
        return None
    rows: list[_ExceptionRow] = []
    incomplete = len(value) > _LIMIT
    for row in value[:_LIMIT]:
        if not isinstance(row, dict) or "status" not in row:
            incomplete = True
            continue
        code = row["status"]
        if isinstance(code, dict):
            code = code.get("code")
            kind = _KINDS[code] if code in ("61303", "alarm-manager.usm3") else "unknown"
        else:
            kind = _KINDS.get(code, "unknown") if isinstance(code, str) and len(code) == 1 else "unknown"
        family = row.get("deviceType")
        rows.append(_ExceptionRow(kind, _read_alias(row.get("alias")),
                                  family if isinstance(family, str) and re.fullmatch(r"[A-Z0-9]{1,6}", family) else None))
    return PanelExceptionsSample(tuple(rows), incomplete, now)


def with_panel_exceptions(data: dict[str, Any], sample: PanelExceptionsSample | None) -> dict[str, Any]:
    return {**data, _SAMPLE: sample} if sample is not None else data


def panel_exceptions_scope(context: ManagementContext, session: object) -> str | None:
    if (context.panel not in LEGACY_PANELS | PARTITION_PANELS or "97" not in context.services
            or not context.capabilities or not isinstance(session, str) or not session):
        return None
    material = ("panel-exceptions-v1", context.installation_id, context.panel, context.capabilities, session)
    return sha256(json.dumps(material).encode()).hexdigest()


@dataclass(frozen=True, repr=False)
class PanelExceptionsReceipt:
    scope: str
    sample: PanelExceptionsSample


def bind_panel_exceptions(snapshot: dict[str, Any], installation_id: str, session: object) -> None:
    """Strip private observations from alarm zones before publishing them."""
    snapshot.pop(PANEL_EXCEPTIONS_RECEIPT, None)
    sample = take_panel_sample(snapshot, _SAMPLE)
    if not isinstance(sample, PanelExceptionsSample):
        return
    context = panel_snapshot_context(snapshot, installation_id)
    scope = panel_exceptions_scope(context, session) if context is not None else None
    if scope is not None:
        snapshot[PANEL_EXCEPTIONS_RECEIPT] = PanelExceptionsReceipt(scope, sample)


def panel_exceptions_view(receipt: object, scope: str, now: float, valid_for: float) -> PanelExceptionsView:
    if not isinstance(receipt, PanelExceptionsReceipt) or receipt.scope != scope:
        return {"state": "unknown"}
    sample = receipt.sample
    if not 0 <= now - sample.observed_at < valid_for:
        return {"state": "stale"}
    return {
        "state": "reported",
        "alerts": [{"kind": row.kind, "alias": row.alias, "device_type": row.device_type} for row in sample.rows],
        "incomplete": sample.incomplete,
        "observed_at": sample.observed_at,
        "expires_at": sample.observed_at + valid_for,
    }
