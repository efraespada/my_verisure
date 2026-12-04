"""Read spontaneous-notification state without initiating panel radio checks.

Generated with ha-integration@aurora-smart-home v1.1.0
https://github.com/tonylofgren/aurora-smart-home
"""

from unittest.mock import AsyncMock, Mock

import pytest

from custom_components.my_verisure.core.api.alarm_client import AlarmClient
from custom_components.my_verisure.core.api.exceptions import MyVerisureError
from custom_components.my_verisure.core.application.alarm_status_service import (
    AlarmStatusService,
)
from custom_components.my_verisure.core.file_manager import FileManager
from custom_components.my_verisure.core.session_manager import SessionManager


@pytest.mark.parametrize("code", ["D", "E", "Q", "C", "unmapped-provider-mode"])
async def test_native_current_status_reader_maps_or_preserves_unknown_without_radio(
    tmp_path, code
):
    client = AlarmClient(SessionManager(file_manager=FileManager(tmp_path)))
    client._get_current_credentials = Mock(
        return_value=("synthetic-session", {"user": "synthetic"})
    )
    client._execute_query_direct = AsyncMock(
        return_value={"data": {"xSStatus": {"status": code}}}
    )
    client._execute_check_alarm_direct = AsyncMock(
        side_effect=AssertionError("no radio mutation")
    )
    result = await client.get_current_alarm_status(
        "synthetic-house", "synthetic-panel", "synthetic-caps"
    )
    assert result == AlarmStatusService.from_panel_code(code)
    assert client._execute_query_direct.await_count == 1
    assert "query Status" in client._execute_query_direct.await_args.args[0]
    client._execute_check_alarm_direct.assert_not_awaited()


@pytest.mark.parametrize(
    "payload", [{}, {"data": None}, {"data": {"xSStatus": {"status": None}}}]
)
async def test_native_current_status_reader_fails_on_missing_response_without_radio(
    tmp_path, payload
):
    client = AlarmClient(SessionManager(file_manager=FileManager(tmp_path)))
    client._get_current_credentials = Mock(
        return_value=("synthetic-session", {"user": "synthetic"})
    )
    client._execute_query_direct = AsyncMock(return_value=payload)
    client._execute_check_alarm_direct = AsyncMock(
        side_effect=AssertionError("no radio mutation")
    )
    with pytest.raises(MyVerisureError):
        await client.get_current_alarm_status(
            "synthetic-house", "synthetic-panel", "synthetic-caps"
        )
    client._execute_check_alarm_direct.assert_not_awaited()


@pytest.mark.parametrize("errors", [None, [], [None], [{"path": ["xSStatus", "status"]}],
    [{"path": ["xSStatus", "powerStatus"]}, {"path": ["xSStatus"]}]])
async def test_other_graphql_errors_cannot_be_ignored(tmp_path, errors):
    client = AlarmClient(SessionManager(file_manager=FileManager(tmp_path)))
    client._get_current_credentials = Mock(return_value=("synthetic-session", {"user": "synthetic"}))
    client._execute_query_direct = AsyncMock(return_value={
        "data": {"xSStatus": {"status": "D"}}, "errors": errors,
    })
    with pytest.raises(MyVerisureError):
        await client.get_current_alarm_status("synthetic-house", "synthetic-panel", "synthetic-caps")


async def test_power_only_graphql_error_preserves_existing_alarm_status_without_an_extra_read(tmp_path):
    client = AlarmClient(SessionManager(file_manager=FileManager(tmp_path)))
    client._get_current_credentials = Mock(return_value=("synthetic-session", {"user": "synthetic"}))
    client._execute_query_direct = AsyncMock(return_value={
        "data": {"xSStatus": {"status": "D", "powerStatus": "W"}},
        "errors": [{"path": ["xSStatus", "powerStatus"], "message": "synthetic"}],
    })
    assert await client.get_current_alarm_status("synthetic-house", "synthetic-panel", "synthetic-caps") == (
        AlarmStatusService.from_panel_code("D")
    )
    client._execute_query_direct.assert_awaited_once()


@pytest.mark.parametrize("optional_errors", [[], ["wifiConnected"], ["powerStatus"], ["exceptions"],
                                             ["wifiConnected", "powerStatus"]])
async def test_optional_panel_diagnostics_are_independent_without_an_extra_read(tmp_path, optional_errors):
    client = AlarmClient(SessionManager(file_manager=FileManager(tmp_path)))
    client._get_current_credentials = Mock(return_value=("synthetic-session", {"user": "synthetic"}))
    payload = {"data": {"xSStatus": {"status": "D", "powerStatus": "W", "wifiConnected": True, "exceptions": []}}}
    if optional_errors:
        payload["errors"] = [{"path": ["xSStatus", field]} for field in optional_errors]
    client._execute_query_direct = AsyncMock(return_value=payload)
    state = await client.get_current_alarm_status("synthetic-house", "SDVFAST", "synthetic-caps")
    assert state["internal"]["total"]["status"] is False
    for field, private in [("wifiConnected", "panel_wifi"), ("powerStatus", "panel_power"),
                           ("exceptions", "panel_exceptions")]:
        assert (private in state) == (field not in optional_errors)
    client._execute_query_direct.assert_awaited_once()


