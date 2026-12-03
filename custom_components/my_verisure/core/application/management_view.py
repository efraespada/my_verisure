"""Bounded capability projections shared by management presentation adapters.

Generated with ha-integration@aurora-smart-home v1.1.0
https://github.com/tonylofgren/aurora-smart-home
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping
import re
from typing import Any

from .device_inventory import physical_inventory, physical_reference
from .contact_states import contact_targets
from .management import (
    DEVICE_ACTIONS, LEGACY_PANELS, PARTITION_PANELS, PRIVATE_ACTIONS,
    ManagementAction, ManagementContext, ManagementError, RoutineKind,
)
from .protected_codewords import codewords_available
from .protected_user_pin import user_pin_available
from .protected_key_activation import key_activation_available
from .key_activity import key_activity_available
from . import key_tracking as key_tracking_policy
from .trusted_terminals import terminals_available
from .protected_visits import visits_available
from .protected_batteries import batteries_available


def _context(
    snapshot: Mapping[str, Any] | None, installation_id: str,
    panel: str | None, capabilities: object,
) -> ManagementContext | None:
    if panel is None or not isinstance(capabilities, str) or not capabilities.strip():
        return None
    try:
        return ManagementContext.from_snapshot(snapshot or {}, installation_id, panel, capabilities)
    except ManagementError:
        return None


def _alias(value: str | None) -> str | None:
    if value is None or len(value) > 128 or not value.isprintable():
        return None
    return value


def management_view(
    snapshot: Mapping[str, Any] | None, *, entry_id: str, installation_id: str,
    panel: object, capabilities: object, enabled: object, fresh: object,
) -> dict[str, Any]:
    """Project cached data without provider IDs or executable uncertain actions."""
    known_panel = panel if isinstance(panel, str) and panel in LEGACY_PANELS | PARTITION_PANELS else None
    context = _context(snapshot, installation_id, known_panel, capabilities)
    reason = None
    if enabled is not True:
        reason = "management_disabled"
    elif fresh is not True:
        reason = "stale"
    elif context is None:
        reason = "capabilities_unavailable"

    records = physical_inventory(snapshot, installation_id)
    if len(records) > 512:
        records = ()
        reason = "inventory_unavailable"
    codes = Counter(record.code for record in records)
    devices = []
    for record in records:
        actions = []
        if reason is None and codes[record.code] == 1:
            assert context is not None
            actions = sorted(action.value for action in DEVICE_ACTIONS if context.supports(action, record))
        devices.append({
            "reference": physical_reference(entry_id, installation_id, record),
            "alias": _alias(record.alias),
            "family": record.family if re.fullmatch(r"[A-Z0-9_]{1,16}", record.family) else "Unknown",
            "active": record.active,
            "actions": actions,
        })

    installation_actions = []
    if reason is None:
        assert context is not None
        installation_actions = sorted(
            action.value for action in ManagementAction
            if action not in DEVICE_ACTIONS | PRIVATE_ACTIONS and context.supports(action, None)
            and (action is not ManagementAction.GET_CONTACT_STATES or contact_targets(entry_id, installation_id, records))
        )
    return {
        "management_enabled": enabled is True,
        "reason": reason,
        "panel": known_panel,
        "actions": installation_actions,
        "routine_sources": [kind.value for kind in RoutineKind if context.supports_routines(kind)] if reason is None and context is not None else [],
        "private_actions": (["set_wifi_configuration"] if reason is None and context is not None
            and context.supports(ManagementAction.SET_WIFI_CONFIGURATION, None) else [])
            + (["codewords"] if reason is None and codewords_available(context) else [])
            + (["user_pin_read"] if reason is None and user_pin_available(context) else [])
            + (["key_activation"] + (["key_assignment"] if context.panel in PARTITION_PANELS else [])
               if reason is None and context is not None and key_activation_available(context) else [])
            + (["key_activity"] if reason is None and context is not None and key_activity_available(context) else [])
            + (["key_tracking"] if reason is None and context is not None and key_tracking_policy.key_tracking_followup(context) is not None else [])
            + (["terminals"] if reason is None and terminals_available(context) else [])
            + (["visits"] if reason is None and visits_available(context) else [])
            + (["batteries"] if reason is None and batteries_available(context) else [])
            + (["visits_manage"] if reason is None and visits_available(context)
               and context is not None and context.supports(ManagementAction.SCHEDULE_MAINTENANCE, None) else []),
        "delay_write_options": context.delay_options() if context is not None and (
            "set_entry_exit_delays" in installation_actions or "set_partition_delays" in installation_actions
        ) else None,
        "devices": devices,
    }
