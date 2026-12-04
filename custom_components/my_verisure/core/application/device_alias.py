"""Verify physical identity and alias using a fresh provider device list."""

from collections.abc import Mapping

from .device_inventory import InventoryDevice
from .management import ManagementError

DEVICE_ALIAS_UNAVAILABLE = "Verisure's current device alias could not be verified"
DEVICE_ALIAS_CONFLICT = "The device alias changed in Verisure; refresh the inventory before editing"
DEVICE_ALIAS_UNCONFIRMED = "Verisure has not confirmed the device alias in a fresh inventory; check the current value before retrying"


def observed_device_alias(payload: Mapping[str, object], device: InventoryDevice) -> str:
    """Resolve the mutation's device code to the same registered physical identity."""
    rows = payload.get("devices")
    if not device.code or not isinstance(rows, list) or len(rows) > 256:
        raise ManagementError(DEVICE_ALIAS_UNAVAILABLE)
    target: Mapping[str, object] | None = None
    for row in rows:
        if not isinstance(row, Mapping):
            raise ManagementError(DEVICE_ALIAS_UNAVAILABLE)
        same_identity = (row.get("idService"), row.get("type"), row.get("id")) == device.identity
        same_code = row.get("code") == device.code
        if not same_identity and not same_code:
            continue
        if not (same_identity and same_code) or target is not None:
            raise ManagementError(DEVICE_ALIAS_UNAVAILABLE)
        target = row
    alias = target.get("name") if target is not None else None
    if not isinstance(alias, str) or not alias.strip() or len(alias) > 128 or not alias.isprintable():
        raise ManagementError(DEVICE_ALIAS_UNAVAILABLE)
    return alias
