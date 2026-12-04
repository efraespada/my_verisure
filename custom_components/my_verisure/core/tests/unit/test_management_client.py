"""Contract tests for installation management with synthetic provider responses."""

import asyncio
from copy import deepcopy
from dataclasses import replace
import json
import re
from unittest.mock import AsyncMock, Mock

import pytest

from custom_components.my_verisure.core.api import management_client
from custom_components.my_verisure.core.api.management_client import ManagementClient
from custom_components.my_verisure.core.application.device_inventory import InventoryDevice
from custom_components.my_verisure.core.application.exceptions import (
    MyVerisureAuthenticationError, MyVerisureError, MyVerisureServiceBlockedError,
)
from custom_components.my_verisure.core.application.key_rename import KeyRenameVerificationRequired
from custom_components.my_verisure.core.application.management import ManagementAction, ManagementContext
from custom_components.my_verisure.core.application.management_access import ManagementVerificationRequired
from custom_components.my_verisure.core.tests.unit.test_inbox_read_state_client import challenge
from custom_components.my_verisure.core.tests.unit.test_legacy_program_activation import weekly_edit, weekly_program
from custom_components.my_verisure.core.tests.unit.test_legacy_program_membership import available_program_services, program_creation, roster
from custom_components.my_verisure.core.tests.unit.test_smart_routine_activation import smart_payload, smart_row


@pytest.fixture
def context():
    return ManagementContext("installation", "SDVFAST", "permissions", {
        "508": {"generic_config": {"attributes": [{"key": "DevicesPanelConfg", "value": "1"}]}},
        "511": {}, "509": {}, "66": {}, "40": {}, "60": {},
    })


@pytest.fixture
def sensor():
    return InventoryDevice(("1", "MG", "registry-id"), "MG", "Contact", "06", True)


def _alias_roster(name="Contact", **changes):
    return {"res": "OK", "devices": [
        {"idService": "1", "type": "MG", "id": "registry-id", "code": "06", "name": name, **changes},
    ]}


@pytest.fixture
def transport(monkeypatch):
    calls = []
    replies = []
    manager = Mock(hash_token="session", get_current_session_data=Mock(return_value={"user": "owner"}))

    async def execute(query, variables, headers, **options):
        before_send = options.pop("before_send", None)
        if before_send is not None:
            before_send()
        operation = re.match(r"(query|mutation) (\w+)\(", query)
        assert operation is not None
        kind, root = operation.groups()
        if root == "xSDeviceList":
            assert query == ("query xSDeviceList($numinst: String!, $panel: String!) { xSDeviceList(numinst: $numinst, panel: $panel) "
                             "{ res devices { id code name type idService } } }")
            assert options == {"response_limit": 128 * 1024}
        assert headers["numinst"] == "installation" and headers["x-capabilities"] == "permissions"
        calls.append((kind, root, deepcopy(variables)))
        reply = replies.pop(0)
        if isinstance(reply, BaseException):
            raise reply
        if isinstance(reply, dict) and "errors" in reply and "data" in reply:
            return reply
        return {"data": {root: reply}} if reply is not None else {"errors": [{"message": "secret"}]}

    monkeypatch.setattr(management_client, "_POLL_SECONDS", 0)
    client = ManagementClient(manager)
    monkeypatch.setattr(client, "_execute_query_direct", execute)
    return client, calls, replies, manager


@pytest.mark.parametrize(
    ("action", "values", "root", "expected", "payload"),
    [
        (ManagementAction.RENAME_DEVICE, {"alias": "Living Room"}, "xSUpdateDevice",
         {"device": "06", "type": "MG", "alias": "Living Room"}, {"alias": "Living Room"}),
        (ManagementAction.SET_DEVICE_CHIME, {"enabled": True}, "xSUpdateChime",
         {"device": "06", "action": "ACTIVATE"}, {"enabled": True}),
        (ManagementAction.SET_DEVICE_CHIME, {"enabled": False}, "xSUpdateChime",
         {"device": "06", "action": "DEACTIVATE"}, {"enabled": False}),
    ],
)
async def test_device_mutation_uses_provider_code_waits_and_does_not_repeat(
    transport, context, sensor, action, values, root, expected, payload,
):
    client, calls, replies, _ = transport
    alias_reads = action is ManagementAction.RENAME_DEVICE
    if alias_reads:
        replies.append(_alias_roster())
    replies.extend([{"res": "WAIT", "referenceId": "r"}, {"res": "WAIT"}, {"res": "OK"}])
    if alias_reads:
        replies.append(_alias_roster(values["alias"]))
    assert await client.execute(action, context, sensor, values) == payload
    status_scope = {} if alias_reads else {"panel": "SDVFAST"}
    roster = [("query", "xSDeviceList", {"numinst": "installation", "panel": "SDVFAST"})] if alias_reads else []
    assert calls == [
        *roster,
        ("mutation", root, {"numinst": "installation", "panel": "SDVFAST", **expected}),
        ("query", root + "Status", {"numinst": "installation", **status_scope, "referenceId": "r", "counter": 1}),
        ("query", root + "Status", {"numinst": "installation", **status_scope, "referenceId": "r", "counter": 2}),
        *roster,
    ]


@pytest.mark.parametrize("terminal", [{"res": "ERROR", "msg": "secret"}, None, {"res": "WAIT"}])
async def test_uncertain_write_is_never_replayed(transport, context, sensor, terminal, monkeypatch):
    monkeypatch.setattr(management_client, "_MAX_POLLS", 1)
    client, calls, replies, _ = transport
    replies.extend([_alias_roster(), {"res": "OK", "referenceId": "r"}, terminal])
    with pytest.raises(MyVerisureError, match="has not confirmed") as error:
        await client.execute(ManagementAction.RENAME_DEVICE, context, sensor, {"alias": "New"})
    assert "secret" not in str(error.value)
    assert [kind for kind, _, _ in calls] == ["query", "mutation", "query"]


@pytest.mark.parametrize(("current", "result"), [("New", {"alias": "New"}), ("Other", None), (None, None)])
async def test_device_alias_needs_a_matching_baseline_and_skips_a_same_value(transport, context, sensor, current, result):
    client, calls, replies, _ = transport
    replies.append(_alias_roster(current))
    if result is None:
        with pytest.raises(MyVerisureError, match="changed in Verisure|could not be verified"):
            await client.execute(ManagementAction.RENAME_DEVICE, context, sensor, {"alias": "New"})
    else:
        assert await client.execute(ManagementAction.RENAME_DEVICE, context, sensor, {"alias": "New"}) == result
    assert [root for _, root, _ in calls] == ["xSDeviceList"]


async def test_alias_readback_supports_a_legacy_snapshot_without_a_cached_name(transport, context, sensor):
    client, calls, replies, _ = transport
    replies.extend([_alias_roster(), {"res": "WAIT", "referenceId": "r"}, {"res": "OK"}, _alias_roster("New")])
    assert await client.execute(
        ManagementAction.RENAME_DEVICE, context, replace(sensor, alias=None), {"alias": "New"},
    ) == {"alias": "New"}
    assert [root for _, root, _ in calls] == ["xSDeviceList", "xSUpdateDevice", "xSUpdateDeviceStatus", "xSDeviceList"]


@pytest.mark.parametrize("observed", [_alias_roster(), _alias_roster("New", id="replacement"), {"res": "ERR"}])
async def test_successful_command_does_not_confirm_wrong_alias_or_device(transport, context, sensor, observed):
    client, calls, replies, _ = transport
    replies.extend([_alias_roster(), {"res": "OK", "referenceId": "r"}, {"res": "OK"}, observed])
    with pytest.raises(MyVerisureError, match="has not confirmed the device alias"):
        await client.execute(ManagementAction.RENAME_DEVICE, context, sensor, {"alias": "New"})
    assert [root for _, root, _ in calls] == ["xSDeviceList", "xSUpdateDevice", "xSUpdateDeviceStatus", "xSDeviceList"]


@pytest.mark.parametrize("phase", ["preflight", "submit", "status", "readback"])
async def test_alias_challenge_reports_the_accepted_phase_without_sending_sms(transport, context, sensor, phase):
    client, calls, replies, _ = transport
    stages = [
        ("preflight", "xSDeviceList", _alias_roster()),
        ("submit", "xSUpdateDevice", {"res": "WAIT", "referenceId": "r"}),
        ("status", "xSUpdateDeviceStatus", {"res": "OK"}),
        ("readback", "xSDeviceList", _alias_roster("New")),
    ]
    expected = []
    for step, root, result in stages:
        expected.append(root)
        if step == phase:
            replies.append(challenge(root=root))
            break
        replies.append(result)
    with pytest.raises(ManagementVerificationRequired) as caught:
        await client.execute(ManagementAction.RENAME_DEVICE, context, sensor, {"alias": "New"})
    assert caught.value.operation_accepted is (phase in {"status", "readback"})
    assert [root for _, root, _ in calls] == expected


@pytest.mark.parametrize("initial", [{}, {"res": "OK"}, {"res": "OK", "referenceId": ""}, {"res": "ERROR", "referenceId": "r"}])
async def test_rejects_unconfirmed_start(transport, context, sensor, initial):
    client, calls, replies, _ = transport
    replies.append(initial)
    with pytest.raises(MyVerisureError, match="has not confirmed"):
        await client.execute(ManagementAction.SET_DEVICE_CHIME, context, sensor, {"enabled": True})
    assert len(calls) == 1


async def test_session_change_stops_confirmation_without_switching_identity(transport, context, sensor):
    client, _, _, manager = transport
    manager.get_current_session_data.side_effect = [
        {"user": "owner"}, {"user": "owner"}, {"user": "someone else"},
    ]
    send = AsyncMock(side_effect=lambda *args, **_options: _change_session(manager, *args))
    client._execute_query_direct = send
    with pytest.raises(MyVerisureAuthenticationError, match="session changed"):
        await client.execute(ManagementAction.RENAME_DEVICE, context, sensor, {"alias": "New"})
    send.assert_awaited_once()


def _change_session(manager, *_):
    manager.hash_token = "new session"
    return {"data": {"xSUpdateDevice": {"res": "OK", "referenceId": "r"}}}


@pytest.mark.parametrize("action", [ManagementAction.GET_SENSOR_MODES, ManagementAction.SET_SENSOR_MODES])
async def test_sensor_modes_use_configuration_only_and_preserve_sibling(transport, context, sensor, action):
    client, calls, replies, _ = transport
    replies.extend([{"res": "OK", "referenceId": "r"}, {"res": "OK", "armModes": ["TOTAL", "PARTIALDAY"]}])
    update = action is ManagementAction.SET_SENSOR_MODES
    if update:
        replies.extend([
            {"res": "OK", "referenceId": "next"},
            {"res": "OK", "armModes": ["PARTIALNIGHT", "TOTAL", "PARTIALDAY"]},
        ])
    assert await client.execute(action, context, sensor, {"partial_night": True}) == {
        "total": True, "partial_day": True, "partial_night": update,
    }
    mutations = [(name, fields["armModes"]) for method, name, fields in calls if method == "mutation"]
    assert mutations == ([("xSUpdateDeviceProgram", ["ARM_TOTAL", "ARM_DAY", "ARM_NIGHT"])] if update else [])


@pytest.mark.parametrize(
    "start,change,finish,mutation",
    [
        (["TOTAL", "PARTIALDAY", "PARTIALNIGHT"], {"partial_day": False}, ["TOTAL", "PARTIALNIGHT"], ["ARM_TOTAL", "ARM_NIGHT"]),
        (["TOTAL", "PARTIALDAY"], {"partial_day": False}, ["TOTAL"], ["ARM_TOTAL"]),
        (["TOTAL"], {"partial_day": True}, ["TOTAL", "PARTIALDAY"], ["ARM_TOTAL", "ARM_DAY"]),
        (["TOTAL"], {"partial_day": False}, None, None),
    ],
)
async def test_sensor_mode_combinations_and_no_change(transport, context, sensor, start, change, finish, mutation):
    client, calls, replies, _ = transport
    replies.extend([{"res": "WAIT", "referenceId": "r"}, {"res": "OK", "armModes": start}])
    if finish:
        replies.extend([{"res": "WAIT", "referenceId": "r2"}, {"res": "OK", "armModes": finish}])
    await client.execute(ManagementAction.SET_SENSOR_MODES, context, sensor, change)
    assert [fields["armModes"] for kind, _, fields in calls if kind == "mutation"] == (
        [mutation] if mutation else []
    )


@pytest.mark.parametrize("modes", [None, [], ["PARTIALDAY"], ["TOTAL", "TOTAL"], ["TOTAL", "UNKNOWN"], ["TOTAL", {}]])
async def test_unknown_participation_fails_before_mutation(transport, context, sensor, modes):
    client, calls, replies, _ = transport
    replies.extend([{"res": "WAIT", "referenceId": "r"}, {"res": "OK", "armModes": modes}])
    with pytest.raises(MyVerisureError, match="unrecognized"):
        await client.execute(ManagementAction.SET_SENSOR_MODES, context, sensor, {"partial_day": True})
    assert all(kind == "query" for kind, _, _ in calls)


async def test_mismatched_confirmed_program_is_not_success(transport, context, sensor):
    client, _, replies, _ = transport
    replies.extend([
        {"res": "WAIT", "referenceId": "r"}, {"res": "OK", "armModes": ["TOTAL"]},
        {"res": "WAIT", "referenceId": "r2"}, {"res": "OK", "armModes": ["TOTAL"]},
    ])
    with pytest.raises(MyVerisureError, match="has not confirmed"):
        await client.execute(ManagementAction.SET_SENSOR_MODES, context, sensor, {"partial_night": True})


async def test_get_and_set_legacy_delays(transport, context):
    client, calls, replies, _ = transport
    replies.extend([
        {"res": "WAIT", "referenceId": "r"}, {"res": "OK", "alarmModes": {
            "entryTimeF": 30, "exitTimeF": 60, "entryTimeP": None, "exitTimeP": 90,
        }},
    ])
    current = await client.execute(ManagementAction.GET_ENTRY_EXIT_DELAYS, context, None, {})
    assert current == {
        "entry_time_total": 30, "exit_time_total": 60, "entry_time_partial": None,
        "exit_time_partial": 90, "write_options": {"entry": [30, 45, 60], "exit": [60, 75, 90, 120]},
    }
    assert calls[0][2]["user"] == calls[1][2]["user"] == "owner"
    values = {**current, "entry_time_partial": 45}
    values.pop("write_options")
    _queue_legacy_read(replies, {**values, "entry_time_partial": 30})
    replies.extend([{"res": "WAIT", "referenceId": "write"}, {"res": "OK"}])
    _queue_legacy_read(replies, values)
    result = await client.execute(ManagementAction.SET_ENTRY_EXIT_DELAYS, context, None, values)
    assert result == values
    assert calls[4] == ("mutation", "xSUpdatePanelConfig", {
        "numinst": "installation", "panel": "SDVFAST",
        "delayEnter": 30, "delayExit": 60, "delayEnterPartial": 45, "delayExitPartial": 90,
    })


_LEGACY_TIMES = {"entry_time_total": 30, "exit_time_total": 60, "entry_time_partial": 45, "exit_time_partial": 90}


def _queue_legacy_read(replies, values):
    fields = dict(zip(_LEGACY_TIMES, ("entryTimeF", "exitTimeF", "entryTimeP", "exitTimeP"), strict=True))
    replies.extend([{"res": "WAIT", "referenceId": "read"}, {"res": "OK", "alarmModes": {wire: values[field] for field, wire in fields.items()}}])


@pytest.mark.parametrize("outcome", ["confirmed", "expected_confirmed", "mismatch", "readback_failed", "blocked", "unknown_baseline", "conflict", "same_value"])
async def test_legacy_delay_status_needs_fresh_setting_evidence(transport, context, outcome):
    client, calls, replies, _ = transport
    current = dict(_LEGACY_TIMES)
    desired = {**current, "entry_time_total": 60}
    if outcome == "same_value":
        desired = dict(current)
    if outcome == "unknown_baseline":
        current["entry_time_partial"] = None
    if outcome == "conflict":
        desired["expected"] = dict(current)
        current["exit_time_partial"] = 120
    if outcome == "expected_confirmed":
        desired["expected"] = dict(current)
    _queue_legacy_read(replies, current)
    if outcome not in {"unknown_baseline", "conflict", "same_value"}:
        replies.extend([{"res": "WAIT", "referenceId": "write"}, {"res": "OK"}])
        if outcome == "readback_failed":
            replies.append(MyVerisureError("synthetic-private-body"))
        elif outcome == "blocked":
            replies.append(MyVerisureServiceBlockedError("synthetic-private-body"))
        else:
            _queue_legacy_read(replies, current if outcome == "mismatch" else desired)
    if outcome in {"confirmed", "expected_confirmed", "same_value"}:
        assert await client.execute(ManagementAction.SET_ENTRY_EXIT_DELAYS, context, None, desired) == {field: desired[field] for field in _LEGACY_TIMES}
    else:
        with pytest.raises(MyVerisureError):
            await client.execute(ManagementAction.SET_ENTRY_EXIT_DELAYS, context, None, desired)
    mutations = [call for call in calls if call[1] == "xSUpdatePanelConfig"]
    assert len(mutations) == (0 if outcome in {"unknown_baseline", "conflict", "same_value"} else 1)
    assert not replies


