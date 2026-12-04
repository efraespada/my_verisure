"""Keyring identity is distinct from the edit reference used to save an alias."""

# flake8: noqa: F811
from dataclasses import replace

import pytest

from custom_components.my_verisure.core.api.access_keys import keyring_inventory
from custom_components.my_verisure.core.application.management import ManagementAction, ManagementError
from .test_management_client import context, transport  # noqa:F401


def key(**changes):
    return {
        "alias": "Invented old label", "keyType": "1", "activate": True, "controlled": False,
        "lix": "synthetic-slot", "lixCu": None, "serialNumber": None, "workOrder": "synthetic-order",
        "armType": None, "user": None, "sendEmail": False, "sendPush": True, **changes,
    }


def test_legacy_name_and_order_changes_preserve_device_identity():
    old = key()
    other = key(lix="second-slot", activate=False, alias=None)
    first = keyring_inventory("installation", [old, other])
    latest = keyring_inventory("installation", [other, {**old, "alias": "New label"}])
    assert first[0].identity == latest[1].identity
    assert first[0].edit_ref != latest[1].edit_ref
    assert first[1].identity == latest[0].identity
    assert first[1].edit_ref is None
    assert first[0].identity != keyring_inventory("other", [old])[0].identity


def test_ambiguous_positions_never_authorize_native_devices():
    first, second = keyring_inventory("installation", [key(), key(alias="Different")])
    assert first.identity is second.identity is first.edit_ref is second.edit_ref is None


def test_projection_contains_no_raw_provider_identity():
    (result,) = keyring_inventory("installation", [key(lixCu="synthetic-cu", serialNumber="synthetic-serial")])
    assert result.identity and result.edit_ref
    assert result.active is True
    assert 'synthetic-serial' not in repr(result)


@pytest.mark.parametrize("changes", [
    {"keyType": None}, {"keyType": "future"}, {"lix": None}, {"workOrder": None},
    {"lixCu": "unconfirmed-cu"}, {"serialNumber": "unconfirmed-serial"},
])
def test_missing_or_unrecognized_identity_remains_readable_without_a_target(changes):
    (row,) = keyring_inventory("installation", [key(**changes)])
    assert row.identity is row.edit_ref is None
    assert row.alias == "Invented old label"


def test_duplicate_hardware_and_partial_flags_cannot_supply_edit_authority():
    hardware = key(lixCu="synthetic-cu", serialNumber="synthetic-serial")
    rows = [hardware, hardware, key(lix="different", alias="\n", activate=None, sendEmail=None),
            key(lix="third", alias="Unreadable settings", sendEmail=None)]
    first, second, third, fourth = keyring_inventory("installation", rows)
    assert first.identity is second.identity is None
    assert third.identity and third.edit_ref is third.alias is third.active is None
    assert fourth.identity and fourth.edit_ref is None


@pytest.mark.parametrize("rows", [None, {}, [False], [{}] * 257])
async def test_private_provider_projection_rejects_malformed_rosters(transport, context, rows):
    client, calls, replies, _ = transport
    replies.append({"keysList": rows})
    with pytest.raises(ManagementError):
        await client.execute(ManagementAction.LIST_KEYRING, context, None, {})
    assert len(calls) == 1 and calls[0][1] == "xSKeys"


@pytest.mark.parametrize("panel", ["SDVFAST", "SDVECU"])
async def test_private_inventory_reuses_one_authorized_wire_read_and_drops_raw_identifiers(transport, context, panel):
    client, calls, replies, _ = transport
    replies.append({"keysList": [key()]})
    result = await client.execute(ManagementAction.LIST_KEYRING, replace(context, panel=panel), None, {})
    assert calls == [("query", "xSKeys", {"numinst": "installation", "panel": panel})]
    assert result["items"][0]["edit_ref"] and result["items"][0]["identity"]
    assert "synthetic-slot" not in repr(result) and "synthetic-order" not in repr(result)


def test_activation_availability_keeps_ineligible_keys_readable():
    rows = [
        key(lix="active", lixCu="a-cu", serialNumber="a-serial", lostKey=False),
        key(lix="assigned", lixCu="b-cu", serialNumber="b-serial", activate=False, lostKey=False, user={"idUser": "synthetic-user"}),
        key(lix="unassigned", lixCu="c-cu", serialNumber="c-serial", activate=False, lostKey=False),
        key(lix="lost", lixCu="d-cu", serialNumber="d-serial", lostKey=True),
        key(lix="legacy", lostKey=False),
        key(lix="duplicate", lixCu="a-cu", serialNumber="a-serial", lostKey=False),
    ]
    assert [row.can_change_activation for row in keyring_inventory("test", rows, activation=True)] == [
        False, True, False, False, False, False,
    ]
    assert keyring_inventory("test", rows[:1], activation=True)[0].can_change_activation
