"""Exercise panel power through the normal alarm refresh and native link."""

# flake8: noqa: F811

import asyncio
from copy import deepcopy
from datetime import timedelta
import time
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from homeassistant.exceptions import HomeAssistantError

from custom_components.my_verisure.core.api.alarm_client import AlarmClient
from custom_components.my_verisure.core.application.coordinator_snapshot import persistable_snapshot
from custom_components.my_verisure.core.application.installation_snapshot_service import InstallationSnapshotService
from custom_components.my_verisure.core.application.models.alarm import ArmResult
from custom_components.my_verisure.core.const import CONF_MANAGEMENT_ENABLED
from custom_components.my_verisure.core.repositories.implementations.alarm_repository_impl import AlarmRepositoryImpl
from custom_components.my_verisure.management_websocket import management_catalog
from custom_components.my_verisure.panel_power_entities import PanelPowerButton
from custom_components.my_verisure.private_installation_entities import async_discover_private_installation_link
from .test_management_services import admin, installation  # noqa:F401


@pytest.fixture
async def power(hass, installation, monkeypatch):
    entry, _, coordinator, _ = installation
    stored = coordinator.data["detailed_installation"]["installation"]
    service = {"id_service": "97", "visible": True, "active": True}
    stored["services"].append(service)
    session = Mock(hash_token="session", get_current_session_data=Mock(return_value={"user": "synthetic-owner"}))
    client = AlarmClient(session)
    calls = []
    control = {"power": "W", "status": "D", "wifi": None}

    async def execute(query, variables, headers):
        calls.append(query)
        assert " ".join(query.split()) == (
            "query Status($numinst: String!) { xSStatus(numinst: $numinst) "
            "{ status powerStatus wifiConnected exceptions { status deviceType alias } } }"
        )
        assert variables == {"numinst": "test"}
        assert headers["numinst"] == "test"
        if hook := control.get("hook"):
            await hook()
        return {"data": {"xSStatus": {"status": control["status"], "powerStatus": control["power"],
                                      "wifiConnected": control["wifi"], "exceptions": control.get("exceptions")}}}

    async def apply(snapshot, *args, **kwargs):
        coordinator.async_set_updated_data(snapshot)

    repository = AlarmRepositoryImpl(client)
    detailed = SimpleNamespace(installation=SimpleNamespace(panel="SDVFAST", capabilities="permissions"),
                               dict=lambda: {"installation": deepcopy(stored)})
    installation_reader = SimpleNamespace(get_installation_services=AsyncMock(return_value=detailed))
    coordinator._dev_mode = False
    coordinator.update_interval = timedelta(minutes=10)
    coordinator.alarm_use_case = repository
    coordinator.snapshot_service = InstallationSnapshotService(installation_reader, repository)
    coordinator.authentication_policy = SimpleNamespace(authenticate=AsyncMock(return_value=SimpleNamespace(authenticated=True)))
    coordinator.refresh_effects = SimpleNamespace(apply=AsyncMock(side_effect=apply))
    coordinator.composition_root.get.return_value = client
    monkeypatch.setattr(client, "_execute_query_direct", execute)
    monkeypatch.setattr(client, "_execute_check_alarm_direct", AsyncMock(side_effect=AssertionError("no additional read")))
    return entry, coordinator, session, client, service, calls, control


@pytest.mark.parametrize("method", ["_async_update_data", "_async_refresh_alarm_only", "async_refresh_current_alarm_state"])
async def test_existing_status_paths_report_power_and_never_schedule_another_request(hass, power, method):
    entry, coordinator, _, client, _, calls, _ = power
    before = time.time()
    view = await getattr(coordinator, method)()
    result = management_catalog(hass, entry.entry_id)["selected"]["panel_power"]
    assert result["state"] == "reported" and result["power"] == "battery"
    assert before <= result["observed_at"] <= time.time()
    assert result["expires_at"] == result["observed_at"] + 660
    assert view["alarm_status"]["data"]["internal"]["total"]["status"] is False
    assert "panel_power" not in repr(view["alarm_status"])
    assert "panel_power" not in repr(persistable_snapshot(view))
    assert len(calls) == 1 and not client._execute_check_alarm_direct.await_count