@pytest.mark.parametrize("entitled", [True, False])
async def test_delay_validation_and_positive_permission(transport, context, entitled):
    client, calls, _, _ = transport
    if not entitled:
        context = ManagementContext("installation", "SDVFAST", "permissions", {})
    with pytest.raises(MyVerisureError, match="not offered" if entitled else "unavailable"):
        await client.execute(ManagementAction.SET_ENTRY_EXIT_DELAYS, context, None, {"entry_time_total": 31})
    assert calls == []


@pytest.mark.parametrize("editable", [True, False])
async def test_read_partition_delays(transport, editable):
    client, calls, replies, _ = transport
    services = {"511": {}} if editable else {"403": {}}
    context = ManagementContext("installation", "SDVECU", "permissions", services)
    replies.append({"res": "OK", "alarmPartitions": [
        {"id": "MAIN", "name": "Home", "private": "secret", "armModes": [{"id": "TOTAL", "entryTime": 30}]},
    ]})
    result = await client.execute(ManagementAction.GET_ENTRY_EXIT_DELAYS, context, None, {})
    assert result.pop("write_options", None) == (
        {"entry": [30, 60, 90, 120], "exit": [30, 60, 90, 120]} if editable else None
    )
    assert result == {
        "partitions": [{"id": "MAIN", "name": "Home", "modes": [{"id": "TOTAL", "entryTime": 30}]}],
    }
    assert calls == [("query", "xSGetAlarmPartitions", {"numinst": "installation", "user": "owner"})]


@pytest.mark.parametrize("panel,root", [("SDVFAST", "xSGetWifiConnectionFast"), ("SDVECU", "xSGetConnectionConfig")])
async def test_wifi_read_projections_never_return_passphrase(transport, context, panel, root):
    client, calls, replies, _ = transport
    context = ManagementContext("installation", panel, "permissions", {"509": {}})
    if panel == "SDVFAST":
        replies.append({"res": "WAIT", "referenceId": "r"})
    replies.append({"res": "OK", "wifi": {"ssid": "  Test network++ ", "password": "secret"}})
    assert await client.execute(ManagementAction.GET_WIFI_CONFIGURATION, context, None, {}) == {
        "ssid": "Test network",
    }
    assert calls[0][1] == root


@pytest.mark.parametrize(
    ("action", "collection", "row", "result"),
    [
        (ManagementAction.LIST_KEYS, "keysList", {"alias": "Key", "activate": False, "serialNumber": "secret"},
         {"alias": "Key", "activate": False}),
        (ManagementAction.LIST_MAINTENANCE, "maintenances", {"date": "2027-01-02", "technicianUrl": "secret"},
         {"date": "2027-01-02"}),
        (ManagementAction.LIST_BATTERY_REPLACEMENTS, "DIYList", {"state": "PENDING", "remainingDays": 10, "idZone": "secret"},
         {"state": "PENDING", "remainingDays": 10}),
        (ManagementAction.LIST_ROUTINES, "scheduledTasks", {
            "active": True, "schedulerInfo": {"action": "arm", "days": [1, 2], "userId": "secret"},
            "reminderInfo": {"action": "notify", "days": {"unexpected": True}},
        }, {"active": True, "schedulerInfo": {"action": "arm", "days": [1, 2]},
            "reminderInfo": {"action": "notify"}}),
    ],
)
async def test_admin_lists_project_whitelisted_fields(transport, context, action, collection, row, result):
    client, _, replies, _ = transport
    replies.append({"res": "OK", collection: [row]})
    values = {"variant": "smart"} if action is ManagementAction.LIST_ROUTINES else {}
    assert await client.execute(action, context, None, values) == {"items": [result]}


@pytest.mark.parametrize("reply", [{}, {"maintenances": [{"date": "ignored"}]}, {"res": "OK", "maintenances": [None]}])
async def test_invalid_lists_never_appear_as_empty_success(transport, context, reply):
    client, _, replies, _ = transport
    replies.append(reply)
    with pytest.raises(MyVerisureError):
        await client.execute(ManagementAction.LIST_MAINTENANCE, context, None, {})


async def test_cooldown_and_deadline_end_without_retry(transport, context, sensor, monkeypatch):
    client, calls, replies, _ = transport
    replies.append(MyVerisureServiceBlockedError("paused"))
    with pytest.raises(MyVerisureServiceBlockedError):
        await client.execute(ManagementAction.RENAME_DEVICE, context, sensor, {"alias": "New"})
    monkeypatch.setattr(management_client, "_POLL_SECONDS", 5)
    monkeypatch.setattr(management_client, "_OPERATION_SECONDS", 0.001)
    replies.append(_alias_roster())
    with pytest.raises(MyVerisureError, match="has not confirmed"):
        await client.execute(ManagementAction.RENAME_DEVICE, context, sensor, {"alias": "New"})
    assert [item[1] for item in calls] == ["xSDeviceList", "xSDeviceList"]


@pytest.mark.parametrize("panel", ["SDVFAST", "SDVECU"])
async def test_wifi_change_uses_only_confirmed_stages_and_checks_reported_ssid(transport, panel, monkeypatch):
    from custom_components.my_verisure.core.application.management import WifiNetwork

    monkeypatch.setattr(management_client, "_WIFI_CU_SETTLE_SECONDS", 0)
    monkeypatch.setattr(management_client, "_WIFI_LEGACY_SETTLE_SECONDS", 0)
    client, calls, replies, _ = transport
    context = ManagementContext("installation", panel, "permissions", {"509": {}})

    def ack(reference):
        return [{"res": "WAIT", "referenceId": reference}, {"res": "OK"}]

    replies.extend(ack("first"))
    if panel == "SDVFAST":
        replies.extend(ack("second") + [{"res": "WAIT", "referenceId": "read"}])
    replies.append({"res": "OK", "wifi": {"ssid": "Example"}})
    network = WifiNetwork("Example", "test-passphrase")
    assert "test-passphrase" not in repr(network)
    assert await client.execute(
        ManagementAction.SET_WIFI_CONFIGURATION, context, None, {"network": network},
    ) == {"confirmed": True}
    inputs = [values["input"] for _, _, values in calls if "input" in values]
    assert inputs == (
        [
            {"ssid": "Example", "encryption": "WPA2"},
            {"ssid": "Example", "encryption": "WPA2", "password": "test-passphrase"},
        ] if panel == "SDVFAST" else [{"ssid": "Example", "password": "test-passphrase"}]
    )
    assert all("input" not in values for kind, _, values in calls if kind == "query")


async def test_wifi_never_sends_second_phase_after_unconfirmed_first(transport, context):
    from custom_components.my_verisure.core.application.management import WifiNetwork

    client, calls, replies, _ = transport
    replies.extend([{"res": "WAIT", "referenceId": "r"}, {"res": "ERROR"}])
    with pytest.raises(MyVerisureError, match="has not confirmed"):
        await client.execute(
            ManagementAction.SET_WIFI_CONFIGURATION, context, None,
            {"network": WifiNetwork("Example", "test-passphrase")},
        )
    assert len(calls) == 2 and "password" not in calls[0][2]["input"]


async def test_wifi_mismatched_network_is_unconfirmed(transport, monkeypatch):
    from custom_components.my_verisure.core.application.management import WifiNetwork

    client, calls, replies, _ = transport
    monkeypatch.setattr(management_client, "_WIFI_CU_SETTLE_SECONDS", 0)
    context = ManagementContext("installation", "SDVECU", "permissions", {"509": {}})
    replies.extend([
        {"res": "WAIT", "referenceId": "r"}, {"res": "OK"}, {"res": "OK", "wifi": {"ssid": "Different"}},
    ])
    with pytest.raises(MyVerisureError, match="has not confirmed"):
        await client.execute(
            ManagementAction.SET_WIFI_CONFIGURATION, context, None,
            {"network": WifiNetwork("Example", "test-passphrase")},
        )
    assert [kind for kind, _, _ in calls] == ["mutation", "query", "query"]


@pytest.mark.parametrize(
    ("ssid", "passphrase"),
    [("", "test-passphrase"), ("\nx", "test-passphrase"), ("á" * 17, "test-passphrase"),
     ("Example", "short"), ("Example", "á" * 8), ("Example", "t" * 64)],
)
def test_wifi_validation_rejects_malformed_input(ssid, passphrase):
    from custom_components.my_verisure.core.application.management import WifiNetwork

    with pytest.raises(ValueError):
        WifiNetwork(ssid, passphrase)


async def test_comfort_keeps_observed_sentinel_data_separate_from_forecast(transport):
    client, _, replies, _ = transport
    context = ManagementContext("installation", "SDVFAST", "permissions", {"68": {}})
    replies.append({
        "res": "OK",
        "devices": [{"alias": "Example", "zone": "private", "status": {
            "temperature": 19.5, "humidity": -9999, "airQualityCode": 2,
        }}],
        "forecast": {"city": "private", "currentTemp": 9, "forecastedDays": [{"minTemp": 2}]},
    })
    response = await client.execute(ManagementAction.GET_COMFORT, context, None, {})
    device = response["devices"][0]
    assert re.fullmatch(r"[a-f0-9]{64}", device.pop("device_ref"))
    assert response == {
        "devices": [{"alias": "Example", "temperature": 19.5, "airQualityCode": 2}],
        "forecast": {"currentTemp": 9, "days": [{"minTemp": 2}]},
    }


async def test_maintenance_history_omits_personnel_and_free_text(transport):
    client, _, replies, _ = transport
    context = ManagementContext("installation", "SDVFAST", "permissions", {"95": {}})
    replies.append({"res": "OK", "maintenances": [
        {"date": "2027-01-02", "callType": "repair", "technician": "private", "description": "private"},
    ]})
    assert await client.execute(ManagementAction.LIST_MAINTENANCE_HISTORY, context, None, {}) == {
        "items": [{"date": "2027-01-02", "callType": "repair"}],
    }


@pytest.mark.parametrize(
    ("variant", "services", "root"),
    [
        ("legacy", {"60": {}}, "xSScheduler"),
        ("protect_me", {"62": {}}, "xSProtectMe"),
        ("door_lock", {"519": {}, "524": {}}, "xSDoorlockScheduler"),
    ],
)
async def test_selected_routine_source_uses_one_read(transport, variant, services, root):
    client, calls, replies, _ = transport
    context = ManagementContext("installation", "SDVFAST", "permissions", services)
    replies.append({"scheduleList": [
        {"description": "Routine", "days": [1], "onFly": True, "idSch": "private"},
    ]})
    assert await client.execute(
        ManagementAction.LIST_ROUTINES, context, None, {"variant": variant},
    ) == {"items": [{"description": "Routine", "days": [1], "onFly": True}],
          **({"legal": None} if variant in ("legacy", "protect_me") else {})}
    assert calls == [("query", root, {"numinst": "installation"})]


async def test_requested_routine_source_requires_its_own_entitlement(transport, context):
    client, calls, _, _ = transport
    with pytest.raises(MyVerisureError, match="source is unavailable"):
        await client.execute(ManagementAction.LIST_ROUTINES, context, None, {"variant": "door_lock"})
    assert calls == []


@pytest.mark.parametrize("variant", ["legacy", "protect_me"])
@pytest.mark.parametrize("legal", [True, False, None, 1, "true"])
async def test_routine_consent_is_observed_without_accepting_terms(transport, variant, legal):
    client, calls, replies, _ = transport
    ctx = ManagementContext("installation", "SDVFAST", "permissions", {"60": {}, "62": {}})
    replies.append({"scheduleList": [], "legal": legal})
    result = await client.execute(ManagementAction.LIST_ROUTINES, ctx, None, {"variant": variant})
    assert result["legal"] is (legal if type(legal) is bool else None)
    assert len(calls) == 1 and calls[0][0] == "query"


@pytest.mark.parametrize("device", [
    None,
    InventoryDevice(("1", "MG", "registry-id"), "MG", "Contact", None, True),
    InventoryDevice(("41", "MG", "registry-id"), "MG", "Contact", "06", True),
    InventoryDevice(("1", "YR", "registry-id"), "YR", "Perimeter", "06", True),
])
async def test_sensor_mode_capability_check_precedes_any_request(transport, context, device):
    client, calls, _, _ = transport
    with pytest.raises(MyVerisureError, match="unavailable"):
        await client.execute(ManagementAction.GET_SENSOR_MODES, context, device, {})
    assert calls == []


async def test_sensor_program_read_uses_the_providers_configuration_capability(
    transport, context,
):
    client, calls, replies, _ = transport
    device = InventoryDevice(("1", "MG", "sensor"), "MG", "Contact", "06", False)
    replies.extend([{"res": "WAIT", "referenceId": "r"}, {"res": "OK", "armModes": ["TOTAL"]}])
    assert await client.execute(ManagementAction.GET_SENSOR_MODES, context, device, {}) == {
        "partial_day": False, "partial_night": False, "total": True,
    }
    with pytest.raises(MyVerisureError, match="unavailable"):
        await client.execute(ManagementAction.SET_SENSOR_MODES, context, device, {"partial_day": True})
    assert [kind for kind, _, _ in calls] == ["query", "query"]


def test_delay_options_are_per_panel_and_incomplete_overrides_do_not_guess():
    context = ManagementContext("installation", "SDVFAST", "permissions", {"511": {
        "generic_config": {"attributes": [
            {"key": "entryCustom1", "value": "57"}, {"key": "entryCustom2", "value": "33"},
            {"key": "entryCustom3", "value": "57"}, {"key": "exitCustom1", "value": "bad"},
            {"key": "unknown", "value": "90"}, {"key": "exitWrongType", "value": True},
            None,
        ]},
    }})
    assert context.delay_options() == {"entry": [33, 57], "exit": []}


def test_only_entitled_service_records_contribute_to_context():
    binding = ManagementContext.from_snapshot({"detailed_installation": {"installation": {
        "numinst": "test", "role": "OWNER", "services": [
            {"id_service": "508", "active": True, "visible": True},
            {"id_service": "511", "active": True, "visible": False},
            {"id_service": "509", "active": True},
            {"id_service": "68", "active": 1, "visible": True},
            None,
        ],
    }}}, "test", "SDVFAST", "permissions")
    assert set(binding.services) == {"508"}


@pytest.mark.parametrize("detail", [None, [], {"installation": {"numinst": "other", "role": "OWNER"}}])
def test_management_context_refuses_invalid_or_foreign_installation(detail):
    with pytest.raises(MyVerisureError, match="owner role"):
        ManagementContext.from_snapshot({"detailed_installation": detail}, "test", "SDVFAST", "permissions")


@pytest.mark.parametrize(
    ("panel", "services", "action", "device"),
    [
        ("UNKNOWN", {"508": {}}, ManagementAction.RENAME_DEVICE, True),
        ("SDVFAST", {}, ManagementAction.RENAME_DEVICE, True),
        ("SDVFAST", {"508": {}}, ManagementAction.GET_SENSOR_MODES, True),
        ("SDVECU", {"511": {}}, ManagementAction.SET_ENTRY_EXIT_DELAYS, False),
        ("SDVFAST", {}, ManagementAction.GET_ENTRY_EXIT_DELAYS, False),
        ("UNKNOWN", {"509": {}}, ManagementAction.GET_WIFI_CONFIGURATION, False),
        ("SDVFAST", {}, ManagementAction.LIST_KEYS, False),
        ("SDVFAST", {}, ManagementAction.LIST_ROUTINES, False),
        ("SDVFAST", {}, ManagementAction.LIST_BATTERY_REPLACEMENTS, False),
    ],
)
async def test_missing_entitlement_for_each_family_never_sends_http(
    transport, sensor, panel, services, action, device,
):
    client, calls, _, _ = transport
    with pytest.raises(MyVerisureError, match="unavailable"):
        await client.execute(
            action, ManagementContext("installation", panel, "permissions", services),
            sensor if device else None, {},
        )
    assert calls == []


@pytest.mark.parametrize("payload", [
    {"wifi": {}}, {"wifi": None}, {"wifi": {"ssid": "x" * 129}},
])
async def test_wifi_read_distinguishes_unavailable_ssid(transport, payload):
    client, _, replies, _ = transport
    replies.append({"res": "OK", **payload})
    with pytest.raises(MyVerisureError, match="did not report"):
        await client.execute(
            ManagementAction.GET_WIFI_CONFIGURATION,
            ManagementContext("installation", "SDVECU", "permissions", {"509": {}}), None, {},
        )


