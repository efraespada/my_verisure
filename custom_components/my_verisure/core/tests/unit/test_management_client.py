"""Contract tests for installation management with synthetic provider responses."""

from copy import deepcopy
import re
from unittest.mock import AsyncMock, Mock

import pytest

from custom_components.my_verisure.core.api import management_client
from custom_components.my_verisure.core.api.management_client import ManagementClient
from custom_components.my_verisure.core.application.device_inventory import InventoryDevice
from custom_components.my_verisure.core.application.exceptions import (
    MyVerisureAuthenticationError, MyVerisureError, MyVerisureServiceBlockedError,
)
from custom_components.my_verisure.core.application.management import ManagementAction, ManagementContext


@pytest.fixture
def context():
    return ManagementContext("installation", "SDVFAST", "permissions", {
        "508": {"generic_config": {"attributes": [{"key": "DevicesPanelConfg", "value": "1"}]}},
        "511": {}, "509": {}, "66": {}, "40": {}, "60": {},
    })


@pytest.fixture
def sensor():
    return InventoryDevice(("1", "MG", "registry-id"), "MG", "Contact", "06", True)


@pytest.fixture
def transport(monkeypatch):
    calls = []
    replies = []
    manager = Mock(hash_token="session", get_current_session_data=Mock(return_value={"user": "owner"}))

    async def execute(query, variables, headers):
        operation = re.match(r"(query|mutation) (\w+)\(", query)
        assert operation is not None
        kind, root = operation.groups()
        assert headers["numinst"] == "installation" and headers["x-capabilities"] == "permissions"
        calls.append((kind, root, deepcopy(variables)))
        reply = replies.pop(0)
        if isinstance(reply, BaseException):
            raise reply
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
    replies.extend([{"res": "WAIT", "referenceId": "r"}, {"res": "WAIT"}, {"res": "OK"}])
    assert await client.execute(action, context, sensor, values) == payload
    status_scope = {} if action is ManagementAction.RENAME_DEVICE else {"panel": "SDVFAST"}
    assert calls == [
        ("mutation", root, {"numinst": "installation", "panel": "SDVFAST", **expected}),
        ("query", root + "Status", {"numinst": "installation", **status_scope, "referenceId": "r", "counter": 1}),
        ("query", root + "Status", {"numinst": "installation", **status_scope, "referenceId": "r", "counter": 2}),
    ]


@pytest.mark.parametrize("terminal", [{"res": "ERROR", "msg": "secret"}, None, {"res": "WAIT"}])
async def test_uncertain_write_is_never_replayed(transport, context, sensor, terminal, monkeypatch):
    monkeypatch.setattr(management_client, "_MAX_POLLS", 1)
    client, calls, replies, _ = transport
    replies.extend([{"res": "OK", "referenceId": "r"}, terminal])
    with pytest.raises(MyVerisureError, match="has not confirmed") as error:
        await client.execute(ManagementAction.RENAME_DEVICE, context, sensor, {"alias": "New"})
    assert "secret" not in str(error.value)
    assert [kind for kind, _, _ in calls] == ["mutation", "query"]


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
    send = AsyncMock(side_effect=lambda *args: _change_session(manager, *args))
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
        {"res": "WAIT", "referenceId": "r2"}, {"res": "OK"},
    ])
    current = await client.execute(ManagementAction.GET_ENTRY_EXIT_DELAYS, context, None, {})
    assert current == {
        "entry_time_total": 30, "exit_time_total": 60, "entry_time_partial": None,
        "exit_time_partial": 90, "write_options": {"entry": [30, 45, 60], "exit": [60, 75, 90, 120]},
    }
    assert calls[0][2]["user"] == calls[1][2]["user"] == "owner"
    values = {**current, "entry_time_partial": 45}
    values.pop("write_options")
    result = await client.execute(ManagementAction.SET_ENTRY_EXIT_DELAYS, context, None, values)
    assert result == values
    assert calls[2] == ("mutation", "xSUpdatePanelConfig", {
        "numinst": "installation", "panel": "SDVFAST",
        "delayEnter": 30, "delayExit": 60, "delayEnterPartial": 45, "delayExitPartial": 90,
    })


@pytest.mark.parametrize("entitled", [True, False])
async def test_delay_validation_and_positive_permission(transport, context, entitled):
    client, calls, _, _ = transport
    if not entitled:
        context = ManagementContext("installation", "SDVFAST", "permissions", {})
    with pytest.raises(MyVerisureError, match="not offered" if entitled else "unavailable"):
        await client.execute(ManagementAction.SET_ENTRY_EXIT_DELAYS, context, None, {"entry_time_total": 31})
    assert calls == []


async def test_read_partition_delays(transport):
    client, calls, replies, _ = transport
    context = ManagementContext("installation", "SDVECU", "permissions", {"511": {}, "509": {}})
    replies.append({"res": "OK", "alarmPartitions": [
        {"id": "MAIN", "name": "Home", "private": "secret", "armModes": [{"id": "TOTAL", "entryTime": 30}]},
    ]})
    assert await client.execute(ManagementAction.GET_ENTRY_EXIT_DELAYS, context, None, {}) == {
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
    replies.append({"res": "WAIT", "referenceId": "r"})
    with pytest.raises(MyVerisureError, match="has not confirmed"):
        await client.execute(ManagementAction.RENAME_DEVICE, context, sensor, {"alias": "New"})
    assert [item[0] for item in calls] == ["mutation", "mutation"]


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
    assert await client.execute(ManagementAction.GET_COMFORT, context, None, {}) == {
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
    ) == {"items": [{"description": "Routine", "days": [1]}]}
    assert calls == [("query", root, {"numinst": "installation"})]


async def test_requested_routine_source_requires_its_own_entitlement(transport, context):
    client, calls, _, _ = transport
    with pytest.raises(MyVerisureError, match="source is unavailable"):
        await client.execute(ManagementAction.LIST_ROUTINES, context, None, {"variant": "door_lock"})
    assert calls == []


@pytest.mark.parametrize("device", [
    None,
    InventoryDevice(("1", "MG", "registry-id"), "MG", "Contact", None, True),
    InventoryDevice(("1", "MG", "registry-id"), "MG", "Contact", "06", False),
    InventoryDevice(("41", "MG", "registry-id"), "MG", "Contact", "06", True),
    InventoryDevice(("1", "YR", "registry-id"), "YR", "Perimeter", "06", True),
])
async def test_sensor_mode_capability_check_precedes_any_request(transport, context, device):
    client, calls, _, _ = transport
    with pytest.raises(MyVerisureError, match="unavailable"):
        await client.execute(ManagementAction.GET_SENSOR_MODES, context, device, {})
    assert calls == []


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
