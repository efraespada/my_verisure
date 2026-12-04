"""Verify provider selectors, physical target binding and private timeline output."""

# flake8: noqa: F811
from dataclasses import replace
from unittest.mock import Mock

import pytest

from custom_components.my_verisure.core.api.access_keys import key_activity_target, keyring_inventory
from custom_components.my_verisure.core.application.key_activity import KeyActivityPage
from custom_components.my_verisure.core.application.management import ManagementError
from custom_components.my_verisure.core.application.management_access import ManagementVerificationRequired
from .test_keyring_projection import key
from .test_management_client import context, transport  # noqa:F401
from .test_protected_key_activation import denial, open_scope, stall_request


@pytest.fixture
def entitled(context):
    return replace(context, services={**context.services, "506": {}})


def tracked(**changes):
    return key(**({"controlled": True, "lostKey": False} | changes))


def event(**changes):
    return {"alias": "Invented event", "keyname": "Invented old label", "type": "41", "signalType": 41,
            "time": "2026-03-01 09:00:00", "idSignal": "invented-signal", **changes}


def reference(row):
    return keyring_inventory("installation", [row])[0].identity


@pytest.mark.parametrize("values", [
    {"alias": "foreign"}, {"offset": False, "cursor": "f" * 64}, {"offset": 0, "cursor": "a" * 64},
    {"offset": 10020, "cursor": "a" * 64}, {"offset": 31, "cursor": "a" * 64},
    {"offset": 30, "cursor": 1}, {"offset": 30, "cursor": "tampered"},
])
def test_cursor_parameter_is_exact(values):
    with pytest.raises(ManagementError):
        KeyActivityPage.parse(values)


@pytest.mark.parametrize("changes, other", [
    ({"activate": False}, None), ({"controlled": None}, None), ({"lostKey": True}, None),
    ({"alias": None}, None), ({"alias": " "}, None), ({"alias": "a" * 129}, None), ({"alias": "abc\n"}, None),
    ({}, tracked(lix="different", alias="INVENTED OLD LABEL")),
    ({"lixCu": "cu", "serialNumber": "serial"}, tracked(alias="Different", lixCu="other", serialNumber="other")),
])
def test_unknown_or_ambiguous_key_cannot_supply_history_target(changes, other):
    row = tracked(**changes)
    rows = [row] if other is None else [row, other]
    assert not keyring_inventory("installation", rows, activity=True)[0].can_read_activity
    with pytest.raises(ManagementError):
        key_activity_target("installation", rows, reference(row))


async def test_fixed_legacy_selectors_and_local_attribution_never_publish_raw_key_fields(transport, entitled):
    client, calls, replies, _ = transport
    target = tracked()
    same = event()
    mixed = [same, same, event(keyname="other"), event(keyname=None), event(type=501), event(type=True),
             event(type="outside"), event(type=2, alias="Another event", idSignal="other-signal")]
    replies.extend([{"keysList": [target]}, {"reg": mixed}])
    result = await client.key_activity(entitled, open_scope(entitled), reference(target), KeyActivityPage.parse({}), Mock())
    assert [item["title"] for item in result["items"]] == ["Invented event", "Another event"]
    assert result["unattributed"] == 5 and result["next"] is None
    assert set(result["items"][0]) == {"kind", "reference", "title", "signal_type", "occurred_at"}
    assert "invented-signal" not in repr(result) and "synthetic-slot" not in repr(result)
    assert [(kind, root) for kind, root, _ in calls] == [("query", "xSKeys"), ("query", "xSActV2")]
    assert calls[-1][2] == {"numinst": "installation", "panel": "SDVFAST", "lix": "synthetic-slot",
                            "alias": "Invented old label", "offset": 0, "numRows": 30, "timeFilter": "LASTMONTH",
                            "singleActivityFilter": [1, 2, 7, 8, 41, 42, 202, 203, 204, 205]}


async def test_continuation_rechecks_alias_target_and_session(transport, entitled):
    client, calls, replies, _ = transport
    key_row = tracked()
    scope = open_scope(entitled)
    replies.extend([{"keysList": [key_row]}, {"reg": [event(keyname="someone else")] * 30}])
    result = await client.key_activity(entitled, scope, reference(key_row), KeyActivityPage.parse({}), Mock())
    assert not result["items"] and result["unattributed"] == 30
    continuation = KeyActivityPage.parse(result["next"])
    replies.extend([{"keysList": [key_row]}, {"reg": [event()]}])
    result = await client.key_activity(entitled, scope, reference(key_row), continuation, Mock())
    assert result["offset"] == 30 and calls[-1][2]["offset"] == 30
    replies.append({"keysList": [tracked(alias="renamed")]})
    with pytest.raises(ManagementError):
        await client.key_activity(entitled, scope, reference(key_row), continuation, Mock())
    assert calls[-1][1] == "xSKeys"
    address = key_activity_target(entitled.installation_id, [key_row], reference(key_row))
    assert address.next_cursor(scope.binding, 9990) is None
    with pytest.raises(ManagementError):
        address.require_cursor("other-session", continuation.offset, continuation.cursor)


@pytest.mark.parametrize("data", [None, {}, {"reg": [event()] * 31}, {"reg": [None]}])
def test_unverified_activity_payloads_fail_closed(entitled, data):
    row = tracked()
    target = key_activity_target(entitled.installation_id, [row], reference(row))
    with pytest.raises(ManagementError):
        KeyActivityPage.parse({}).project(target, data, installation=entitled.installation_id, binding="invented")


@pytest.mark.parametrize("missing", ["506", "40", "panel"])
async def test_ineligible_installations_make_no_requests(entitled, transport, missing):
    client, calls, _, _ = transport
    scope = open_scope(entitled)
    context = (replace(entitled, panel="SDVECU") if missing == "panel"
               else replace(entitled, services={name: data for name, data in entitled.services.items() if name != missing}))
    with pytest.raises(ManagementError):
        await client.key_activity(context, scope, "f" * 64, KeyActivityPage.parse({}), Mock())
    assert not calls


@pytest.mark.parametrize("phase", ["unresolved", "bad_roster", "verification", "timeout", "errors", "nonmapping"])
async def test_activity_stops_without_fallback_or_sms(transport, entitled, monkeypatch, phase):
    client, calls, replies, _ = transport
    row = tracked()
    if phase == "bad_roster":
        replies.append([])
    elif phase == "verification":
        blocked = denial()
        blocked["data"] = {"xSActV2": None}
        blocked["errors"][0]["path"] = ["xSActV2"]
        replies.extend([{"keysList": [row]}, blocked])
    elif phase == "unresolved":
        replies.append({"keysList": []})
    elif phase == "timeout":
        stall_request(client, monkeypatch, lambda _: True)
    elif phase == "nonmapping":
        async def missing(*_):
            return None

        monkeypatch.setattr(client, "_execute_query_direct", missing)
    else:
        replies.extend([{"keysList": [row]}, {"data": {"xSActV2": {"reg": []}}, "errors": [{"message": "invented"}]}])
    error = ManagementVerificationRequired if phase == "verification" else ManagementError
    with pytest.raises(error):
        await client.key_activity(entitled, open_scope(entitled), reference(row), KeyActivityPage.parse({}), Mock())
    assert all(kind == "query" and root in {"xSKeys", "xSActV2"} for kind, root, _ in calls)