@pytest.mark.parametrize("modes", [None, {}, {"entryTimeF": False}])
async def test_malformed_delays_report_error_instead_of_defaults(transport, context, modes):
    client, _, replies, _ = transport
    replies.extend([{"res": "WAIT", "referenceId": "r"}, {"res": "OK", "alarmModes": modes}])
    with pytest.raises(MyVerisureError, match="invalid panel times"):
        await client.execute(ManagementAction.GET_ENTRY_EXIT_DELAYS, context, None, {})


async def test_forecast_does_not_create_indoor_readings(transport):
    client, _, replies, _ = transport
    context = ManagementContext("installation", "SDVFAST", "permissions", {"68": {}})
    replies.extend([
        {"res": "OK", "forecast": {"currentHum": 70}},
        {"res": "OK", "devices": [{"alias": "Example", "status": None}]},
        {"res": "OK"},
    ])
    action = ManagementAction.GET_COMFORT
    assert await client.execute(action, context, None, {}) == {"devices": None, "forecast": {"currentHum": 70}}
    assert await client.execute(action, context, None, {}) == {"devices": [{"alias": "Example"}], "forecast": None}
    with pytest.raises(MyVerisureError, match="no comfort data"):
        await client.execute(action, context, None, {})


def test_wifi_passphrase_allows_a_valid_64_digit_hex_key():
    from custom_components.my_verisure.core.application.management import WifiNetwork

    assert WifiNetwork("Test", "01ab" * 16).ssid == "Test"


def test_owner_without_service_inventory_has_no_optional_entitlements():
    context = ManagementContext.from_snapshot({"detailed_installation": {"installation": {
        "numinst": "test", "role": "OWNER",
    }}}, "test", "SDVFAST", "permissions")
    assert not context.services


async def test_session_change_before_first_request_sends_nothing(transport, context, sensor, monkeypatch):
    client, calls, _, manager = transport
    headers = client._get_session_headers

    def change_session(*args):
        result = headers(*args)
        manager.hash_token = "new session"
        return result

    monkeypatch.setattr(client, "_get_session_headers", change_session)
    with pytest.raises(MyVerisureAuthenticationError, match="session changed"):
        await client.execute(ManagementAction.RENAME_DEVICE, context, sensor, {"alias": "New"})
    assert calls == []


async def test_smart_routine_keeps_optional_details_absent(transport, context):
    client, _, replies, _ = transport
    replies.append({"res": "OK", "scheduledTasks": [
        {"schedulerType": "REMINDER", "reminderInfo": {"action": "notify"}},
    ]})
    assert await client.execute(
        ManagementAction.LIST_ROUTINES, context, None, {"variant": "smart"},
    ) == {"items": [{"schedulerType": "REMINDER", "reminderInfo": {"action": "notify"}}]}


def _partition_payload(entry_time=30, exit_time=90):
    return {"res": "OK", "alarmPartitions": [
        {"id": "MAIN", "name": "Home", "armModes": [
            {"id": "ARM_TOTAL", "label": "Total", "entryTime": 30, "exitTime": 120},
            {"id": "ARM_PARTIAL", "label": "Partial", "entryTime": entry_time, "exitTime": exit_time},
        ]},
        {"id": "PERIMETRAL", "name": "Outdoor", "armModes": [
            {"id": "ARM_PERIMETER", "label": "Outdoor", "entryTime": 60, "exitTime": 60},
        ]},
    ]}


@pytest.mark.parametrize("requested", [{"entry_time": 60}, {"exit_time": 120}, {"entry_time": 60, "exit_time": 120}])
async def test_partition_update_preserves_every_other_mode_and_reads_back(transport, requested):
    client, calls, replies, _ = transport
    context = ManagementContext("installation", "SDVECU", "permissions", {"511": {}})
    expected = {"entry_time": 30, "exit_time": 90, **requested}
    before = _partition_payload()
    updated = _partition_payload(**expected)
    noisy = deepcopy(before)
    noisy["alarmPartitions"][0]["private"] = "filtered"
    noisy["alarmPartitions"][0]["armModes"][0]["__typename"] = "Filtered"
    replies.extend([noisy, {"res": "WAIT", "referenceId": "r"}, {"res": "OK"}, updated])
    target = {"partition_id": "MAIN", "mode_id": "ARM_PARTIAL"}

    assert await client.execute(
        ManagementAction.SET_PARTITION_DELAYS, context, None, {**target, **requested},
    ) == {**target, **expected}
    assert [root for _, root, _ in calls] == [
        "xSGetAlarmPartitions", "xSUpdateAlarmPartitions",
        "xSUpdateAlarmPartitionsStatus", "xSGetAlarmPartitions",
    ]
    assert calls[1][2]["input"] == {"alarmPartitions": updated["alarmPartitions"]}
    assert before == _partition_payload()


@pytest.mark.parametrize(("panel", "args"), [
    ("SDVFAST", {"entry_time": 60}),
    ("SDVECU", {"entry_time": 45}),
    ("SDVECU", {"exit_time": True}),
    ("SDVECU", {"partition_id": ""}),
    ("SDVECU", {"mode_id": "invalid mode", "entry_time": 60}),
    ("SDVECU", {}),
])
async def test_invalid_partition_write_is_rejected_before_provider_io(transport, panel, args):
    client, calls, _, _ = transport
    context = ManagementContext("installation", panel, "permissions", {"511": {}})
    with pytest.raises(MyVerisureError):
        await client.execute(ManagementAction.SET_PARTITION_DELAYS, context, None, {
            "partition_id": "MAIN", "mode_id": "ARM_PARTIAL", **args,
        })
    assert calls == []


@pytest.mark.parametrize("condition", ["same", "unknown", "duplicate", "missing", "ambiguous", "invalid_mode"])
async def test_partition_target_must_be_unique_and_complete(transport, condition):
    client, calls, replies, _ = transport
    context = ManagementContext("installation", "SDVECU", "permissions", {"511": {}})
    payload = _partition_payload()
    args = {"partition_id": "MAIN", "mode_id": "ARM_PARTIAL", "entry_time": 30}
    first = payload["alarmPartitions"][0]
    if condition == "unknown":
        args["partition_id"] = "ABSENT"
    if condition == "duplicate":
        first["armModes"].append(deepcopy(first["armModes"][1]))
    if condition == "missing":
        first["armModes"][0].pop("exitTime")
    if condition == "ambiguous":
        payload["alarmPartitions"].append(deepcopy(first))
    if condition == "invalid_mode":
        first["armModes"][0]["entryTime"] = True
    replies.append(payload)
    if condition == "same":
        result = await client.execute(ManagementAction.SET_PARTITION_DELAYS, context, None, args)
        assert result["entry_time"] == 30
    else:
        with pytest.raises(MyVerisureError):
            await client.execute(ManagementAction.SET_PARTITION_DELAYS, context, None, args)
    assert [kind for kind, _, _ in calls] == ["query"]


async def test_partition_confirmation_mismatch_never_replays_mutation(transport):
    client, calls, replies, _ = transport
    context = ManagementContext("installation", "SDVECU", "permissions", {"511": {}})
    replies.extend([
        _partition_payload(), {"res": "WAIT", "referenceId": "r"},
        {"res": "OK"}, _partition_payload(),
    ])
    with pytest.raises(MyVerisureError, match="has not confirmed"):
        await client.execute(ManagementAction.SET_PARTITION_DELAYS, context, None, {
            "partition_id": "MAIN", "mode_id": "ARM_PARTIAL", "entry_time": 60,
        })
    assert sum(kind == "mutation" for kind, _, _ in calls) == 1


@pytest.mark.parametrize("conflict", [True, False])
async def test_partition_expected_baseline_is_checked_before_mutation(transport, conflict):
    client, calls, replies, _ = transport
    context = ManagementContext("installation", "SDVECU", "permissions", {"511": {}})
    replies.append(_partition_payload(entry_time=60 if conflict else 30))
    if not conflict:
        replies.extend([{"res": "WAIT", "referenceId": "write"}, {"res": "OK"}, _partition_payload(entry_time=90)])
    values = {"partition_id": "MAIN", "mode_id": "ARM_PARTIAL", "entry_time": 90,
              "expected": {"entry_time": 30, "exit_time": 90}}
    if conflict:
        with pytest.raises(MyVerisureError, match="changed"):
            await client.execute(ManagementAction.SET_PARTITION_DELAYS, context, None, values)
    else:
        assert await client.execute(ManagementAction.SET_PARTITION_DELAYS, context, None, values) == {
            "partition_id": "MAIN", "mode_id": "ARM_PARTIAL", "entry_time": 90, "exit_time": 90,
        }
    assert sum(kind == "mutation" for kind, _, _ in calls) == (0 if conflict else 1)
    assert not replies


def _comfort_config(zone: str = "SYNTH-01", temp_min: int = 5, temp_max: int = 30) -> dict:
    return {"res": "OK", "config": {
        "zone": zone, "temperature": {"min": temp_min, "max": temp_max},
        "humidity": {"min": 20, "max": 80},
    }}


@pytest.mark.parametrize("command", ["read", "unchanged", "update", "mismatch"])
async def test_comfort_thresholds_resolve_current_device_and_verify_updates(transport, command):
    client, calls, replies, _ = transport
    context = ManagementContext("installation", "SDVFAST", "permissions", {"68": {}})
    inventory = {"res": "OK", "devices": [{"zone": "SYNTH-01", "alias": "Example"}]}
    replies.extend([inventory, inventory, _comfort_config()])
    response = await client.execute(ManagementAction.GET_COMFORT, context, None, {})
    reference = response["devices"][0]["device_ref"]
    assert "SYNTH-01" not in repr(response)

    action = ManagementAction.GET_COMFORT_THRESHOLDS if command == "read" else ManagementAction.SET_COMFORT_THRESHOLDS
    values = {"device_ref": reference, "temperature_min": 5, "temperature_max": 30,
              "humidity_min": 20, "humidity_max": 80}
    if command in ("update", "mismatch"):
        values["temperature_min"] = 10
        replies.extend([{"res": "OK"}, _comfort_config(temp_min=10 if command == "update" else 5)])
    if command == "mismatch":
        with pytest.raises(MyVerisureError, match="has not confirmed"):
            await client.execute(action, context, None, values)
    else:
        assert await client.execute(action, context, None, values) == {
            key: value for key, value in values.items() if key != "device_ref"
        }
    mut = [variables for kind, _, variables in calls if kind == "mutation"]
    assert mut == ([{"numinst": "installation", "deviceConfig": {
        "zone": "SYNTH-01", "temperature": {"min": 10, "max": 30}, "humidity": {"min": 20, "max": 80},
    }}] if command in ("update", "mismatch") else [])
    assert calls[2][2]["zone"] == "SYNTH-01"


@pytest.mark.parametrize("argument", [
    {"temperature_min": 35, "temperature_max": 30}, {"temperature_max": 41},
    {"humidity_min": 20, "humidity_max": 20}, {"humidity_max": 101}, {"humidity_min": True},
    {"humidity_max": None}, {"device_ref": "bad"},
])
async def test_invalid_comfort_threshold_parameters_fail_before_requests(transport, argument):
    client, calls, _, _ = transport
    context = ManagementContext("installation", "SDVFAST", "permissions", {"68": {}})
    with pytest.raises(MyVerisureError, match="Invalid|valid comfort device"):
        await client.execute(ManagementAction.SET_COMFORT_THRESHOLDS, context, None, {
            "device_ref": "a" * 64, "temperature_min": 5, "temperature_max": 30,
            "humidity_min": 20, "humidity_max": 80, **argument,
        })
    assert calls == []


@pytest.mark.parametrize("error", ["foreign", "duplicate", "mismatched_zone", "missing_thresholds"])
async def test_comfort_device_reference_must_match_unique_provider_configuration(transport, error):
    client, calls, replies, _ = transport
    context = ManagementContext("installation", "SDVFAST", "permissions", {"68": {}})
    device = {"zone": "SYNTH-01", "alias": "Example"}
    replies.append({"res": "OK", "devices": [device]})
    response = await client.execute(ManagementAction.GET_COMFORT, context, None, {})
    reference = response["devices"][0]["device_ref"]
    inventory = [device]
    if error == "foreign":
        inventory = [{"zone": "SYNTH-02"}, {"zone": "\n"}]
    elif error == "duplicate":
        inventory = [device, device]
    replies.append({"res": "OK", "devices": inventory})
    if error == "mismatched_zone":
        replies.append(_comfort_config(zone="SYNTH-02"))
    elif error == "missing_thresholds":
        replies.append({"res": "OK", "config": {"zone": "SYNTH-01"}})
    with pytest.raises(MyVerisureError):
        await client.execute(ManagementAction.GET_COMFORT_THRESHOLDS, context, None, {"device_ref": reference})
    assert all(kind == "query" for kind, _, _ in calls)


async def test_battery_actions_expose_instructions_and_counts_without_starting_work(transport, context):
    client, calls, replies, _ = transport
    replies.append({"res": "OK", "DIYList": [{
        "name": "Detector", "state": "PENDING", "mediaType": "TEXT", "idZone": "private",
        "steps": [
            {"pos": 1, "advice": "Read the entire guide", "text": "Step one", "img": "private"},
            {"pos": 2, "text": "x" * 2049},
        ],
    }], "noDigitalDIYList": [{"idMant": "private"}]})
    assert await client.execute(ManagementAction.LIST_BATTERY_REPLACEMENTS, context, None, {}) == {
        "items": [{
            "name": "Detector", "state": "PENDING", "mediaType": "TEXT",
            "steps": [{"pos": 1, "advice": "Read the entire guide", "text": "Step one"}, {"pos": 2}],
        }],
        "non_digital_count": 1,
    }
    assert calls == [("query", "xSDiyList", {"numinst": "installation", "panel": "SDVFAST"})]


def _maintenance_snapshot(*, visit_date="2027-01-07", slot="9:00 - 13:00", suspended=False):
    return {"res": "OK", "maintenances": [
        {"id": "visit-01", "date": visit_date, "slot": slot, "suspended": suspended},
        {"id": 577, "date": "2027-01-03", "slot": "8-12"},
    ]}


def _maintenance_availability():
    return {"res": "OK", "maintenance": {
        "highPrio": [{"date": "2027-01-09", "slot": "9-13"}],
        "lowPrio": [{"date": "2027-01-10", "slot": "14:00 - 18:00"}],
    }}


@pytest.fixture
def appointments():
    from custom_components.my_verisure.core.application.maintenance import appointment_reference

    return (
        ManagementContext("installation", "SDVFAST", "permissions", {"67": {}}),
        appointment_reference("installation", "visit-01"),
    )


async def test_list_appointment_refs_and_available_slots(transport, appointments):
    client, calls, replies, _ = transport
    context, reference = appointments
    replies.extend([_maintenance_snapshot(), _maintenance_snapshot(), _maintenance_availability()])
    visits = await client.execute(ManagementAction.LIST_MAINTENANCE, context, None, {})
    assert visits["items"][0]["appointment_ref"] == reference
    assert "visit-01" not in repr(visits) and "577" not in repr(visits)
    assert await client.execute(ManagementAction.LIST_MAINTENANCE_SLOTS, context, None, {
        "appointment_ref": reference, "date_from": "2027-01-09",
    }) == {"slots": [
        {"date": "2027-01-09", "slot": "9-13", "priority": "high"},
        {"date": "2027-01-10", "slot": "14:00 - 18:00", "priority": "low"},
    ]}
    assert calls[-1] == ("query", "xSAppointmentCapacity", {
        "numinst": "installation", "maintenanceId": "visit-01", "dateFrom": "2027-01-09",
    })


@pytest.mark.parametrize("initially_booked", [True, False])
async def test_schedule_uses_offer_and_confirms_authoritative_formatted_time(
    transport, appointments, initially_booked,
):
    client, calls, replies, _ = transport
    context, reference = appointments
    initial = _maintenance_snapshot() if initially_booked else _maintenance_snapshot(visit_date=None, slot=None)
    replies.extend([
        initial, _maintenance_availability(), {"res": "OK"},
        _maintenance_snapshot(visit_date="2027-01-09", slot="09:00 - 13:00"),
    ])
    outcome = await client.execute(ManagementAction.SCHEDULE_MAINTENANCE, context, None, {
        "appointment_ref": reference, "date": "2027-01-09", "slot": "9-13", "confirm": True,
    })
    assert outcome == {"scheduled": True, "changed": True, "date": "2027-01-09", "slot": "9-13"}
    assert calls[2] == ("mutation", "xSScheduleAppointment", {
        "numinst": "installation", "maintenanceId": "visit-01", "date": "2027-01-09", "slot": "9-13",
    })
    assert calls[-1][1] == "xSListAppointment"


@pytest.mark.parametrize("missing", [False, True])
async def test_cancel_checks_that_the_visit_is_unscheduled(transport, appointments, missing):
    client, calls, replies, _ = transport
    context, reference = appointments
    result = _maintenance_snapshot(visit_date=None, slot=None)
    if missing:
        result["maintenances"].pop(0)
    replies.extend([_maintenance_snapshot(), {"res": "OK"}, result])
    outcome = await client.execute(ManagementAction.CANCEL_MAINTENANCE, context, None, {
        "appointment_ref": reference, "reason": "canNot", "confirm": True,
    })
    assert outcome == {"scheduled": False, "changed": True}
    assert [item[1] for item in calls] == [
        "xSListAppointment", "xSCancelAppointment", "xSListAppointment",
    ]
    assert calls[1][2]["reason"] == "canNot"