async def test_alarm_radio_fallback_does_not_replace_the_power_receipt(power, monkeypatch):
    _, coordinator, _, client, _, calls, control = power
    control.update(status="synthetic-unmapped", power="N")
    receipt_time = time.time()

    async def radio(*args, **kwargs):
        return {"data": {"xSCheckAlarm": {"res": "OK", "referenceId": "synthetic"}}}

    monkeypatch.setattr(client, "_execute_check_alarm_direct", radio)
    monkeypatch.setattr(client, "_get_real_time_alarm_status", AsyncMock(return_value="synthetic message"))
    monkeypatch.setattr(client, "_process_alarm_message", AsyncMock(return_value={
        "internal": {key: {"status": False} for key in ("day", "night", "total")}, "external": {"status": False},
    }))
    await coordinator._async_refresh_alarm_only()
    power_view = coordinator.management_panel_power()
    assert power_view["power"] == "no_mains" and power_view["observed_at"] >= receipt_time and len(calls) == 1
    client._get_real_time_alarm_status.assert_awaited_once()


async def test_native_link_uses_local_catalog_and_command_does_not_retimestamp_power(hass, admin, power, monkeypatch):
    entry, coordinator, _, _, service, calls, control = power
    notifications = Mock()
    monkeypatch.setattr("custom_components.my_verisure.private_installation_entities.async_create", notifications)
    hass.config.language = "es"
    service["visible"] = False
    buttons = []
    async_discover_private_installation_link(entry, buttons.extend, PanelPowerButton)
    assert not buttons and not coordinator.management_panel_power()
    service["visible"] = True
    coordinator.async_update_listeners()
    [button] = buttons
    button.hass = hass
    button.async_set_context(admin)
    assert button.available and not button.extra_state_attributes
    await button.async_press()
    assert notifications.call_args.kwargs["title"] == "Alimentación del panel Verisure"
    assert notifications.call_args.args[1].endswith("#panel-power)") and calls == []

    await coordinator._async_refresh_alarm_only()
    receipt = coordinator.management_panel_power()
    await coordinator._async_apply_command_state(ArmResult(True, "synthetic", confirmed_state="D"))
    assert coordinator.management_panel_power() == receipt and len(calls) == 1
    control["power"] = None
    await coordinator._async_refresh_alarm_only()
    assert coordinator.management_panel_power() == {"state": "unknown"} and len(calls) == 2
    service["active"] = False
    assert not button.available
    with pytest.raises(HomeAssistantError):
        await button.async_press()


async def test_session_change_cannot_publish_or_reuse_a_power_receipt(power):
    _, coordinator, session, _, _, calls, _ = power
    await coordinator._async_refresh_alarm_only()
    assert coordinator.management_panel_power()["power"] == "battery"
    coordinator.get_session_hash.return_value = "new-session"
    session.hash_token = "new-session"
    assert coordinator.management_panel_power() == {"state": "unknown"}
    await coordinator._async_refresh_alarm_only()
    assert coordinator.management_panel_power()["power"] == "battery" and len(calls) == 2


async def test_obsolete_status_cannot_overwrite_power(power):
    _, coordinator, _, _, _, _, control = power
    await coordinator._async_refresh_alarm_only()
    entered, finish = asyncio.Event(), asyncio.Event()

    async def hold():
        entered.set()
        await finish.wait()
    control.update(hook=hold, power="P")
    pending = asyncio.create_task(coordinator.async_refresh_current_alarm_state())
    try:
        await asyncio.wait_for(entered.wait(), 5)
        await coordinator._async_apply_command_state(ArmResult(True, "synthetic", confirmed_state="D"))
    finally:
        finish.set()
    assert await pending is None and coordinator.management_panel_power()["power"] == "battery"


async def test_management_disabled_keeps_normal_alarm_read_and_discards_power(hass, power):
    entry, coordinator, _, _, _, calls, _ = power
    hass.config_entries.async_update_entry(entry, options={CONF_MANAGEMENT_ENABLED: False})
    snapshot = await coordinator._async_refresh_alarm_only()
    assert len(calls) == 1 and snapshot["alarm_status"]["status"] == "OK"
    assert "panel_power" not in repr(snapshot) and not coordinator.management_panel_power()
