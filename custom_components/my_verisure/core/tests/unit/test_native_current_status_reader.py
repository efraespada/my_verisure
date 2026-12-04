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


@pytest.mark.parametrize("optional_errors", [[], ["wifiConnected"], ["powerStatus"], ["wifiConnected", "powerStatus"]])
async def test_optional_panel_diagnostics_are_independent_without_an_extra_read(tmp_path, optional_errors):
    client = AlarmClient(SessionManager(file_manager=FileManager(tmp_path)))
    client._get_current_credentials = Mock(return_value=("synthetic-session", {"user": "synthetic"}))
    payload = {"data": {"xSStatus": {"status": "D", "powerStatus": "W", "wifiConnected": True}}}
    if optional_errors:
        payload["errors"] = [{"path": ["xSStatus", field]} for field in optional_errors]
    client._execute_query_direct = AsyncMock(return_value=payload)
    state = await client.get_current_alarm_status("synthetic-house", "SDVFAST", "synthetic-caps")
    assert state["internal"]["total"]["status"] is False
    for field, private in [("wifiConnected", "panel_wifi"), ("powerStatus", "panel_power")]:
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
    assert result == ("D", None, None)
    assert "powerStatus" not in client._execute_query_direct.await_args.args[0]
    assert "wifiConnected" not in client._execute_query_direct.await_args.args[0]