@pytest.mark.parametrize("command", ["schedule", "cancel"])
async def test_unchanged_appointment_intent_does_not_send_mutation(transport, appointments, command):
    client, calls, replies, _ = transport
    context, reference = appointments
    args = {"appointment_ref": reference, "confirm": True}
    if command == "schedule":
        action = ManagementAction.SCHEDULE_MAINTENANCE
        args.update(date="2027-01-07", slot="9-13")
        replies.append(_maintenance_snapshot())
    else:
        action = ManagementAction.CANCEL_MAINTENANCE
        args.update(reason="dontWant")
        replies.append(_maintenance_snapshot(visit_date=None, slot=None))
    result = await client.execute(action, context, None, args)
    assert result["changed"] is False
    assert [kind for kind, _, _ in calls] == ["query"]


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("appointment_ref", "wrong"),
        ("date", "2027-02-31"),
        ("date", "tomorrow"),
        ("slot", "23-6"),
        ("slot", "09:82 - 13:00"),
        ("slot", "evening"),
        ("confirm", False),
    ],
)
async def test_invalid_schedule_is_rejected_before_provider_io(transport, appointments, field, value):
    client, calls, _, _ = transport
    context, reference = appointments
    args = {"appointment_ref": reference, "date": "2027-01-09", "slot": "9-13", "confirm": True}
    args[field] = value
    with pytest.raises(MyVerisureError):
        await client.execute(ManagementAction.SCHEDULE_MAINTENANCE, context, None, args)
    assert calls == []


@pytest.mark.parametrize("failure", ["wrong-ref", "suspended", "ambiguous", "invalid-id", "no-slot", "no-availability"])
async def test_schedule_defer_when_no_current_authoritative_offer(transport, appointments, failure):
    client, calls, replies, _ = transport
    context, reference = appointments
    snapshot = _maintenance_snapshot(suspended=failure == "suspended")
    if failure == "ambiguous":
        snapshot["maintenances"].append(deepcopy(snapshot["maintenances"][0]))
    elif failure == "invalid-id":
        snapshot["maintenances"][1]["id"] = None
    if failure == "wrong-ref":
        reference = "f" * 64
    availability = {"res": "OK", "maintenance": {"highPrio": []}} if failure == "no-slot" else {"res": "OK"}
    replies.extend([snapshot, availability])
    with pytest.raises(MyVerisureError):
        await client.execute(ManagementAction.SCHEDULE_MAINTENANCE, context, None, {
            "appointment_ref": reference, "date": "2027-01-09", "slot": "9-13", "confirm": True,
        })
    assert all(kind == "query" for kind, _, _ in calls)


@pytest.mark.parametrize("command", ["schedule", "cancel"])
async def test_appointment_change_with_uncertain_readback_is_not_replayed(transport, appointments, command):
    client, calls, replies, _ = transport
    context, reference = appointments
    replies.append(_maintenance_snapshot())
    args = {"appointment_ref": reference, "confirm": True}
    if command == "schedule":
        action = ManagementAction.SCHEDULE_MAINTENANCE
        args.update(date="2027-01-09", slot="9-13")
        replies.append(_maintenance_availability())
    else:
        action = ManagementAction.CANCEL_MAINTENANCE
        args.update(reason="dontWant")
    replies.extend([{"res": "OK"}, _maintenance_snapshot()])
    with pytest.raises(MyVerisureError, match="has not confirmed"):
        await client.execute(action, context, None, args)
    assert sum(kind == "mutation" for kind, _, _ in calls) == 1


@pytest.mark.parametrize(
    ("provider_modes", "expected"),
    [
        ([], {"total": None, "partial_day": False, "partial_night": False}),
        (["PARTIALDAY"], {"total": None, "partial_day": True, "partial_night": False}),
        (["PARTIALNIGHT", "PARTIALNIGHT"], {"total": None, "partial_day": False, "partial_night": True}),
        (["TOTAL", "PERIMETRAL", "PARTIALDAY"], {"total": True, "partial_day": True, "partial_night": None}),
        (["FUTURE"], {"total": None, "partial_day": None, "partial_night": None}),
    ],
)
async def test_sensor_mode_read_reports_partial_and_unknown_values(transport, context, sensor, provider_modes, expected):
    client, calls, replies, _ = transport
    replies.extend([{"res": "WAIT", "referenceId": "r"}, {"res": "OK", "armModes": provider_modes}])
    assert await client.execute(ManagementAction.GET_SENSOR_MODES, context, sensor, {}) == expected
    assert [kind for kind, _, _ in calls] == ["query", "query"]


@pytest.mark.parametrize("provider_modes", [None, "TOTAL", [{}], ["TOTAL"] * 33, [""]])
async def test_sensor_mode_read_rejects_malformed_values(transport, context, sensor, provider_modes):
    client, _, replies, _ = transport
    replies.extend([{"res": "WAIT", "referenceId": "r"}, {"res": "OK", "armModes": provider_modes}])
    with pytest.raises(MyVerisureError, match="invalid list"):
        await client.execute(ManagementAction.GET_SENSOR_MODES, context, sensor, {})


@pytest.mark.parametrize("reason", [None, "other"])
async def test_cancellation_requires_a_reason_from_the_official_form(transport, appointments, reason):
    client, calls, _, _ = transport
    context, reference = appointments
    with pytest.raises(MyVerisureError, match="supported cancellation reason"):
        await client.execute(ManagementAction.CANCEL_MAINTENANCE, context, None, {
            "appointment_ref": reference, "reason": reason, "confirm": True,
        })
    assert calls == []


def _key_row(**changes):
    return {
        "alias": "Example", "keyType": "1", "activate": True, "controlled": False,
        "lix": 2, "lixCu": "slot-02", "armType": "3", "workOrder": 4,
        "serialNumber": "synthetic-serial", "sendEmail": False, "sendPush": True,
        "user": {"idUser": "synthetic-user"}, **changes,
    }


def _legacy_key_row(**changes):
    settings = {
        "lix": "slot-legacy", "lixCu": None, "serialNumber": None, "workOrder": "0",
        "armType": None, "user": None, **changes,
    }
    return _key_row(**settings)


async def test_legacy_inventory_allows_only_active_unique_slots_without_serials(transport, context):
    client, calls, replies, _ = transport
    available = _legacy_key_row()
    same_alias = _legacy_key_row(lix="other-slot")
    ambiguous = _legacy_key_row(lix="duplicate", alias="First")
    rows = [
        available, same_alias, _legacy_key_row(lix="inactive", activate=False),
        ambiguous, {**ambiguous, "alias": "Second"},
    ]
    replies.extend([{"keysList": rows}, {"keysList": rows[::-1]}])
    first = (await client.execute(ManagementAction.LIST_KEYS, context, None, {}))["items"]
    second = (await client.execute(ManagementAction.LIST_KEYS, context, None, {}))["items"]
    assert first == second[::-1]
    assert first[0]["key_ref"] != first[1]["key_ref"]
    assert all("key_ref" not in item for item in first[2:])
    assert all(call[1] == "xSKeys" for call in calls)
    assert all("lix" not in item and "serialNumber" not in item for item in first)


@pytest.mark.parametrize("changes", [
    {"workOrder": None}, {"alias": ""}, {"alias": " \t"}, {"alias": "a" * 129},
    {"lix": ""}, {"lixCu": "cu-slot"}, {"serialNumber": "serial-only"}, {"sendPush": None},
])
async def test_legacy_inventory_does_not_infer_incomplete_settings(transport, context, changes):
    client, _, replies, _ = transport
    replies.append({"keysList": [_legacy_key_row(**changes)]})
    result = await client.execute(ManagementAction.LIST_KEYS, context, None, {})
    assert "key_ref" not in result["items"][0]


async def test_legacy_rename_retains_nullable_wire_fields_and_confirms_new_alias(transport, context):
    client, calls, replies, _ = transport
    row = _legacy_key_row(alias="Original label", controlled=True)
    latest = {"keysList": [{**row, "alias": "New label"}]}
    replies.extend([{"keysList": [row]}, {"keysList": [row]}, {"res": "WAIT", "referenceId": "r"}, {
        "res": "OK",
    }, latest, latest])
    current = (await client.execute(ManagementAction.LIST_KEYS, context, None, {}))["items"][0]
    requested = {"key_ref": current["key_ref"], "alias": "New label"}
    assert await client.execute(ManagementAction.RENAME_KEY, context, None, requested) == {
        "alias": "New label", "changed": True,
    }
    updated = (await client.execute(ManagementAction.LIST_KEYS, context, None, {}))["items"][0]
    assert updated["key_ref"] != current["key_ref"]
    assert calls[2] == ("mutation", "xSUpdateKey", {
        "numinst": "installation", "panel": "SDVFAST",
        "input": {
            "lix": "slot-legacy", "lixCu": None, "serialNumber": None, "workorder": "0", "armtype": None,
            "keyType": "1", "alias": "New label", "activate": 0, "controlled": 0,
            "oldUserId": None, "sendEmail": False, "sendPush": True,
        },
    })
    assert calls[3][2]["input"] == {"activate": 1, "lixCu": None, "serialNumber": None, "keyType": "1"}


@pytest.mark.parametrize("next_state", [
    [{"alias": "Changed elsewhere"}], [{"activate": False}], [{}, {"alias": "Duplicate"}],
])
async def test_legacy_rename_rejects_stale_or_ambiguous_slot_before_mutation(transport, context, next_state):
    client, calls, replies, _ = transport
    row = _legacy_key_row()
    replies.extend([{"keysList": [row]}, {"keysList": [{**row, **changes} for changes in next_state]}])
    ref = (await client.execute(ManagementAction.LIST_KEYS, context, None, {}))["items"][0]["key_ref"]
    with pytest.raises(MyVerisureError, match="selected key or remote is unavailable"):
        await client.execute(ManagementAction.RENAME_KEY, context, None, {"key_ref": ref, "alias": "Requested"})
    assert all(kind == "query" for kind, _, _ in calls)


@pytest.mark.parametrize(
    ("errors", "message"),
    [
        ([{"message": "Unauthorized", "path": ["xSUpdateKey"], "details": "private"}], "denied permission"),
        ([{"message": "Unauthorized", "path": ["other"]}], "has not confirmed"),
        ([None, {"message": "private", "path": ["xSUpdateKey"]}], "has not confirmed"),
    ],
)
async def test_key_rename_reports_provider_denial_without_status_requests(transport, context, monkeypatch, errors, message):
    client, calls, replies, _ = transport
    upstream = client._execute_query_direct

    async def execute(query, variables, headers, **options):
        if query.startswith("mutation xSUpdateKey("):
            calls.append(("mutation", "xSUpdateKey", deepcopy(variables)))
            return {"errors": errors}
        return await upstream(query, variables, headers, **options)

    monkeypatch.setattr(client, "_execute_query_direct", execute)
    row = _legacy_key_row()
    replies.extend([{"keysList": [row]}, {"keysList": [row]}])
    ref = (await client.execute(ManagementAction.LIST_KEYS, context, None, {}))["items"][0]["key_ref"]
    with pytest.raises(MyVerisureError, match=message) as result:
        await client.execute(ManagementAction.RENAME_KEY, context, None, {"key_ref": ref, "alias": "Example QA"})
    assert "private" not in str(result.value)
    assert [(kind, root) for kind, root, _ in calls] == [
        ("query", "xSKeys"), ("query", "xSKeys"), ("mutation", "xSUpdateKey"),
    ]


def _key_rename_otp_denial(**metadata):
    return {
        "data": {"xSUpdateKey": None},
        "errors": [{
            "message": "Unauthorized", "path": ["xSUpdateKey"],
            "data": {
                "auth-otp-hash": "synthetic-challenge",
                "auth-phones": [{"id": 72, "phone": "+000000098"}],
                **metadata,
            },
        }],
    }


async def _start_protected_key_rename(transport, context, denial=None):
    client, _, replies, _ = transport
    row = _legacy_key_row()
    snapshot = {"keysList": [row]}
    replies.extend([snapshot, snapshot, _key_rename_otp_denial() if denial is None else denial])
    ref = (await client.execute(ManagementAction.LIST_KEYS, context, None, {}))["items"][0]["key_ref"]
    await client.execute(ManagementAction.RENAME_KEY, context, None, {"alias": "Example QA", "key_ref": ref})


@pytest.mark.parametrize("with_status", [False, True])
async def test_protected_rename_scopes_code_to_one_mutation_and_verifies_readback(
    transport, context, monkeypatch, with_status,
):
    client, calls, replies, _ = transport
    send = client._execute_query_direct
    headers_by_call = []

    async def record_headers(query, variables, headers, **options):
        headers_by_call.append(headers.get("Security"))
        return await send(query, variables, headers, **options)

    monkeypatch.setattr(client, "_execute_query_direct", record_headers)
    with pytest.raises(KeyRenameVerificationRequired) as required:
        await _start_protected_key_rename(transport, context)
    challenge = required.value.challenge
    assert challenge.phone_options == {"0": "••••98"}
    assert "synthetic-challenge" not in repr(challenge)
    assert "+000000098" not in repr(challenge)
    assert len(calls) == 3
    replies.append({"res": "OK"})
    assert await client.execute(ManagementAction.SEND_KEY_RENAME_SMS, context, None, {
        "challenge": challenge, "phone": "0",
    }) == {"sent": True}
    assert calls[-1] == ("mutation", "xSSendOtp", {"recordId": 72, "otpHash": "synthetic-challenge"})
    replies.append({"keysList": [_legacy_key_row()]})
    if with_status:
        replies.extend([{"res": "WAIT", "referenceId": "r"}, {"res": "OK"}])
    else:
        replies.append({"res": "OK", "referenceId": None})
    replies.append({"keysList": [_legacy_key_row(alias="Example QA")]})
    assert await client.execute(ManagementAction.CONFIRM_KEY_RENAME, context, None, {
        "challenge": challenge, "code": "001234",
        "alias": "Unbound alias", "key_ref": "Unbound reference",
    }) == {"alias": "Example QA", "changed": True}
    assert calls[5] == calls[2]
    assert [root for _, root, _ in calls[4:]] == (
        ["xSKeys", "xSUpdateKey", "xSKeyupdStatus", "xSKeys"] if with_status else [
            "xSKeys", "xSUpdateKey", "xSKeys",
        ]
    )
    assert json.loads(headers_by_call[5]) == {"type": "OTP", "token": "001234", "otpHash": "synthetic-challenge"}
    assert sum(header is not None for header in headers_by_call) == 1
    with pytest.raises(MyVerisureError, match="already used"):
        await client.execute(ManagementAction.CONFIRM_KEY_RENAME, context, None, {
            "challenge": challenge, "code": "001234",
        })


@pytest.mark.parametrize("response", [{"res": "OK"}, {"res": "OK", "referenceId": None}])
@pytest.mark.parametrize("changed", [True, False])
async def test_immediate_rename_requires_matching_inventory(transport, context, response, changed):
    client, calls, replies, _ = transport
    row = _key_row()
    snapshot = {"keysList": [row]}
    replies.extend([
        snapshot, snapshot, response,
        {"keysList": [{**row, "alias": "Changed" if changed else "Unexpected"}]},
    ])
    ref = (await client.execute(ManagementAction.LIST_KEYS, context, None, {}))["items"][0]["key_ref"]
    values = {"key_ref": ref, "alias": "Changed"}
    if changed:
        assert await client.execute(ManagementAction.RENAME_KEY, context, None, values) == {
            "alias": "Changed", "changed": True,
        }
    else:
        with pytest.raises(MyVerisureError, match="has not confirmed"):
            await client.execute(ManagementAction.RENAME_KEY, context, None, values)
    assert [root for _, root, _ in calls] == ["xSKeys", "xSKeys", "xSUpdateKey", "xSKeys"]


@pytest.mark.parametrize("metadata", [
    {"auth-otp-hash": ""},
    {"auth-otp-hash": "x" * 1025},
    {"auth-phones": [{"id": 72, "phone": "bad"}]},
    {"auth-phones": [{"id": 2**31, "phone": "0098"}]},
    {"auth-phones": [{"id": 72, "phone": "0098"}, {"id": 72, "phone": "0099"}]},
    {"auth-phones": []},
])
async def test_protected_rename_requires_well_formed_challenge(transport, context, metadata):
    with pytest.raises(MyVerisureError, match="denied permission") as denial:
        await _start_protected_key_rename(transport, context, _key_rename_otp_denial(**metadata))
    assert not isinstance(denial.value, KeyRenameVerificationRequired)