async def test_schema_without_wifi_falls_back_once_and_preserves_power(tmp_path):
    client = AlarmClient(SessionManager(file_manager=FileManager(tmp_path)))
    client._get_current_credentials = Mock(return_value=("synthetic-session", {"user": "synthetic"}))
    legacy = {"data": {"xSStatus": {"status": "D", "powerStatus": "W"}}}
    client._execute_query_direct = AsyncMock(side_effect=[
        {"errors": [{"message": 'Cannot query field "wifiConnected" on type "PanelState".'}]},
        legacy, legacy,
    ])
    for _ in range(2):
        state = await client.get_current_alarm_status("synthetic-house", "SDVFAST", "synthetic-caps")
        assert state["internal"]["total"]["status"] is False
        assert state["panel_power"]["power"] == "battery"
        assert "panel_wifi" not in state
    queries = [call.args[0] for call in client._execute_query_direct.await_args_list]
    assert ["wifiConnected" in query for query in queries] == [True, False, False]


async def test_command_preflight_can_select_legacy_status_only(tmp_path):
    client = AlarmClient(SessionManager(file_manager=FileManager(tmp_path)))
    client._execute_query_direct = AsyncMock(return_value={"data": {"xSStatus": {"status": "D", "powerStatus": "P"}}})
    result = await client._get_current_panel_status(
        "synthetic-house", "panel", "caps", "session", {"user": "synthetic"}, include_diagnostics=False,
    )
    assert result == ("D", None, None, None)
    assert "powerStatus" not in client._execute_query_direct.await_args.args[0]
    assert "wifiConnected" not in client._execute_query_direct.await_args.args[0]
    assert "exceptions" not in client._execute_query_direct.await_args.args[0]


@pytest.mark.parametrize("unknown", ["exceptions", "deviceType", "alias"])
async def test_schema_without_exceptions_preserves_the_other_diagnostics(tmp_path, unknown):
    client = AlarmClient(SessionManager(file_manager=FileManager(tmp_path)))
    client._get_current_credentials = Mock(return_value=("session", {"user": "synthetic"}))
    legacy = {"data": {"xSStatus": {"status": "D", "wifiConnected": True, "powerStatus": "W", "exceptions": []}}}
    client._execute_query_direct = AsyncMock(side_effect=[
        {"errors": [{"message": f'Cannot query field "{unknown}" on type "Synthetic".'}]}, legacy, legacy,
    ])
    for _ in range(2):
        state = await client.get_current_alarm_status("synthetic-house", "SDVFAST", "synthetic-caps")
        assert {"panel_power", "panel_wifi"}.issubset(state)
        assert "panel_exceptions" not in state
    queries = [call.args[0] for call in client._execute_query_direct.await_args_list]
    assert ["exceptions { status deviceType alias }" in query for query in queries] == [True, False, False]


async def test_missing_optional_schema_fields_can_be_removed_together(tmp_path):
    client = AlarmClient(SessionManager(file_manager=FileManager(tmp_path)))
    client._get_current_credentials = Mock(return_value=("session", {"user": "synthetic"}))
    client._execute_query_direct = AsyncMock(side_effect=[
        {"errors": [{"message": f'Cannot query field "{field}" on type "Synthetic".'}
                    for field in ("powerStatus", "wifiConnected", "exceptions")]},
        {"data": {"xSStatus": {"status": "D"}}},
    ])
    assert await client.get_current_alarm_status("synthetic-house", "SDVFAST", "synthetic-caps") == (
        AlarmStatusService.from_panel_code("D")
    )
    assert client._execute_query_direct.await_count == 2
    assert all(field not in client._execute_query_direct.await_args.args[0]
               for field in ("powerStatus", "wifiConnected", "exceptions"))


@pytest.mark.parametrize("failure", [["xSStatus", "exceptions", 0, "alias"],
                                     ["xSStatus", "wifiConnected", "unexpected"], ["xSStatus", []]])
async def test_resolver_errors_cannot_publish_partial_exception_rows(tmp_path, failure):
    client = AlarmClient(SessionManager(file_manager=FileManager(tmp_path)))
    client._get_current_credentials = Mock(return_value=("session", {"user": "synthetic"}))
    client._execute_query_direct = AsyncMock(return_value={
        "data": {"xSStatus": {"status": "D", "exceptions": []}},
        "errors": [{"path": failure}],
    })
    if failure[1] == "exceptions":
        state = await client.get_current_alarm_status("synthetic-house", "SDVFAST", "synthetic-caps")
        assert "panel_exceptions" not in state and state == AlarmStatusService.from_panel_code("D")
    else:
        with pytest.raises(MyVerisureError):
            await client.get_current_alarm_status("synthetic-house", "SDVFAST", "synthetic-caps")
    client._execute_query_direct.assert_awaited_once()


@pytest.mark.parametrize("errors", [
    [{"message": 'Cannot query field "status" on type "PanelState".'}],
    [{"message": 'Cannot query field "exceptions" on type "PanelState".'}, {"message": "Synthetic failure"}],
    [{"message": None}], [None],
])
async def test_schema_failure_with_an_unknown_or_mandatory_error_is_not_retried(tmp_path, errors):
    client = AlarmClient(SessionManager(file_manager=FileManager(tmp_path)))
    client._get_current_credentials = Mock(return_value=("session", {"user": "synthetic"}))
    client._execute_query_direct = AsyncMock(return_value={"errors": errors})
    with pytest.raises(MyVerisureError):
        await client.get_current_alarm_status("synthetic-house", "SDVFAST", "synthetic-caps")
    client._execute_query_direct.assert_awaited_once()
