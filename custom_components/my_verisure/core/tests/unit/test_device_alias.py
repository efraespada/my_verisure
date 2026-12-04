"""Verify exact physical alias attribution from a scoped wire roster."""

from dataclasses import replace

import pytest

from custom_components.my_verisure.core.application.device_alias import observed_device_alias
from custom_components.my_verisure.core.application.device_inventory import InventoryDevice
from custom_components.my_verisure.core.application.management import ManagementError

_DEVICE = InventoryDevice(("1", "YP", "target"), "YP", "Previous", "06", True)
_ROW = {"idService": "1", "type": "YP", "id": "target", "code": "06", "name": " Remote name "}


def test_alias_projection_uses_exact_verisure_identity_and_preserves_returned_text():
    unrelated = {"idService": "2", "type": "MG", "id": "other", "code": "07", "name": "Other"}
    assert observed_device_alias({"devices": [unrelated] * 255 + [_ROW]}, _DEVICE) == " Remote name "


@pytest.mark.parametrize("rows", [
    None, {}, [], [None], [_ROW] * 257, [_ROW, dict(_ROW)],
    [_ROW, {**_ROW, "id": "replacement"}], [_ROW, {**_ROW, "code": "05"}],
    [{**_ROW, "idService": "2"}], [{**_ROW, "type": "YR"}],
    [{**_ROW, "name": None}], [{**_ROW, "name": " "}], [{**_ROW, "name": "x" * 129}],
    [{**_ROW, "name": "A\nB"}],
])
def test_unresolved_or_invalid_inventory_cannot_confirm_an_alias(rows):
    with pytest.raises(ManagementError, match="could not be verified"):
        observed_device_alias({"devices": rows}, _DEVICE)


def test_absent_code_cannot_authorize_an_alias():
    with pytest.raises(ManagementError, match="could not be verified"):
        observed_device_alias({"devices": [_ROW]}, replace(_DEVICE, code=None))