@pytest.mark.parametrize("condition", ["session", "panel", "unsent", "missing", "expiry", "format", "phone"])
async def test_protected_rename_rejects_out_of_order_or_unbound_requests(transport, context, condition):
    client, calls, _, manager = transport
    with pytest.raises(KeyRenameVerificationRequired) as required:
        await _start_protected_key_rename(transport, context)
    challenge = required.value.challenge
    action = ManagementAction.SEND_KEY_RENAME_SMS
    values = {"challenge": challenge, "phone": "0"}
    message = "does not match"
    if condition == "session":
        manager.hash_token = "new-session"
    elif condition == "panel":
        context = replace(context, panel="SDVFSW")
    elif condition == "missing":
        values.pop("challenge")
    elif condition == "expiry":
        challenge.expires_at = 0
        message = "expired"
    elif condition == "phone":
        values["phone"] = "72"
        message = "available phone"
    elif condition in {"unsent", "format"}:
        action = ManagementAction.CONFIRM_KEY_RENAME
        values["code"] = "001234" if condition == "unsent" else "not a code"
        message = "already used" if condition == "unsent" else "six-digit"
    with pytest.raises(MyVerisureError, match=message):
        await client.execute(action, context, None, values)
    assert len(calls) == 3


@pytest.mark.parametrize("condition", ["sms_denied", "changed_flags", "confirmation_denied", "wait_without_reference"])
async def test_protected_rename_never_retries_uncertain_operations(transport, context, condition):
    client, calls, replies, _ = transport
    with pytest.raises(KeyRenameVerificationRequired) as required:
        await _start_protected_key_rename(transport, context)
    challenge = required.value.challenge
    send_values = {"challenge": challenge, "phone": "0"}
    confirm_values = {"challenge": challenge, "code": "001234"}
    replies.append({"res": "ERROR" if condition == "sms_denied" else "OK"})
    if condition == "sms_denied":
        with pytest.raises(MyVerisureError, match="has not confirmed"):
            await client.execute(ManagementAction.SEND_KEY_RENAME_SMS, context, None, send_values)
    else:
        await client.execute(ManagementAction.SEND_KEY_RENAME_SMS, context, None, send_values)
    with pytest.raises(MyVerisureError, match="already used"):
        await client.execute(ManagementAction.SEND_KEY_RENAME_SMS, context, None, send_values)
    if condition != "sms_denied":
        replies.append({"keysList": [_legacy_key_row(controlled=condition == "changed_flags")]})
        if condition != "changed_flags":
            replies.append(_key_rename_otp_denial() if condition == "confirmation_denied" else {"res": "WAIT"})
    with pytest.raises(MyVerisureError) as denied:
        await client.execute(ManagementAction.CONFIRM_KEY_RENAME, context, None, confirm_values)
    assert not isinstance(denied.value, KeyRenameVerificationRequired)
    assert not replies
    assert [root for _, root, _ in calls].count("xSSendOtp") == 1
    assert all(root != "xSKeyupdStatus" for _, root, _ in calls)
    assert [root for _, root, _ in calls].count("xSUpdateKey") == (
        1 if condition in {"sms_denied", "changed_flags"} else 2
    )


async def test_key_rename_expiry_during_read_prevents_the_protected_mutation(transport, context, monkeypatch):
    client, calls, replies, _ = transport
    with pytest.raises(KeyRenameVerificationRequired) as required:
        await _start_protected_key_rename(transport, context)
    challenge = required.value.challenge
    replies.append({"res": "OK"})
    await client.execute(ManagementAction.SEND_KEY_RENAME_SMS, context, None, {"challenge": challenge, "phone": "0"})
    replies.append({"keysList": [_legacy_key_row()]})
    original = client._execute_query_direct

    async def expire_during_read(query, variables, headers, **options):
        result = await original(query, variables, headers, **options)
        challenge.expires_at = 0
        return result

    monkeypatch.setattr(client, "_execute_query_direct", expire_during_read)
    with pytest.raises(MyVerisureError, match="verification has expired"):
        await client.execute(ManagementAction.CONFIRM_KEY_RENAME, context, None, {
            "challenge": challenge, "code": "001234",
        })
    assert ["xSSendOtp", "xSKeys"] == [root for _, root, _ in calls[-2:]]
    assert [root for _, root, _ in calls].count("xSUpdateKey") == 1


async def test_key_rename_expiry_while_paced_skips_the_unsent_inventory_read(transport, context, monkeypatch):
    client, calls, replies, _ = transport
    with pytest.raises(KeyRenameVerificationRequired) as required:
        await _start_protected_key_rename(transport, context)
    challenge = required.value.challenge
    replies.append({"res": "OK"})
    await client.execute(ManagementAction.SEND_KEY_RENAME_SMS, context, None, {"challenge": challenge, "phone": "0"})
    now = challenge.expires_at - 1

    async def expire_while_waiting(delay):
        nonlocal now
        now += 2
        assert delay > 0

    monkeypatch.setattr(management_client.asyncio, "sleep", expire_while_waiting)
    monkeypatch.setattr(management_client, "monotonic", lambda: now)
    client._next_management_request = asyncio.get_running_loop().time() + 1
    before = len(calls)
    with pytest.raises(MyVerisureError, match="verification has expired"):
        await client.execute(ManagementAction.CONFIRM_KEY_RENAME, context, None, {
            "challenge": challenge, "code": "001234",
        })
    assert len(calls) == before


async def test_key_rename_rechecks_deadline_at_provider_admission(transport, context, monkeypatch):
    client, calls, replies, _ = transport
    with pytest.raises(KeyRenameVerificationRequired) as required:
        await _start_protected_key_rename(transport, context)
    challenge = required.value.challenge
    replies.append({"res": "OK"})
    await client.execute(ManagementAction.SEND_KEY_RENAME_SMS, context, None, {"challenge": challenge, "phone": "0"})
    send = client._execute_query_direct

    async def expire_in_provider_queue(query, variables, headers, **options):
        monkeypatch.setattr(management_client, "monotonic", lambda: challenge.expires_at)
        return await send(query, variables, headers, **options)

    monkeypatch.setattr(client, "_execute_query_direct", expire_in_provider_queue)
    before = len(calls)
    with pytest.raises(MyVerisureError, match="verification has expired"):
        await client.execute(ManagementAction.CONFIRM_KEY_RENAME, context, None, {
            "challenge": challenge, "code": "001234",
        })
    assert len(calls) == before


async def test_key_inventory_returns_only_alias_metadata_and_scoped_reference(transport, context):
    client, calls, replies, _ = transport
    replies.append({"keysList": [_key_row(), _key_row(keyType="8"), _key_row(user={})]})
    result = await client.execute(ManagementAction.LIST_KEYS, context, None, {})
    first, unsupported, incomplete = result["items"]
    assert re.fullmatch(r"[a-f0-9]{64}", first.pop("key_ref"))
    assert first == {
        "alias": "Example", "keyType": "1", "activate": True, "controlled": False, "alias_max_length": 25,
    }
    assert unsupported == {"alias": "Example", "keyType": "8", "activate": True, "controlled": False}
    assert incomplete == {"alias": "Example", "keyType": "1", "activate": True, "controlled": False}
    assert [root for _, root, _ in calls] == ["xSKeys"]


@pytest.mark.parametrize("linked_user", [True, False])
async def test_key_rename_preserves_access_and_uses_a_separate_status_input(transport, context, linked_user):
    client, calls, replies, _ = transport
    item = _key_row(user={"idUser": "synthetic-user"} if linked_user else None)
    replies.extend([{"keysList": [item]}, {"keysList": [item]}])
    ref = (await client.execute(ManagementAction.LIST_KEYS, context, None, {}))["items"][0]["key_ref"]
    replies.extend([{"res": "WAIT", "referenceId": "r"}, {"res": "OK"}, {
        "keysList": [{**item, "alias": "Nombre nuevo"}],
    }])
    assert await client.execute(
        ManagementAction.RENAME_KEY, context, None, {"alias": "Nombre nuevo", "key_ref": ref},
    ) == {"alias": "Nombre nuevo", "changed": True}
    expected = {
        "alias": "Nombre nuevo", "lix": 2, "lixCu": "slot-02", "armtype": "3", "workorder": 4,
        "keyType": "1", "serialNumber": "synthetic-serial", "sendEmail": False, "sendPush": True,
        "activate": 0, "controlled": 0, "oldUserId": "synthetic-user" if linked_user else None,
    }
    if linked_user:
        expected["newUserId"] = "synthetic-user"
    assert calls[2] == ("mutation", "xSUpdateKey", {
        "numinst": "installation", "panel": "SDVFAST", "input": expected,
    })
    assert calls[3] == ("query", "xSKeyupdStatus", {
        "numinst": "installation", "panel": "SDVFAST", "referenceId": "r", "counter": 1,
        "input": {"activate": 1, "lixCu": "slot-02", "keyType": "1", "serialNumber": "synthetic-serial"},
    })
    assert calls[4][1] == "xSKeys"


@pytest.mark.parametrize("failure", ["same", "other_key", "duplicate", "incomplete", "too_long", "unconfirmed"])
async def test_key_rename_stops_on_stale_input_or_uncertain_result(transport, context, failure):
    client, calls, replies, _ = transport
    item = _key_row(keyType="0")
    replies.append({"keysList": [item]})
    ref = (await client.execute(ManagementAction.LIST_KEYS, context, None, {}))["items"][0]["key_ref"]
    rows = {
        "other_key": [{**item, "serialNumber": "replacement"}],
        "duplicate": [item, item],
        "incomplete": [{**item, "sendPush": None}],
    }.get(failure, [item])
    replies.append({"keysList": rows})
    if failure == "unconfirmed":
        replies.extend([{"res": "OK", "referenceId": "r"}, {"res": "OK"}, {
            "keysList": [{**item, "alias": "New", "activate": False}],
        }])
    values = {"key_ref": ref, "alias": {"same": "Example", "too_long": "a" * 12}.get(failure, "New")}
    if failure == "same":
        assert await client.execute(ManagementAction.RENAME_KEY, context, None, values) == {
            "alias": "Example", "changed": False,
        }
    else:
        with pytest.raises(MyVerisureError):
            await client.execute(ManagementAction.RENAME_KEY, context, None, values)
    assert sum(kind == "mutation" for kind, _, _ in calls) == (failure == "unconfirmed")


@pytest.mark.parametrize("current,desired", [(True, True), (False, True), (True, False)])
@pytest.mark.parametrize("with_expected", [False, True])
async def test_routine_notification_preference_only_writes_the_requested_flag(transport, context, current, desired, with_expected):
    client, calls, replies, _ = transport
    replies.extend([{"scheduleList": [], "notifOnlyKo": current}, {"notifOnlyKo": current}])
    assert await client.execute(ManagementAction.LIST_ROUTINES, context, None, {}) == {
        "items": [], "notify_only_failures": current, "legal": None,
    }
    changed = current != desired
    if changed:
        replies.extend([{"res": "OK"}, {"notifOnlyKo": desired}])
    assert await client.execute(
        ManagementAction.SET_ROUTINE_NOTIFICATIONS, context, None,
        {"only_failures": desired, **({"expected": current} if with_expected else {})},
    ) == {"notify_only_failures": desired, "changed": changed}
    assert [(root, data) for kind, root, data in calls if kind == "mutation"] == (
        [("xSNotifyScheduler", {"numinst": "installation", "notify": desired})] if changed else []
    )


@pytest.mark.parametrize("setting,readback", [(None, False), (False, False), (False, "true")])
async def test_routine_notification_preference_requires_boolean_observations(transport, context, setting, readback):
    client, calls, replies, _ = transport
    replies.extend([{"notifOnlyKo": setting}, {"res": "OK"}, {"notifOnlyKo": readback}])
    with pytest.raises(MyVerisureError):
        await client.execute(ManagementAction.SET_ROUTINE_NOTIFICATIONS, context, None, {"only_failures": True})
    assert sum(kind == "mutation" for kind, _, _ in calls) == (setting is False)


@pytest.mark.parametrize("value", [None, 1, "true"])
async def test_routine_notification_preference_rejects_non_boolean_intent_before_requests(transport, context, value):
    client, calls, _, _ = transport
    with pytest.raises(MyVerisureError, match="Choose whether"):
        await client.execute(ManagementAction.SET_ROUTINE_NOTIFICATIONS, context, None, {"only_failures": value})
    assert calls == []


@pytest.mark.parametrize("expected", [None, 1, "true", False])
async def test_notification_change_rejects_an_invalid_or_changed_displayed_baseline(transport, context, expected):
    client, calls, replies, _ = transport
    replies.extend([{"notifOnlyKo": True}, {"res": "OK"}, {"notifOnlyKo": False}])
    with pytest.raises(MyVerisureError):
        await client.execute(ManagementAction.SET_ROUTINE_NOTIFICATIONS, context, None,
                             {"only_failures": False, "expected": expected})
    assert not any(kind == "mutation" for kind, _, _ in calls)
    assert len(calls) == (type(expected) is bool)


async def test_changed_preference_is_rejected_even_when_the_requested_value_now_matches(transport, context):
    client, calls, replies, _ = transport
    replies.append({"notifOnlyKo": True})
    with pytest.raises(MyVerisureError, match="changed"):
        await client.execute(ManagementAction.SET_ROUTINE_NOTIFICATIONS, context, None,
                             {"only_failures": True, "expected": False})
    assert len(calls) == 1 and calls[0][0] == "query"


@pytest.mark.parametrize("state", [1, 2, 3])
async def test_battery_delivery_is_scoped_to_current_shipped_case_and_omits_personal_data(transport, context, state):
    client, calls, replies, _ = transport
    snapshot = {"res": "OK", "DIYList": [
        {"idMant": "synthetic-case", "alias": "Detector", "state": state},
        {"idMant": "unshipped-case", "state": 0},
    ]}
    replies.extend([snapshot, snapshot, {
        "res": "OK", "maintenanceId": "synthetic-case", "deliveryDeadlineDate": "2027-01-03",
        "courierCompany": "Example courier", "trackingNumber": "private", "address": "private",
    }])
    cases = await client.execute(ManagementAction.LIST_BATTERY_REPLACEMENTS, context, None, {})
    first, unshipped = cases["items"]
    assert set(first) == {"alias", "state", "case_ref"}
    assert unshipped == {"state": 0}
    assert await client.execute(
        ManagementAction.GET_BATTERY_DELIVERY, context, None, {"case_ref": first["case_ref"]},
    ) == {"deliveryDeadlineDate": "2027-01-03", "courierCompany": "Example courier"}
    assert calls[-1] == ("query", "xSDiyGetBatteriesTracking", {"maintenanceId": "synthetic-case"})


@pytest.mark.parametrize("failure", ["wrong_case", "case_finished", "duplicate", "foreign", "bad_ref"])
async def test_battery_delivery_refuses_stale_cases_and_wrong_responses(transport, context, failure):
    client, calls, replies, _ = transport
    row = {"idMant": "test-case", "state": 2}
    replies.append({"res": "OK", "DIYList": [row]})
    ref = (await client.execute(ManagementAction.LIST_BATTERY_REPLACEMENTS, context, None, {}))["items"][0]["case_ref"]
    observed = {
        "case_finished": [{**row, "state": 4}], "duplicate": [row, row],
        "foreign": [{**row, "idMant": "new-case"}],
    }.get(failure, [row])
    replies.extend([{"res": "OK", "DIYList": observed}, {"res": "OK", "maintenanceId": "other-case"}])
    with pytest.raises(MyVerisureError):
        await client.execute(
            ManagementAction.GET_BATTERY_DELIVERY, context, None, {"case_ref": "bad" if failure == "bad_ref" else ref},
        )
    assert sum(root == "xSDiyGetBatteriesTracking" for _, root, _ in calls) == (failure == "wrong_case")


async def test_battery_delivery_history_projects_supported_milestones(transport, context):
    client, calls, replies, _ = transport
    snapshot = {"res": "OK", "DIYList": [{"idMant": "shipment", "state": 1}]}
    replies.extend([snapshot, snapshot, {"tracking": [
        {"status": "IN_DELIVERY", "date": "2027-01-03T08:30:00Z", "address": "private"},
        {"status": "INCIDENT", "incident": "ABSENT", "date": "2027-01-03T10:00:00+01:00"},
        {"status": "INCIDENT", "incident": "private", "date": "invalid date"},
        {"status": "private"},
    ], "courier": {"contactInfo": "private"}}])
    ref = (await client.execute(ManagementAction.LIST_BATTERY_REPLACEMENTS, context, None, {}))["items"][0]["case_ref"]
    assert await client.execute(
        ManagementAction.GET_BATTERY_DELIVERY_HISTORY, context, None, {"case_ref": ref},
    ) == {"events": [
        {"status": "IN_DELIVERY", "date": "2027-01-03T08:30:00+00:00"},
        {"status": "INCIDENT", "incident": "ABSENT", "date": "2027-01-03T10:00:00+01:00"},
        {"status": "INCIDENT", "incident": None, "date": None},
        {"status": None},
    ]}
    assert calls[-1] == ("query", "xSDiyGetBatteriesTrackingDetails", {"maintenanceId": "shipment"})


@pytest.mark.parametrize("panel,action", [("SDVFAST", "ARMNIGHT"), ("SDVECU", "24")])
@pytest.mark.parametrize("already_active", [False, True])
async def test_smart_activation_uses_one_group_write_and_verifies_the_same_definition(transport, panel, action, already_active):
    client, calls, replies, _ = transport
    ctx = ManagementContext("installation", panel, "permissions", {"60": {}})
    program = smart_row(action=action, active=already_active, userId="synthetic-user")
    reminder = smart_row(kind="REMINDER", active=already_active)
    original = smart_payload([program, reminder])
    replies.extend([original, original, {"res": "OK", "referenceId": "synthetic-ref"},
                    smart_payload([{**reminder, "active": True}, {**program, "active": True}])])
    listed = await client.execute(ManagementAction.LIST_ROUTINES, ctx, None, {"variant": "smart"})
    review, other_member_review = [item["activation"] for item in listed["items"]]
    assert review == other_member_review and "synthetic-user" not in repr(listed) and "smartRoutineId" not in repr(listed)
    values = {"routine_ref": review["routine_ref"], "expected": review["routine_state"]}
    result = await client.execute(ManagementAction.ACTIVATE_SMART_ROUTINE, ctx, None, values)
    assert result["active"] is True and result["changed"] is not already_active
    assert result["routine_ref"] == review["routine_ref"]
    assert (result["routine_state"] == review["routine_state"]) is already_active
    assert [root for _, root, _ in calls] == ["xSSmartRoutines", "xSSmartRoutines"] + ([] if already_active else ["xSUpdateStateSmartRoutine", "xSSmartRoutines"])
    if not already_active:
        assert calls[2] == ("mutation", "xSUpdateStateSmartRoutine", {"numinst": "installation", "smartRoutineId": 7})


@pytest.mark.parametrize("case", ["consent", "no_group", "stale", "different_definition", "still_off", "wait", "timeout", "mutation_challenge", "readback_challenge"])
async def test_smart_activation_never_replays_or_claims_ambiguous_activation(transport, case):
    client, calls, replies, _ = transport
    ctx = ManagementContext("installation", "SDVFAST", "permissions", {"60": {}})
    base = smart_payload([smart_row()])
    review = next(iter(management_client.smart_routine_groups("installation", base).items()))
    before = {
        "consent": smart_payload([smart_row()], False), "no_group": smart_payload([]), "stale": smart_payload([smart_row(action="DARM")]),
    }.get(case, base)
    receipt = {"res": "WAIT", "referenceId": "synthetic"} if case == "wait" else {"res": "OK"}
    if case == "timeout":
        receipt = TimeoutError()
    elif case == "mutation_challenge":
        receipt = challenge("xSUpdateStateSmartRoutine")
    after = {"still_off": base, "different_definition": smart_payload([smart_row(active=True, action="DARM")]),
             "readback_challenge": challenge("xSSmartRoutines")}.get(case, smart_payload([smart_row(active=True)]))
    replies.extend([before, receipt, after])
    values = {"routine_ref": review[0], "expected": review[1].review(review[0])["routine_state"]}
    if case.endswith("_challenge"):
        with pytest.raises(ManagementVerificationRequired) as error:
            await client.execute(ManagementAction.ACTIVATE_SMART_ROUTINE, ctx, None, values)
        assert error.value.operation_accepted is (case == "readback_challenge")
    else:
        with pytest.raises(MyVerisureError):
            await client.execute(ManagementAction.ACTIVATE_SMART_ROUTINE, ctx, None, values)
    roots = [root for _, root, _ in calls]
    assert roots == (["xSSmartRoutines"] if case in {"consent", "no_group", "stale"}
                     else ["xSSmartRoutines", "xSUpdateStateSmartRoutine"] if case in {"wait", "timeout", "mutation_challenge"}
                     else ["xSSmartRoutines", "xSUpdateStateSmartRoutine", "xSSmartRoutines"])


async def test_reminder_only_entitlement_keeps_existing_smart_read_without_an_activation_offer(transport):
    client, calls, replies, _ = transport
    ctx = ManagementContext("installation", "SDVFAST", "permissions", {"62": {}})
    replies.append(smart_payload([smart_row()]))
    result = await client.execute(ManagementAction.LIST_ROUTINES, ctx, None, {"variant": "smart"})
    assert set(result) == {"items"} and "activation" not in result["items"][0]
    with pytest.raises(MyVerisureError):
        await client.execute(ManagementAction.ACTIVATE_SMART_ROUTINE, ctx, None, {"routine_ref": "a" * 64, "expected": "b" * 64})
    assert [root for _, root, _ in calls] == ["xSSmartRoutines"]


@pytest.mark.parametrize("panel,previous_active,desired_active,final_date,reference", [
    ("SDVFAST", False, True, None, None),
    ("SDVFSW", True, False, "2027-03-01", "synthetic-reference"),
    ("SDVFAST", True, True, "2027-03-01", None),
])
async def test_weekly_activation_uses_one_well_scoped_mutation_and_verifies_readback(
    transport, panel, previous_active, desired_active, final_date, reference,
):
    client, calls, replies, _ = transport
    ctx = ManagementContext("installation", panel, "permissions", {"60": {}})
    row = weekly_program(active=previous_active, endDate=final_date)
    raw = {"legal": True, "scheduleList": [row]}
    replies.extend([raw, raw, {"res": "WAIT" if reference else "OK", "referenceId": reference}])
    if reference:
        replies.extend([{"res": "WAIT"}, {"res": "OK"}])
    replies.append({"legal": True, "scheduleList": [{**row, "active": desired_active}]})

    listed = await client.execute(ManagementAction.LIST_ROUTINES, ctx, None, {"variant": "legacy"})
    [item] = listed["items"]
    assert row["idSch"] not in repr(listed)
    intent = {"program_ref": item["program_ref"], "expected": item["program_state"], "active": desired_active}
    result = await client.execute(ManagementAction.SET_PROGRAM_ACTIVE, ctx, None, intent)
    assert result["active"] is desired_active and result["changed"] is (previous_active is not desired_active)
    assert result["program_ref"] == intent["program_ref"]
    assert (result["program_state"] == intent["expected"]) is (previous_active is desired_active)
    roster = ("query", "xSScheduler", {"numinst": "installation"})
    assert calls[:2] == [roster, roster]
    if previous_active is desired_active:
        assert len(calls) == 2
        return
    assert calls[2] == ("mutation", "xSUpdateScheduler", {
        "numinst": "installation", "idSch": row["idSch"], "active": desired_active, "actionSch": "ARMNIGHT",
        "startDate": "01-02-2027", "timeSch": "20:30", "descSch": row["description"], "daysSch": row["days"],
        **({"endDate": "01-03-2027"} if final_date else {}),
    })
    assert calls[3:-1] == ([
        ("query", "xSGetSchedulerConfigurationStatus", {"numinst": "installation", "referenceId": reference, "counter": count})
        for count in (1, 2)
    ] if reference else [])
    assert calls[-1] == roster


@pytest.mark.parametrize("failure,expected_roots", [
    ("partition", []), ("revoked", []), ("invalid_intent", []),
    ("consent", ["xSScheduler"]), ("other_definition", ["xSScheduler"]), ("preflight_challenge", ["xSScheduler"]),
    ("timeout", ["xSScheduler", "xSUpdateScheduler"]), ("mutation_challenge", ["xSScheduler", "xSUpdateScheduler"]),
    ("status_challenge", ["xSScheduler", "xSUpdateScheduler", "xSGetSchedulerConfigurationStatus"]),
    ("no_terminal_status", ["xSScheduler", "xSUpdateScheduler", "xSGetSchedulerConfigurationStatus"]),
    ("readback_challenge", ["xSScheduler", "xSUpdateScheduler", "xSScheduler"]),
    ("unconfirmed", ["xSScheduler", "xSUpdateScheduler", "xSScheduler"]),
    ("missing_target", ["xSScheduler", "xSUpdateScheduler", "xSScheduler"]),
])
async def test_weekly_activation_recovers_from_uncertainty_without_replaying(transport, monkeypatch, failure, expected_roots):
    client, calls, replies, _ = transport
    monkeypatch.setattr(management_client, "_MAX_POLLS", 1)
    ctx = ManagementContext("installation", "SDVECU" if failure == "partition" else "SDVFAST", "permissions",
                            {} if failure == "revoked" else {"60": {}})
    row = weekly_program()
    initial = {"legal": True, "scheduleList": [row]}
    reference, (_, program) = next(iter(management_client.legacy_programs("installation", initial).items()))
    values = {"program_ref": reference, "expected": program.review(reference)["program_state"], "active": True}
    if failure == "invalid_intent":
        values["active"] = 1
    before = {
        "consent": {**initial, "legal": False},
        "other_definition": {**initial, "scheduleList": [{**row, "days": "0100000"}]},
        "preflight_challenge": challenge("xSScheduler"),
    }.get(failure, initial)
    mutation = {
        "timeout": TimeoutError(), "mutation_challenge": challenge("xSUpdateScheduler"),
        "status_challenge": {"res": "OK", "referenceId": "synthetic-status"},
        "no_terminal_status": {"res": "WAIT", "referenceId": "synthetic-status"},
    }.get(failure, {"res": "OK"})
    next_reply = {
        "status_challenge": challenge("xSGetSchedulerConfigurationStatus"), "no_terminal_status": {"res": "WAIT"},
        "readback_challenge": challenge("xSScheduler"), "missing_target": {**initial, "scheduleList": []},
    }.get(failure, initial)
    replies.extend([before, mutation, next_reply])
    if failure.endswith("_challenge"):
        with pytest.raises(ManagementVerificationRequired) as raised:
            await client.execute(ManagementAction.SET_PROGRAM_ACTIVE, ctx, None, values)
        assert raised.value.operation_accepted is (failure in {"status_challenge", "readback_challenge"})
    else:
        with pytest.raises(MyVerisureError):
            await client.execute(ManagementAction.SET_PROGRAM_ACTIVE, ctx, None, values)
    assert [root for _, root, _ in calls] == expected_roots


@pytest.mark.parametrize("end_date,active,status", [(None, True, False), ("2027-03-01", False, True)])
async def test_program_definition_edit_uses_provider_dates_and_confirms_the_same_weekly_rule(transport, context, end_date, active, status):
    client, calls, replies, _ = transport
    initial = {"legal": True, "scheduleList": [weekly_program(active=active, endDate="2027-02-28")]}
    reference, (_, program) = next(iter(management_client.legacy_programs("installation", initial).items()))
    values = weekly_edit(program_ref=reference, expected=program.review(reference)["program_state"], end_date=end_date)
    readback = weekly_program(description=values["name"], startDate=values["start_date"], endDate=end_date,
                              time="06:45:00", days=values["days"], active=active)
    replies.extend([initial, {"res": "WAIT", "referenceId": "synthetic-status"} if status else {"res": "OK"}])
    if status:
        replies.append({"res": "OK"})
    final = {"legal": True, "scheduleList": [readback]}
    replies.append(final)
    result = await client.execute(ManagementAction.EDIT_PROGRAM, context, None, values)
    observed = management_client.legacy_programs("installation", final)[reference][1]
    assert result == {key: value for key, value in values.items() if key != "expected"} | {
        "changed": True, "program_state": observed.review(reference)["program_state"],
    }
    read = ("query", "xSScheduler", {"numinst": "installation"})
    assert calls == [
        read,
        ("mutation", "xSUpdateScheduler", {
            "numinst": "installation", "idSch": "synthetic-program", "actionSch": "ARMNIGHT", "active": active,
            "descSch": values["name"], "startDate": "02-02-2027", "timeSch": "06:45", "daysSch": "0010010",
            **({"endDate": "01-03-2027"} if end_date else {}),
        }),
        *([("query", "xSGetSchedulerConfigurationStatus", {
            "numinst": "installation", "referenceId": "synthetic-status", "counter": 1,
        })] if status else []),
        read,
    ]


@pytest.mark.parametrize("case", ["no_op", "stale", "consent", "mismatch", "challenge"])
async def test_weekly_program_edit_does_not_repeat_or_reissue_a_same_value(transport, context, case):
    client, calls, replies, _ = transport
    row = weekly_program(time="20:30:00")
    current = {"legal": True, "scheduleList": [row]}
    reference, (_, program) = next(iter(management_client.legacy_programs("installation", current).items()))
    values = weekly_edit(program_ref=reference, expected=program.review(reference)["program_state"])
    if case == "no_op":
        values.update(name=program.name, start_date=program.start.isoformat(), end_date=None, time="20:30", days=program.days)
    if case == "stale":
        values["expected"] = "b" * 64
    if case == "consent":
        current["legal"] = False
    replies.extend([current, {"res": "OK"}, challenge("xSScheduler") if case == "challenge" else current])
    if case == "no_op":
        result = await client.execute(ManagementAction.EDIT_PROGRAM, context, None, values)
        assert result["changed"] is False and result["program_state"] == values["expected"]
    elif case == "challenge":
        with pytest.raises(ManagementVerificationRequired) as error:
            await client.execute(ManagementAction.EDIT_PROGRAM, context, None, values)
        assert error.value.operation_accepted is True
    else:
        with pytest.raises(MyVerisureError):
            await client.execute(ManagementAction.EDIT_PROGRAM, context, None, values)
    assert [root for _, root, _ in calls] == ["xSScheduler"] + (["xSUpdateScheduler", "xSScheduler"] if case in {"challenge", "mismatch"} else [])


@pytest.mark.parametrize("poll,end,active", [(False, None, False), (True, "2027-03-01", True)])
async def test_program_creation_checks_the_official_menu_and_reads_back_provider_activation(transport, context, poll, end, active):
    client, calls, replies, _ = transport
    context = replace(context, services=available_program_services("ARM", "PERI"))
    existing = weekly_program(action="ARM")
    previous = roster(existing)
    replies.append(previous)
    result = await client.execute(ManagementAction.LIST_ROUTINES, context, None, {})
    assert result["program_roster"]["actions"] == ["PERI"]
    assert "idSch" not in repr(result) and "synthetic-program" not in repr(result)
    expected = result["program_roster"]["state"]
    values = program_creation(expected=expected, end_date=end)
    created = weekly_program(idSch="added", action="PERI", active=active, description=values["name"],
                             endDate=end, time="06:45:00")
    replies.extend([previous, {"res": "WAIT", "referenceId": "synthetic-reference"} if poll else {"res": "OK"}])
    if poll:
        replies.append({"res": "OK"})
    replies.append(roster(existing, created))
    result = await client.execute(ManagementAction.CREATE_PROGRAM, context, None, values)
    assert result["created"] is True and result["active"] is active
    assert result["name"] == values["name"] and result["mode"] == values["mode"] and result["end_date"] == end
    read = ("query", "xSScheduler", {"numinst": "installation"})
    assert calls == [
        read, read,
        ("mutation", "xSAddScheduler", {"numinst": "installation", "actionSch": "PERI", "startDate": "01-02-2027",
                                     "timeSch": "06:45", "descSch": values["name"], "daysSch": "1000010",
                                     **({"endDate": "01-03-2027"} if end else {})}),
        *([("query", "xSGetSchedulerConfigurationStatus",
            {"numinst": "installation", "referenceId": "synthetic-reference", "counter": 1})] if poll else []),
        read,
    ]


async def test_program_deletion_removes_only_the_reviewed_target_and_preserves_a_read_only_program(transport, context):
    client, calls, replies, _ = transport
    target, other = weekly_program(active=True), weekly_program(idSch="reserved-program", action="ARM")
    before = roster(other, target)
    replies.extend([before, before, {"res": "OK"}, roster(other)])
    result = await client.execute(ManagementAction.LIST_ROUTINES, context, None, {})
    reviewed = result["items"][1]
    request = {"program_ref": reviewed["program_ref"], "expected": reviewed["program_state"], "roster": result["program_roster"]["state"]}
    assert await client.execute(ManagementAction.DELETE_PROGRAM, context, None, request) == {
        "program_ref": reviewed["program_ref"], "program_state": reviewed["program_state"],
        "deleted": True, "name": target["description"],
    }
    read = ("query", "xSScheduler", {"numinst": "installation"})
    assert calls == [read, read, ("mutation", "xSDeleteScheduler", {
        "numinst": "installation", "idSch": target["idSch"], "actionSch": target["action"],
    }), read]


@pytest.mark.parametrize("action", [ManagementAction.CREATE_PROGRAM, ManagementAction.DELETE_PROGRAM])
@pytest.mark.parametrize("outcome", ["consent", "roster", "write_challenge", "read_challenge", "bad_readback", "unchanged"])
async def test_weekly_membership_changes_stop_on_conflict_or_uncertainty(transport, context, action, outcome):
    client, calls, replies, _ = transport
    context = replace(context, services=available_program_services("PERI"))
    target = weekly_program()
    before = roster(target)
    members = management_client.legacy_program_members(context.installation_id, before)
    reference = next(iter(members))
    expected = management_client.legacy_program_roster_state(context.installation_id, members)
    if action is ManagementAction.CREATE_PROGRAM:
        values = program_creation(expected=expected)
        mutation = "xSAddScheduler"
    else:
        reviewed = management_client.legacy_programs(context.installation_id, before)[reference][1]
        values = {"program_ref": reference, "expected": reviewed.review(reference)["program_state"], "roster": expected}
        mutation = "xSDeleteScheduler"
    if outcome == "consent":
        before["legal"] = False
    if outcome == "roster":
        before["scheduleList"].append(weekly_program(idSch="unexpected"))
    replies.extend([before, challenge(mutation) if outcome == "write_challenge" else {"res": "OK"},
                    challenge("xSScheduler") if outcome == "read_challenge" else roster(legal=False) if outcome == "bad_readback" else before])
    if outcome.endswith("_challenge"):
        with pytest.raises(ManagementVerificationRequired) as raised:
            await client.execute(action, context, None, values)
        assert raised.value.operation_accepted is (outcome == "read_challenge")
    else:
        with pytest.raises(MyVerisureError):
            await client.execute(action, context, None, values)
    assert [root for _, root, _ in calls] == ["xSScheduler"] + (
        [] if outcome in {"consent", "roster"} else [mutation] if outcome == "write_challenge" else [mutation, "xSScheduler"])


async def test_full_roster_stays_readable_but_refuses_a_weekly_creation(transport, context):
    client, calls, replies, _ = transport
    context = replace(context, services=available_program_services("PERI"))
    full = roster(*(weekly_program(idSch=f"program-{i}") for i in range(256)))
    replies.extend([full, full])
    view = await client.execute(ManagementAction.LIST_ROUTINES, context, None, {})
    assert len(view["items"]) == 256 and view["program_roster"]["actions"] == []
    with pytest.raises(MyVerisureError, match="list is full"):
        await client.execute(ManagementAction.CREATE_PROGRAM, context, None, program_creation(expected=view["program_roster"]["state"]))
    assert [root for _, root, _ in calls] == ["xSScheduler", "xSScheduler"]


def _reminder(**changes):
    return {
        "idSch": "provider-reminder", "description": "Original reminder", "action": "PERIMETRAL",
        "startDate": "2027-02-01T00:00:00Z", "endDate": None, "days": "1000010", "time": "20:30",
        "active": False, "repeat": True, "prenotification": False,
        "onFly": False, "cancel": False, "postpone": False, "postponeTime": None, **changes,
    }


@pytest.mark.parametrize("override", [
    {"onFly": True}, {"cancel": True}, {"postpone": True}, {"postponeTime": "20:35"},
    {"onFly": None}, {"cancel": 0}, {"postpone": "false"}, {"missing": "onFly"},
    {"missing": "cancel"}, {"missing": "postpone"}, {"missing": "postponeTime"},
])
async def test_reminder_override_or_unknown_state_is_not_offered_for_rename(transport, override):
    client, calls, replies, _ = transport
    context = ManagementContext("installation", "SDVFAST", "permissions", {"62": {}})
    row = _reminder(onFly=False, cancel=False, postpone=False, postponeTime=None)
    if "missing" in override:
        row.pop(override["missing"])
    else:
        row.update(override)
    replies.append({"legal": True, "scheduleList": [row]})
    result = await client.execute(ManagementAction.LIST_ROUTINES, context, None, {"variant": "protect_me"})
    assert "reminder_ref" not in result["items"][0]
    assert not any(kind == "mutation" for kind, _, _ in calls)


@pytest.mark.parametrize("expected", [None, 1, "not-a-digest", "0" * 64])
async def test_reminder_rename_rejects_an_invalid_or_changed_displayed_definition(transport, expected):
    client, calls, replies, _ = transport
    context = ManagementContext("installation", "SDVFAST", "permissions", {"62": {}})
    row = _reminder(onFly=False, cancel=False, postpone=False, postponeTime=None)
    ref = management_client.reminder_reference("installation", row["idSch"])
    replies.extend([{"legal": True, "scheduleList": [row]}, {"res": "OK"},
                    {"legal": True, "scheduleList": [{**row, "description": "New"}]}])
    with pytest.raises(MyVerisureError):
        await client.execute(ManagementAction.RENAME_REMINDER, context, None,
                             {"reminder_ref": ref, "name": "New", "expected": expected})
    assert not any(kind == "mutation" for kind, _, _ in calls)


async def test_duplicate_reminders_do_not_offer_an_ambiguous_edit_reference(transport):
    client, calls, replies, _ = transport
    context = ManagementContext("installation", "SDVFAST", "permissions", {"62": {}})
    replies.append({"legal": True, "scheduleList": [_reminder(), _reminder()]})
    result = await client.execute(ManagementAction.LIST_ROUTINES, context, None, {"variant": "protect_me"})
    assert len(result["items"]) == 2
    assert all("reminder_ref" not in row and "reminder_state" not in row for row in result["items"])
    assert not any(kind == "mutation" for kind, _, _ in calls)


async def test_reminder_list_retains_string_weekdays_through_the_shared_observation_boundary(transport):
    from custom_components.my_verisure.core.application.routine_settings_state import RoutineSettingsState
    client, calls, replies, _ = transport
    context = ManagementContext("installation", "SDVFAST", "permissions", {"62": {}})
    replies.append({"legal": True, "scheduleList": [_reminder()]})
    result = await client.execute(ManagementAction.LIST_ROUTINES, context, None, {"variant": "protect_me"})
    assert result["items"][0]["days"] == "1000010"
    state = RoutineSettingsState()
    token = state.begin(context, "session", ManagementAction.LIST_ROUTINES, {"variant": "protect_me"}, now=0)
    assert state.confirm(token, result, now=0, observed_at=1000)
    item = state.view(context, "session", now=0)["sources"]["protect_me"]["value"]["items"][0]
    assert item["reminder_ref"] == result["items"][0]["reminder_ref"]
    assert item["reminder_state"] == result["items"][0]["reminder_state"]
    assert item["days"] == "1000010" and "idSch" not in item
    assert len(calls) == 1


@pytest.mark.parametrize("end_date", [None, "2027-03-01"])
@pytest.mark.parametrize("with_expected", [False, True])
async def test_rename_reminder_preserves_schedule_condition_and_state(transport, end_date, with_expected):
    client, calls, replies, _ = transport
    context = ManagementContext("installation", "SDVFAST", "permissions", {"62": {}})
    row = _reminder(endDate=end_date)
    snapshot = {"legal": True, "scheduleList": [row]}
    replies.extend([snapshot, snapshot, {"res": "OK"}, {
        "legal": True, "scheduleList": [{**row, "description": "New reminder", "startDate": "2027-02-01"}],
    }])
    reminders = await client.execute(ManagementAction.LIST_ROUTINES, context, None, {"variant": "protect_me"})
    ref = reminders["items"][0]["reminder_ref"]
    assert "idSch" not in reminders["items"][0]
    assert await client.execute(
        ManagementAction.RENAME_REMINDER, context, None, {"reminder_ref": ref, "name": "New reminder",
            **({"expected": reminders["items"][0]["reminder_state"]} if with_expected else {})},
    ) == {"name": "New reminder", "changed": True,
          "reminder_state": management_client.reminder_state("installation", {**row, "description": "New reminder"})}
    variables = {
        "numinst": "installation", "idSch": "provider-reminder", "actionSch": "PERIMETRAL",
        "startDate": "01-02-2027", "timeSch": "20:30", "daysSch": "1000010",
        "active": False, "descSch": "New reminder",
    }
    if end_date:
        variables["endDate"] = "01-03-2027"
    assert calls[2] == ("mutation", "xSUpdateProtectMe", variables)
    assert calls[3][1] == "xSProtectMe"


@pytest.mark.parametrize("change", [{"description": "Changed externally"}, {"time": "20:31"},
                                    {"action": "TOTAL"}, {"active": True}])
async def test_displayed_reminder_definition_is_checked_before_a_name_noop(transport, change):
    client, calls, replies, _ = transport
    context = ManagementContext("installation", "SDVFAST", "permissions", {"62": {}})
    row = _reminder()
    changed = {**row, **change}
    replies.append({"legal": True, "scheduleList": [changed]})
    with pytest.raises(MyVerisureError, match="changed"):
        await client.execute(ManagementAction.RENAME_REMINDER, context, None, {
            "reminder_ref": management_client.reminder_reference("installation", row["idSch"]),
            "name": changed["description"], "expected": management_client.reminder_state("installation", row),
        })
    assert len(calls) == 1 and calls[0][0] == "query"


@pytest.mark.parametrize("active", [True, False])
async def test_reminder_activation_uses_official_edit_and_confirms_full_definition(transport, active):
    client, calls, replies, _ = transport
    context = ManagementContext("installation", "SDVFAST", "permissions", {"62": {}})
    previous = _reminder(active=not active, endDate="2027-03-01")
    current = {**previous, "active": active}
    replies.extend([
        {"legal": True, "scheduleList": [previous]}, {"res": "OK"},
        {"legal": True, "scheduleList": [current]},
    ])
    result = await client.execute(ManagementAction.SET_REMINDER_ACTIVE, context, None, {
        "reminder_ref": management_client.reminder_reference("installation", previous["idSch"]),
        "active": active, "expected": management_client.reminder_state("installation", previous),
    })
    assert result == {"active": active, "changed": True, "reminder_state": management_client.reminder_state("installation", current)}
    assert [root for _, root, _ in calls] == ["xSProtectMe", "xSUpdateProtectMe", "xSProtectMe"]
    assert calls[1] == ("mutation", "xSUpdateProtectMe", {
        "numinst": "installation", "idSch": previous["idSch"], "actionSch": "PERIMETRAL",
        "startDate": "01-02-2027", "endDate": "01-03-2027", "timeSch": "20:30", "daysSch": "1000010",
        "active": active, "descSch": "Original reminder",
    })


@pytest.mark.parametrize("invalid", [{}, {"expected": None}, {"expected": "wrong"}, {"active": 0}])
async def test_reminder_activation_requires_an_explicit_reviewed_baseline_before_dispatch(transport, invalid):
    client, calls, _, _ = transport
    context = ManagementContext("installation", "SDVFAST", "permissions", {"62": {}})
    row = _reminder()
    values = {"reminder_ref": management_client.reminder_reference("installation", row["idSch"]), "active": True}
    if "active" in invalid:
        values["expected"] = management_client.reminder_state("installation", row)
    with pytest.raises(MyVerisureError):
        await client.execute(ManagementAction.SET_REMINDER_ACTIVE, context, None, {**values, **invalid})
    assert not calls


@pytest.mark.parametrize("failure", ["stale", "consent", "duplicate", "changed_condition", "wrong_active", "unchanged"])
async def test_reminder_activation_is_reconciled_without_replaying_or_publishing_ambiguity(transport, failure):
    client, calls, replies, _ = transport
    context = ManagementContext("installation", "SDVFSW", "permissions", {"62": {}})
    row = _reminder(active=failure == "unchanged")
    reference = management_client.reminder_reference("installation", row["idSch"])
    expected = management_client.reminder_state("installation", row)
    first = {"legal": failure != "consent", "scheduleList": [row, row] if failure == "duplicate" else [row]}
    if failure == "stale":
        first["scheduleList"] = [{**row, "time": "20:40"}]
    observed = {**row, "active": failure != "wrong_active"}
    if failure == "changed_condition":
        observed["action"] = "PARCIAL"
    replies.extend([first, {"res": "OK"}, {"legal": True, "scheduleList": [observed]}])
    values = {"reminder_ref": reference, "active": True, "expected": expected}
    if failure == "unchanged":
        assert await client.execute(ManagementAction.SET_REMINDER_ACTIVE, context, None, values) == {
            "active": True, "changed": False, "reminder_state": expected,
        }
    else:
        with pytest.raises(MyVerisureError):
            await client.execute(ManagementAction.SET_REMINDER_ACTIVE, context, None, values)
    roots = [root for _, root, _ in calls]
    assert roots == (["xSProtectMe", "xSUpdateProtectMe", "xSProtectMe"]
                     if failure in ("changed_condition", "wrong_active") else ["xSProtectMe"])


@pytest.mark.parametrize("stage,auth_type", [("mutation", "OTP"), ("readback", "OTP"), ("readback", "NATIVE")])
async def test_reminder_activation_stops_at_verification_and_marks_accepted_writes(transport, stage, auth_type):
    client, calls, replies, _ = transport
    context = ManagementContext("installation", "SDVFAST", "permissions", {"62": {}})
    row = _reminder()
    replies.append({"legal": True, "scheduleList": [row]})
    if stage == "readback":
        replies.extend([{"res": "OK"}, challenge("xSProtectMe", auth_type=auth_type)])
    else:
        replies.append(challenge("xSUpdateProtectMe", auth_type=auth_type))
    with pytest.raises(ManagementVerificationRequired) as error:
        await client.execute(ManagementAction.SET_REMINDER_ACTIVE, context, None, {
            "reminder_ref": management_client.reminder_reference("installation", row["idSch"]),
            "active": True, "expected": management_client.reminder_state("installation", row),
        })
    assert error.value.operation_accepted is (stage == "readback")
    assert error.value.reason == ("sms_verification_required" if auth_type == "OTP" else "official_app_verification_required")
    assert [root for _, root, _ in calls] == ["xSProtectMe", "xSUpdateProtectMe"] + (["xSProtectMe"] if stage == "readback" else [])


@pytest.mark.parametrize("end", [None, "2028-03-05"])
async def test_reminder_schedule_preserves_definition_and_confirms_finite_or_indefinite_validity(transport, end):
    client, calls, replies, _ = transport
    context = ManagementContext("installation", "SDVFAST", "permissions", {"62": {}})
    previous = _reminder(active=True, endDate="2027-03-01" if end is None else None)
    current = {**previous, "startDate": "2028-02-29T00:00:00.000Z", "endDate": end, "time": "18:45:00", "days": "1010000"}
    replies.extend([
        {"legal": True, "scheduleList": [previous]}, {"res": "OK"}, {"legal": True, "scheduleList": [current]},
    ])
    desired = {"start_date": "2028-02-29", "end_date": end, "time": "18:45", "days": "1010000"}
    result = await client.execute(ManagementAction.SET_REMINDER_SCHEDULE, context, None, {
        "reminder_ref": management_client.reminder_reference("installation", previous["idSch"]),
        "expected": management_client.reminder_state("installation", previous), **desired,
    })
    assert result == {**desired, "changed": True, "reminder_state": management_client.reminder_state("installation", current)}
    assert [root for _, root, _ in calls] == ["xSProtectMe", "xSUpdateProtectMe", "xSProtectMe"]
    assert calls[1] == ("mutation", "xSUpdateProtectMe", {
        "numinst": "installation", "idSch": previous["idSch"], "actionSch": "PERIMETRAL", "active": True,
        "descSch": "Original reminder", "startDate": "29-02-2028", "timeSch": "18:45", "daysSch": "1010000",
        **({"endDate": "05-03-2028"} if end else {}),
    })


@pytest.mark.parametrize("failure", ["noop", "baseline", "consent", "readback_time", "readback_days", "readback_active", "sms"])
async def test_reminder_schedule_requires_fresh_scope_and_never_retries_an_ambiguous_write(transport, failure):
    client, calls, replies, _ = transport
    context = ManagementContext("installation", "SDVFSW", "permissions", {"62": {}})
    row = _reminder(time="20:30:00")
    expected = management_client.reminder_state("installation", row)
    time = "20:30" if failure == "noop" else "20:35"
    values = {"reminder_ref": management_client.reminder_reference("installation", row["idSch"]), "expected": expected,
              "start_date": "2027-02-01", "end_date": None, "time": time, "days": "1000010"}
    initial = {**row, "description": "Changed externally"} if failure == "baseline" else row
    observed = {**row, "time": time, **{
        "readback_time": {"time": "20:35:12"}, "readback_days": {"days": "1000001"}, "readback_active": {"active": True},
    }.get(failure, {})}
    replies.extend([
        {"legal": failure != "consent", "scheduleList": [initial]}, {"res": "OK"},
        challenge("xSProtectMe") if failure == "sms" else {"legal": True, "scheduleList": [observed]},
    ])
    if failure == "noop":
        result = await client.execute(ManagementAction.SET_REMINDER_SCHEDULE, context, None, values)
        assert result["changed"] is False and result["reminder_state"] == expected
    elif failure == "sms":
        with pytest.raises(ManagementVerificationRequired) as error:
            await client.execute(ManagementAction.SET_REMINDER_SCHEDULE, context, None, values)
        assert error.value.operation_accepted is True
    else:
        with pytest.raises(MyVerisureError):
            await client.execute(ManagementAction.SET_REMINDER_SCHEDULE, context, None, values)
    roots = [root for _, root, _ in calls]
    assert roots == (["xSProtectMe"] if failure in {"noop", "baseline", "consent"}
                     else ["xSProtectMe", "xSUpdateProtectMe", "xSProtectMe"])


@pytest.mark.parametrize("end", [None, "2028-03-05"])
@pytest.mark.parametrize("mode,services", [("PARCIAL", {"62": {}}), ("PERIMETRAL", {"62": {}, "33": {}})])
async def test_reminder_creation_verifies_one_new_identity_and_full_schedule(transport, end, mode, services):
    client, calls, replies, _ = transport
    context = ManagementContext("installation", "SDVFAST", "permissions", services)
    existing = _reminder(idSch="old", postpone=True)
    new = _reminder(idSch="new", description="New synthetic reminder", action=mode, startDate="2028-02-29T00:00:00Z",
                    endDate=end, time="18:45:00", days="0100000", active=True)
    initial = {"legal": True, "scheduleList": [existing]}
    replies.extend([initial, initial, {"res": "OK", "msg": "Provider ack without identity"}, {"legal": True, "scheduleList": [new, existing]}])
    listed = await client.execute(ManagementAction.LIST_ROUTINES, context, None, {"variant": "protect_me"})
    assert mode in listed["creation"]["conditions"]
    assert "reminder_ref" not in listed["items"][0]
    desired = {"start_date": "2028-02-29", "end_date": end, "time": "18:45", "days": "0100000",
               "name": "New synthetic reminder", "condition": mode}
    result = await client.execute(ManagementAction.CREATE_REMINDER, context, None, {**desired, "expected": listed["creation"]["expected"]})
    assert result == {**desired, "created": True, "active": True,
                      "reminder_ref": management_client.reminder_reference("installation", "new"),
                      "reminder_state": management_client.reminder_state("installation", new)}
    assert [root for _, root, _ in calls] == ["xSProtectMe", "xSProtectMe", "xSAddProtectMe", "xSProtectMe"]
    assert calls[2] == ("mutation", "xSAddProtectMe", {"numinst": "installation", "actionSch": mode,
        "startDate": "29-02-2028", "descSch": "New synthetic reminder", "timeSch": "18:45", "daysSch": "0100000",
        **({"endDate": "05-03-2028"} if end else {}),
    })
    query = management_client.q.CREATE_REMINDER.document
    assert "repeat: true" in query and "prenotification: false" in query
    assert "active:" not in query and "idSch" not in query


@pytest.mark.parametrize("failure", ["consent", "duplicate", "stale", "limit", "bad_condition", "timeout", "missing_readback",
                                      "multiple_new", "write_challenge", "readback_challenge"])
async def test_reminder_creation_fails_closed_and_never_replays_transport(transport, failure):
    client, calls, replies, _ = transport
    context = ManagementContext("installation", "SDVFSW", "permissions", {"62": {}})
    row = _reminder(idSch="old")
    original_rows = [_reminder(idSch=f"row-{index}") for index in range(256)] if failure == "limit" else [row]
    original = {"legal": True, "scheduleList": original_rows}
    members = management_client.reminder_members("installation", original)
    assert members is not None
    expected = management_client.reminder_roster_state("installation", members)
    before = {"legal": failure != "consent", "scheduleList": {
        "duplicate": [row, row], "stale": [],
    }.get(failure, original_rows)}
    new = _reminder(idSch="new", description="New synthetic reminder", action="PARCIAL", startDate="2028-02-29",
                    time="18:45", days="0100000")
    after = {"legal": True, "scheduleList": [row, new, {**new, "idSch": "parallel"}] if failure == "multiple_new" else None}
    replies.extend([
        before, TimeoutError() if failure == "timeout" else challenge("xSAddProtectMe") if failure == "write_challenge" else {"res": "OK"},
        challenge("xSProtectMe") if failure == "readback_challenge" else after,
    ])
    desired = {"expected": expected, "start_date": "2028-02-29", "end_date": None, "time": "18:45", "days": "0100000",
               "name": "New synthetic reminder", "condition": "PERIMETRAL" if failure == "bad_condition" else "PARCIAL"}
    if failure.endswith("_challenge"):
        with pytest.raises(ManagementVerificationRequired) as error:
            await client.execute(ManagementAction.CREATE_REMINDER, context, None, desired)
        assert error.value.operation_accepted is (failure == "readback_challenge")
    else:
        with pytest.raises(MyVerisureError):
            await client.execute(ManagementAction.CREATE_REMINDER, context, None, desired)
    roots = [root for _, root, _ in calls]
    if failure == "bad_condition":
        assert not roots
    elif failure in {"consent", "duplicate", "stale", "limit"}:
        assert roots == ["xSProtectMe"]
    elif failure in {"timeout", "write_challenge"}:
        assert roots == ["xSProtectMe", "xSAddProtectMe"]
    else:
        assert roots == ["xSProtectMe", "xSAddProtectMe", "xSProtectMe"]


@pytest.mark.parametrize("size", [0, 256])
async def test_reminder_list_offers_creation_only_with_room_for_confirmable_new_identity(transport, size):
    client, calls, replies, _ = transport
    context = ManagementContext("installation", "SDVFAST", "permissions", {"62": {}})
    replies.append({"legal": True, "scheduleList": [_reminder(idSch=f"row-{index}") for index in range(size)]})
    listed = await client.execute(ManagementAction.LIST_ROUTINES, context, None, {"variant": "protect_me"})
    assert len(listed["items"]) == size and ("creation" in listed) is (size == 0)
    assert [root for _, root, _ in calls] == ["xSProtectMe"]


@pytest.mark.parametrize("override", [False, True])
async def test_reminder_deletion_targets_one_raw_identity_and_preserves_every_other_identity(transport, override):
    client, calls, replies, _ = transport
    context = ManagementContext("installation", "SDVFAST", "permissions", {"62": {}})
    row = _reminder(idSch="synthetic-deletion", postpone=override, postponeTime=5 if override else None)
    other, added = _reminder(idSch="other"), _reminder(idSch="unrelated-addition")
    previous = {"legal": True, "scheduleList": [row, other]}
    replies.extend([previous, previous, {"res": "OK", "msg": "ack"}, {"legal": True, "scheduleList": [added, other]}])
    listed = await client.execute(ManagementAction.LIST_ROUTINES, context, None, {"variant": "protect_me"})
    item = listed["items"][0]
    review = item["deletion"]
    assert review == {"reminder_ref": management_client.reminder_reference("installation", row["idSch"]),
                      "expected": management_client.reminder_deletion_state("installation", row)}
    assert ("reminder_state" in item) is not override
    assert await client.execute(ManagementAction.DELETE_REMINDER, context, None, review) == {
        "deleted": True, "name": row["description"], "reminder_ref": review["reminder_ref"], "deletion_state": review["expected"],
    }
    assert [root for _, root, _ in calls] == ["xSProtectMe", "xSProtectMe", "xSDeleteProtectMe", "xSProtectMe"]
    assert calls[2] == ("mutation", "xSDeleteProtectMe", {"numinst": "installation", "idSch": row["idSch"]})


@pytest.mark.parametrize("failure", ["bad_review", "revoked", "before_missing", "duplicate", "changed", "target_absent", "readback_missing",
    "still_present", "other_missing", "timeout", "mutation_challenge", "readback_challenge"])
async def test_reminder_deletion_never_replays_or_confirms_an_ambiguous_result(transport, failure):
    client, calls, replies, _ = transport
    context = ManagementContext("installation", "SDVFSW", "permissions", {} if failure == "revoked" else {"62": {}})
    row = _reminder(idSch="reviewed", postpone=True, postponeTime=5)
    other = _reminder(idSch="other")
    previous = {"legal": True, "scheduleList": {
        "before_missing": None, "duplicate": [row, row, other], "changed": [{**row, "postponeTime": 6}, other], "target_absent": [other],
    }.get(failure, [row, other])}
    current = {"legal": True, "scheduleList": {"readback_missing": None, "still_present": [row, other], "other_missing": []}.get(failure, [other])}
    replies.extend([
        previous, TimeoutError() if failure == "timeout" else challenge("xSDeleteProtectMe") if failure == "mutation_challenge" else {"res": "OK"},
        challenge("xSProtectMe") if failure == "readback_challenge" else current,
    ])
    review = {"reminder_ref": management_client.reminder_reference("installation", row["idSch"]),
              "expected": "invalid" if failure == "bad_review" else management_client.reminder_deletion_state("installation", row)}
    if failure.endswith("_challenge"):
        with pytest.raises(ManagementVerificationRequired) as error:
            await client.execute(ManagementAction.DELETE_REMINDER, context, None, review)
        assert error.value.operation_accepted is (failure == "readback_challenge")
    else:
        with pytest.raises(MyVerisureError):
            await client.execute(ManagementAction.DELETE_REMINDER, context, None, review)
    roots = [root for _, root, _ in calls]
    if failure in {"revoked", "bad_review"}:
        assert not roots
    elif failure in {"before_missing", "duplicate", "changed", "target_absent"}:
        assert roots == ["xSProtectMe"]
    elif failure in {"timeout", "mutation_challenge"}:
        assert roots == ["xSProtectMe", "xSDeleteProtectMe"]
    else:
        assert roots == ["xSProtectMe", "xSDeleteProtectMe", "xSProtectMe"]


@pytest.mark.parametrize("failure", ["pending_consent", "incomplete_definition", "incomplete_roster"])
async def test_reminder_list_omits_deletion_preview_if_evidence_is_incomplete(transport, failure):
    client, calls, replies, _ = transport
    context = ManagementContext("installation", "SDVFAST", "permissions", {"62": {}})
    row = _reminder(postpone=True, postponeTime=None)
    if failure == "incomplete_definition":
        row.pop("postponeTime")
    replies.append({"legal": failure != "pending_consent", "scheduleList": [row, _reminder(idSch=None)] if failure == "incomplete_roster" else [row]})
    response = await client.execute(ManagementAction.LIST_ROUTINES, context, None, {"variant": "protect_me"})
    assert "deletion" not in response["items"][0]
    assert [root for _, root, _ in calls] == ["xSProtectMe"]


@pytest.mark.parametrize("changed", [{"postpone": True}, {"onFly": True}, {"cancel": True}, {"postponeTime": "20:35"}])
async def test_a_post_write_override_cannot_be_reported_as_confirmed(transport, changed):
    client, calls, replies, _ = transport
    context = ManagementContext("installation", "SDVFAST", "permissions", {"62": {}})
    row = _reminder()
    replies.extend([{"legal": True, "scheduleList": [row]}, {"res": "OK"},
                    {"legal": True, "scheduleList": [{**row, "description": "New", **changed}]}])
    with pytest.raises(MyVerisureError):
        await client.execute(ManagementAction.RENAME_REMINDER, context, None, {
            "reminder_ref": management_client.reminder_reference("installation", row["idSch"]),
            "name": "New", "expected": management_client.reminder_state("installation", row),
        })
    assert sum(kind == "mutation" for kind, _, _ in calls) == 1


@pytest.mark.parametrize("invalid", [
    {"action": "OTHER"}, {"active": 0}, {"repeat": False}, {"prenotification": True},
    {"days": "0000000"}, {"time": "25:00"}, {"startDate": None}, {"startDate": "2027-02-31"},
    {"startDate": "2027-01-01T11:00:00Z"}, {"endDate": "2027-01-30"},
])
async def test_incomplete_reminder_has_no_edit_reference(transport, invalid):
    client, calls, replies, _ = transport
    context = ManagementContext("installation", "SDVFAST", "permissions", {"62": {}})
    replies.append({"legal": True, "scheduleList": [_reminder(**invalid)]})
    result = await client.execute(ManagementAction.LIST_ROUTINES, context, None, {"variant": "protect_me"})
    assert "reminder_ref" not in result["items"][0]
    assert [root for _, root, _ in calls] == ["xSProtectMe"]


@pytest.mark.parametrize("failure", ["same", "unknown", "duplicate", "change_condition", "terms_missing"])
async def test_reminder_mutation_is_bounded_by_fresh_record_and_readback(transport, failure):
    client, calls, replies, _ = transport
    context = ManagementContext("installation", "SDVFAST", "permissions", {"62": {}})
    row = _reminder(action="PARCIAL", startDate="2027-02-01T00:00:00.000Z")
    snapshot = {"legal": True, "scheduleList": [row]}
    replies.append(snapshot)
    ref = (await client.execute(
        ManagementAction.LIST_ROUTINES, context, None, {"variant": "protect_me"},
    ))["items"][0]["reminder_ref"]
    replies.append({
        "legal": failure != "terms_missing",
        "scheduleList": {"unknown": [], "duplicate": [row, row]}.get(failure, [row]),
    })
    if failure == "change_condition":
        replies.extend([{"res": "OK"}, {"legal": True, "scheduleList": [
            {**row, "description": "New", "action": "TOTAL"},
        ]}])
    name = "Original reminder" if failure == "same" else "New"
    values = {"reminder_ref": ref, "name": name}
    if failure == "same":
        assert await client.execute(ManagementAction.RENAME_REMINDER, context, None, values) == {
            "name": name, "changed": False, "reminder_state": management_client.reminder_state("installation", row),
        }
    else:
        with pytest.raises(MyVerisureError):
            await client.execute(ManagementAction.RENAME_REMINDER, context, None, values)
    assert sum(kind == "mutation" for kind, _, _ in calls) == (failure == "change_condition")


@pytest.mark.parametrize("legal,id_sch,name", [(True, None, ""), (False, "id", "\n")])
async def test_reminder_without_consent_or_id_can_only_be_read(transport, legal, id_sch, name):
    client, calls, replies, _ = transport
    context = ManagementContext("installation", "SDVFAST", "permissions", {"62": {}})
    replies.append({"legal": legal, "scheduleList": [_reminder(idSch=id_sch)]})
    result = await client.execute(ManagementAction.LIST_ROUTINES, context, None, {"variant": "protect_me"})
    assert "reminder_ref" not in result["items"][0]
    with pytest.raises(MyVerisureError, match="printable characters"):
        await client.execute(
            ManagementAction.RENAME_REMINDER, context, None, {"reminder_ref": "a" * 64, "name": name},
        )
    assert len(calls) == 1


async def test_partitioned_installation_access_projection_preserves_known_permissions(transport):
    client, calls, replies, _ = transport
    context = ManagementContext("installation", "SDVECU", "permissions", {})
    replies.append([
        {
            "alias": "Example", "role": "OWNER", "appAccess": False, "hasPin": True,
            "login": "private", "email": "private", "phone": "private", "pin": "private",
            "armModesPermissions": [{"id": "P1", "armModes": [
                {"id": "M1", "userPermissions": {"leaveState": False, "enterState": True}},
                {"id": "M2", "userPermissions": {"leaveState": "unknown"}},
                {"id": "M3", "userPermissions": None},
            ]}, {"id": None}],
        },
        {"alias": "Other", "hasPin": None},
    ])
    assert await client.execute(ManagementAction.LIST_INSTALLATION_USERS, context, None, {}) == {"items": [
        {"alias": "Example", "role": "OWNER", "app_access": False, "has_pin": True, "partitions": [
            {"id": "P1", "modes": [
                {"id": "M1", "leaveState": False, "enterState": True},
                {"id": "M2", "leaveState": None, "enterState": None},
                {"id": "M3"},
            ]},
        ]},
        {"alias": "Other"},
    ]}
    assert calls == [("query", "xSUsers", {"numinst": "installation", "panel": "SDVECU"})]


@pytest.mark.parametrize("reply", [{}, [{"armModesPermissions": [{"id": "P", "armModes": [{"id": None}]}]}]])
async def test_installation_access_rejects_malformed_roster_or_permission_id(transport, reply):
    client, calls, replies, _ = transport
    context = ManagementContext("installation", "SDVECU", "permissions", {})
    replies.append(reply)
    with pytest.raises(MyVerisureError):
        await client.execute(ManagementAction.LIST_INSTALLATION_USERS, context, None, {})
    assert len(calls) == 1


async def test_legacy_panel_cannot_query_partitioned_roster(transport, context):
    client, calls, _, _ = transport
    with pytest.raises(MyVerisureError, match="unavailable"):
        await client.execute(ManagementAction.LIST_INSTALLATION_USERS, context, None, {})
    assert calls == []


async def test_invalid_confirmation_slot_leaves_appointment_change_unconfirmed(transport, appointments):
    client, calls, replies, _ = transport
    context, reference = appointments
    replies.extend([
        _maintenance_snapshot(), _maintenance_availability(), {"res": "OK"},
        _maintenance_snapshot(visit_date="2027-01-09", slot="unknown"),
    ])
    with pytest.raises(MyVerisureError, match="has not confirmed"):
        await client.execute(ManagementAction.SCHEDULE_MAINTENANCE, context, None, {
            "appointment_ref": reference, "date": "2027-01-09", "slot": "9-13", "confirm": True,
        })
    assert sum(kind == "mutation" for kind, _, _ in calls) == 1
