"""Exercise installation actions through Home Assistant's service registry."""

import asyncio
from copy import deepcopy
import logging
from unittest.mock import AsyncMock, Mock

from homeassistant.auth.const import GROUP_ID_ADMIN, GROUP_ID_USER
from homeassistant.components.config import config_entries as config_entry_api
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import Context
from homeassistant.exceptions import HomeAssistantError, Unauthorized, UnknownUser
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
from homeassistant.setup import async_setup_component
from pytest_homeassistant.common import MockConfigEntry
import probatio
import pytest

from custom_components.my_verisure.coordinator import MyVerisureDataUpdateCoordinator
from custom_components.my_verisure.core.api.management_client import ManagementClient
from custom_components.my_verisure.core.application.key_rename import (
    KeyRenameChallenge, KeyRenameIntent, KeyRenameVerificationRequired,
)
from custom_components.my_verisure.core.application.management import ManagementAction, ManagementError
from custom_components.my_verisure.core.application.management_access import ManagementOrigin
from custom_components.my_verisure.core.application.management_access import ManagementVerificationRequired
from custom_components.my_verisure.core.const import CONF_MANAGEMENT_ENABLED, DOMAIN
from custom_components.my_verisure.device import async_setup_device
from custom_components.my_verisure.device_inventory import async_track_physical_devices
from custom_components.my_verisure.management_services import (
    async_setup_management_services, async_unload_management_services,
)


@pytest.fixture
async def admin(hass):
    user = await hass.auth.async_create_user("Admin", group_ids=[GROUP_ID_ADMIN])
    return Context(user_id=user.id)


@pytest.fixture
async def installation(hass):
    entry = MockConfigEntry(
        domain=DOMAIN, state=ConfigEntryState.LOADED,
        data={"installation_id": "test"}, options={CONF_MANAGEMENT_ENABLED: True},
    )
    entry.add_to_hass(hass)
    await async_setup_device(hass, entry)
    coordinator = object.__new__(MyVerisureDataUpdateCoordinator)
    DataUpdateCoordinator.__init__(coordinator, hass, logging.getLogger(__name__), name="management test", config_entry=entry)
    coordinator.config_entry = entry
    coordinator.installation_id = "test"
    coordinator.async_login = AsyncMock(return_value=True)
    coordinator.get_session_hash = Mock(return_value="session")
    coordinator._async_ensure_installation_context = AsyncMock(return_value=("SDVFAST", "permissions"))
    coordinator.async_cleanup = AsyncMock()
    coordinator.composition_root = Mock()
    coordinator.data = {"detailed_installation": {"installation": {
        "numinst": "test", "role": "OWNER", "panel": "SDVFAST", "capabilities": "permissions", "services": [
            {"id_service": "508", "active": True, "visible": True,
             "generic_config": {"attributes": [{"key": "DevicesPanelConfg", "value": "1"}]}},
        ], "devices": [
            {"type": "MG", "id": "public-id", "id_service": "1", "code": "06", "is_active": True},
        ],
    }}}
    entry.runtime_data = coordinator
    registry = dr.async_get(hass)
    async_track_physical_devices(hass, entry, coordinator)
    device_id = next(
        device.id for device in dr.async_entries_for_config_entry(registry, entry.entry_id)
        if device.model == "ShockSensor"
    )
    client = Mock(spec=ManagementClient)
    client.execute = AsyncMock(return_value={"alias": "Example"})
    coordinator.composition_root.get.return_value = client
    async_setup_management_services(hass)
    yield entry, device_id, coordinator, client
    results = getattr(coordinator, "_management_results", None)
    if results is not None:
        results.close()
    panel_results = getattr(coordinator, "_panel_settings_results", None)
    if panel_results is not None:
        panel_results.close()
    routine_results = getattr(coordinator, "_routine_settings_results", None)
    if routine_results is not None:
        routine_results.close()
    history_results = getattr(coordinator, "_private_history_results", None)
    if history_results is not None:
        history_results.close()
    async_unload_management_services(hass)


async def _call(hass, action, values, context=None, *, response=False):
    return await hass.services.async_call(
        DOMAIN, action.value, values, context=context, blocking=True, return_response=response,
    )


@pytest.mark.parametrize("action,values", [
    (ManagementAction.SET_ROUTINE_NOTIFICATIONS, {"only_failures": True, "expected": False}),
    (ManagementAction.RENAME_REMINDER, {"reminder_ref": "a" * 64, "name": "Synthetic", "expected": "b" * 64}),
])
async def test_routine_displayed_baselines_reach_the_shared_service_port(hass, installation, admin, action, values):
    entry, _, coordinator, client = installation
    coordinator.data["detailed_installation"]["installation"]["services"].extend([
        {"id_service": code, "active": True, "visible": True} for code in ("60", "62")
    ])
    client.execute.return_value = {"notify_only_failures": True, "changed": True} if action is ManagementAction.SET_ROUTINE_NOTIFICATIONS else {
        "name": "Synthetic", "changed": True, "reminder_state": "c" * 64,
    }
    result = await _call(hass, action, {"config_entry_id": entry.entry_id, **values}, admin, response=True)
    assert result == client.execute.return_value
    assert client.execute.await_args.args[-1] == values


async def test_legacy_delay_action_forwards_optional_complete_expected_values(hass, installation, admin):
    entry, _, coordinator, client = installation
    coordinator.data["detailed_installation"]["installation"]["services"].append({"id_service": "511", "active": True, "visible": True})
    current = {"entry_time_total": 30, "exit_time_total": 60, "entry_time_partial": 45, "exit_time_partial": 90}
    desired = {**current, "entry_time_total": 60}
    client.execute.return_value = desired
    response = await _call(hass, ManagementAction.SET_ENTRY_EXIT_DELAYS, {
        "config_entry_id": entry.entry_id, **desired, "expected": current,
    }, admin, response=True)
    assert response == desired
    assert client.execute.await_args.args[-1] == {**desired, "expected": current}


def _panel_fixture(coordinator, client, panel="SDVFAST"):
    installation = coordinator.data["detailed_installation"]["installation"]
    installation["services"].append({"id_service": "511", "active": True, "visible": True})
    installation["panel"] = panel
    coordinator._async_ensure_installation_context.return_value = (panel, "permissions")
    legacy = {"entry_time_total": 30, "exit_time_total": 60, "entry_time_partial": 45, "exit_time_partial": 90}
    result = {**legacy, "write_options": {"entry": [30, 45, 60], "exit": [60, 90, 120]}} if panel == "SDVFAST" else {
        "partitions": [{"id": "P1", "name": "Synthetic partition", "modes": [
            {"id": "M1", "label": "Synthetic mode", "entryTime": 30, "exitTime": 60},
            {"id": "M2", "entryTime": 30, "exitTime": 60}]}],
        "write_options": {"entry": [30, 60, 90, 120], "exit": [30, 60, 90, 120]},
    }
    client.execute.return_value = result
    return legacy, result


@pytest.mark.parametrize("panel", ["SDVFAST", "SDVECU"])
async def test_panel_reads_and_edits_publish_one_scoped_catalog_without_polling(hass, installation, admin, panel):
    from custom_components.my_verisure.management_websocket import management_catalog
    entry, _, coordinator, client = installation
    legacy, read_response = _panel_fixture(coordinator, client, panel)
    assert coordinator.management_panel_settings() == {} and "_panel_settings_results" not in coordinator.__dict__
    response = await _call(hass, ManagementAction.GET_ENTRY_EXIT_DELAYS, {"config_entry_id": entry.entry_id}, admin, response=True)
    assert response == read_response
    first = coordinator.management_panel_settings()
    assert first["resources"][0]["settings"]["entry_time_total" if panel == "SDVFAST" else "entry_time"]["value"] == 30
    assert management_catalog(hass, entry.entry_id)["selected"]["panel_delays"] == first
    if panel == "SDVFAST":
        action, values = ManagementAction.SET_ENTRY_EXIT_DELAYS, {**legacy, "entry_time_total": 60, "expected": legacy}
        client.execute.return_value = {**legacy, "entry_time_total": 60}
    else:
        action, values = ManagementAction.SET_PARTITION_DELAYS, {"partition_id": "P1", "mode_id": "M1", "entry_time": 60, "expected": {"entry_time": 30, "exit_time": 60}}
        client.execute.return_value = {"partition_id": "P1", "mode_id": "M1", "entry_time": 60, "exit_time": 60}
    generation = coordinator._get_operation_state().generation
    await _call(hass, action, {"config_entry_id": entry.entry_id, **values}, admin, response=True)
    final = coordinator.management_panel_settings()
    assert final["resources"][0]["settings"]["entry_time_total" if panel == "SDVFAST" else "entry_time"]["value"] == 60
    if panel == "SDVECU":
        assert final["resources"][1] == first["resources"][1]
        assert final["read"] == first["read"]
    assert coordinator._get_operation_state().generation == generation + 2
    assert client.execute.await_count == 2
    assert management_catalog(hass, entry.entry_id)["selected"]["panel_delays"] == final


@pytest.mark.parametrize("finish", ["confirm", "malformed", "failure", "cancel", "session", "permissions", "closing", "challenge"])
async def test_panel_pending_concurrency_expiry_failure_and_scope_recovery(hass, installation, admin, finish):
    from custom_components.my_verisure.management_websocket import management_catalog
    entry, _, coordinator, client = installation
    legacy, _ = _panel_fixture(coordinator, client)
    await _call(hass, ManagementAction.GET_ENTRY_EXIT_DELAYS, {"config_entry_id": entry.entry_id}, admin, response=True)
    entered, release = asyncio.Event(), asyncio.Event()

    async def execute(*args):
        entered.set()
        await release.wait()
        if finish == "failure":
            raise ManagementError("Unconfirmed result")
        if finish == "malformed":
            return {"entry_time_total": 60, "private": "PRIVATE"}
        if finish == "session":
            coordinator.get_session_hash.return_value = "other"
        if finish == "permissions":
            coordinator.data["detailed_installation"]["installation"]["role"] = "MEMBER"
        if finish == "closing":
            coordinator._closing = True
        if finish == "challenge":
            raise KeyRenameVerificationRequired(KeyRenameChallenge(
                KeyRenameIntent("test", "SDVFAST", "session", "a" * 64, "PRIVATE", "original"), "PRIVATE", ((72, "••••98"),)))
        return {**legacy, "entry_time_total": 60}

    client.execute.side_effect = execute
    task = asyncio.create_task(_call(hass, ManagementAction.SET_ENTRY_EXIT_DELAYS, {
        "config_entry_id": entry.entry_id, **legacy, "entry_time_total": 60, "expected": legacy,
    }, admin, response=True))
    try:
        await asyncio.wait_for(entered.wait(), 5)
        pending = management_catalog(hass, entry.entry_id)["selected"]["panel_delays"]
        assert all(field["state"] == "pending" and field["value"] is None for field in pending["resources"][0]["settings"].values())
        with pytest.raises(HomeAssistantError, match="progress"):
            await _call(hass, ManagementAction.GET_ENTRY_EXIT_DELAYS, {"config_entry_id": entry.entry_id}, admin, response=True)
        if finish == "cancel":
            task.cancel()
        release.set()
        if finish == "confirm":
            await task
            assert coordinator.management_panel_settings()["resources"][0]["settings"]["entry_time_total"]["value"] == 60
        elif finish == "cancel":
            with pytest.raises(asyncio.CancelledError):
                await task
        else:
            with pytest.raises(HomeAssistantError) as caught:
                await task
            assert "PRIVATE" not in str(caught.value)
        final = coordinator.management_panel_settings()
        if finish in {"session", "permissions", "closing"}:
            assert final["resources"] == []
        elif finish != "confirm":
            assert final["resources"][0]["settings"]["entry_time_total"]["state"] == "unconfirmed"
        assert client.execute.await_count == 2
    finally:
        release.set()
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)


async def test_panel_permission_denial_does_not_create_pending_state(hass, installation, admin):
    entry, _, coordinator, client = installation
    with pytest.raises(HomeAssistantError, match="unavailable"):
        await _call(hass, ManagementAction.GET_ENTRY_EXIT_DELAYS, {"config_entry_id": entry.entry_id}, admin, response=True)
    assert "_panel_settings_results" not in coordinator.__dict__
    client.execute.assert_not_awaited()


def _reference(hass, device_id):
    return next(value for domain, value in dr.async_get(hass).async_get(device_id).identifiers if domain == DOMAIN)


async def test_confirmed_alias_updates_shared_inventory_and_keeps_local_customizations(hass, installation, admin):
    _, device_id, coordinator, client = installation
    before = deepcopy(coordinator.data)
    registry = dr.async_get(hass)
    area = ar.async_get(hass).async_create("Synthetic area")
    registry.async_update_device(device_id, name_by_user="Local name", area_id=area.id)
    await _call(hass, ManagementAction.RENAME_DEVICE, {"device_id": device_id, "alias": "Example"}, admin)
    assert coordinator.data["detailed_installation"]["installation"]["devices"][0]["name"] == "Example"
    assert "name" not in before["detailed_installation"]["installation"]["devices"][0]
    assert registry.async_get(device_id).name_by_user == "Local name"
    assert registry.async_get(device_id).area_id == area.id
    assert coordinator.management_device_settings(_reference(hass, device_id))["alias"]["value"] == "Example"
    client.execute.assert_awaited_once()


async def test_registered_photo_detector_alias_readback_is_shared_by_the_panel_and_native_entity(
    hass, installation, admin, monkeypatch,
):
    from custom_components.my_verisure.management_websocket import management_catalog
    from custom_components.my_verisure.text import DeviceAliasText

    entry, _, coordinator, _ = installation
    roster = coordinator.data["detailed_installation"]["installation"]["devices"]
    roster.append({"type": "YP", "id": "test-photo-id", "id_service": "1", "code": "08", "is_active": True, "name": "Photo"})
    async_track_physical_devices(hass, entry, coordinator)
    selected = management_catalog(hass, entry.entry_id)["selected"]
    camera = next(row for row in selected["devices"] if row["family"] == "YP")
    device_id, reference = camera["device_id"], camera["reference"]
    assert "rename_device" in camera["actions"]
    native = DeviceAliasText(coordinator, entry, reference, "alias")
    native.hass = hass
    native.async_set_context(admin)
    assert native.available and native.native_value == "Photo"

    session = Mock(hash_token="session", get_current_session_data=Mock(return_value={"user": "synthetic-owner"}))
    client = ManagementClient(session)
    coordinator.composition_root.get.return_value = client
    alias, pending = "Photo", None
    calls = []

    async def execute(query, variables, headers, **options):
        nonlocal alias, pending
        assert headers["numinst"] == "test" and headers["panel"] == "SDVFAST"
        if query.startswith("query xSDeviceList"):
            assert variables == {"numinst": "test", "panel": "SDVFAST"}
            assert options == {"response_limit": 128 * 1024}
            calls.append("inventory")
            return {"data": {"xSDeviceList": {"res": "OK", "devices": [
                {"id": "test-photo-id", "code": "08", "name": alias, "type": "YP", "idService": "1"},
            ]}}}
        if query.startswith("mutation xSUpdateDevice"):
            assert variables == {"numinst": "test", "panel": "SDVFAST", "device": "08", "type": "YP", "alias": variables["alias"]}
            calls.append("write")
            pending = variables["alias"]
            return {"data": {"xSUpdateDevice": {"res": "WAIT", "referenceId": "synthetic-reference"}}}
        assert query.startswith("query xSUpdateDeviceStatus")
        assert variables == {"numinst": "test", "referenceId": "synthetic-reference", "counter": 1}
        calls.append("status")
        if pending != "Mismatch":
            alias = pending
        return {"data": {"xSUpdateDeviceStatus": {"res": "OK"}}}

    monkeypatch.setattr(client, "_execute_query_direct", execute)
    monkeypatch.setattr("custom_components.my_verisure.core.api.management_client._POLL_SECONDS", 0)
    assert await _call(hass, ManagementAction.RENAME_DEVICE, {"device_id": device_id, "alias": "Example"}, admin, response=True) == {"alias": "Example"}
    assert native.native_value == "Example"
    await native.async_set_value("Photo")
    assert coordinator.management_device_settings(reference)["alias"]["source"] == "inventory"
    assert coordinator.management_device_settings(reference)["alias"]["value"] == "Photo"
    with pytest.raises(HomeAssistantError, match="has not confirmed the device alias"):
        await native.async_set_value("Mismatch")
    assert native.native_value is None
    assert roster[1]["name"] == "Photo"
    current = coordinator.data["detailed_installation"]["installation"]["devices"]
    assert current[1]["name"] == "Photo"
    assert calls == ["inventory", "write", "status", "inventory"] * 3


@pytest.mark.parametrize("finish", ["confirm", "fail", "session"])
async def test_shared_results_expose_pending_without_desired_values(hass, installation, admin, finish):
    from custom_components.my_verisure.management_websocket import management_catalog
    entry, device_id, coordinator, client = installation
    entered, release = asyncio.Event(), asyncio.Event()

    async def execute(*args):
        entered.set()
        await release.wait()
        if finish == "fail":
            raise ManagementError("Unconfirmed result")
        if finish == "session":
            coordinator.get_session_hash.return_value = "other"
        return {"alias": "Example"}

    client.execute.side_effect = execute
    task = asyncio.create_task(_call(hass, ManagementAction.RENAME_DEVICE, {"device_id": device_id, "alias": "Example"}, admin))
    try:
        await asyncio.wait_for(entered.wait(), 5)
        pending = management_catalog(hass, entry.entry_id)["selected"]["devices"][0]["settings"]["alias"]
        assert pending["state"] == "pending" and pending["value"] is None
        release.set()
        if finish == "confirm":
            await task
            assert management_catalog(hass, entry.entry_id)["selected"]["devices"][0]["settings"]["alias"]["value"] == "Example"
        else:
            with pytest.raises(HomeAssistantError):
                await task
            view = coordinator.management_device_settings(_reference(hass, device_id))
            assert not view or view["alias"]["state"] == "unconfirmed"
            assert "name" not in coordinator.data["detailed_installation"]["installation"]["devices"][0]
    finally:
        release.set()
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)


async def test_generation_guards_inventory_reconciliation_and_alarm_only_age(hass, installation, admin):
    _, device_id, coordinator, _ = installation
    state = coordinator._get_operation_state()
    before_generation = state.generation
    old = deepcopy(coordinator.data)
    await _call(hass, ManagementAction.RENAME_DEVICE, {"device_id": device_id, "alias": "Example"}, admin)
    coordinator.refresh_effects = Mock()

    async def publish(snapshot, *args, **kwargs):
        coordinator.async_set_updated_data(snapshot)

    coordinator.refresh_effects.apply = AsyncMock(side_effect=publish)
    assert await coordinator._publish_current_snapshot(old, before_generation, "session", create_dummy_images=False, inventory_observed=True) is None
    ref = _reference(hass, device_id)
    confirmed = coordinator.management_device_settings(ref)["alias"]
    current = deepcopy(coordinator.data)
    await coordinator._publish_current_snapshot(current, state.generation, "session", create_dummy_images=False)
    assert coordinator.management_device_settings(ref)["alias"] == confirmed
    current["detailed_installation"]["installation"]["devices"][0]["name"] = "From app"
    await coordinator._publish_current_snapshot(current, state.generation, "session", create_dummy_images=True, inventory_observed=True)
    observed = coordinator.management_device_settings(ref)["alias"]
    assert observed["value"] == "From app" and observed["source"] == "inventory"


async def test_modes_have_a_single_local_expiry_timer_and_unknown_values(hass, installation, admin):
    _, device_id, coordinator, client = installation
    client.execute.return_value = {"partial_day": None, "partial_night": False, "total": True}
    await _call(hass, ManagementAction.GET_SENSOR_MODES, {"device_id": device_id}, admin, response=True)
    ref = _reference(hass, device_id)
    assert coordinator.management_device_settings(ref)["partial_day"]["state"] == "unknown"
    runtime = coordinator._management_results
    timer = runtime._timer
    assert timer is not None
    coordinator.management_device_settings(ref)
    assert runtime._timer is timer
    runtime._state.expire(now=hass.loop.time() + 301)
    assert coordinator.management_device_settings(ref)["partial_night"]["state"] == "stale"
    assert runtime._timer is None and timer.cancelled()
    client.execute.assert_awaited_once()


async def test_publication_failure_reports_remote_confirmation_without_secret_values(hass, installation, admin):
    _, device_id, coordinator, _ = installation
    coordinator.async_set_updated_data = Mock(side_effect=RuntimeError("PRIVATE"))
    with pytest.raises(HomeAssistantError, match="confirmed.*publish") as caught:
        await _call(hass, ManagementAction.RENAME_DEVICE, {"device_id": device_id, "alias": "Example"}, admin)
    assert "PRIVATE" not in str(caught.value)
    assert coordinator.management_device_settings(_reference(hass, device_id))["alias"]["value"] == "Example"


@pytest.mark.parametrize("action,desired,response,field", [
    (ManagementAction.SET_DEVICE_CHIME, {"enabled": False}, {"enabled": False}, "chime"),
    (ManagementAction.SET_SENSOR_MODES, {"partial_day": False}, {"partial_day": False, "partial_night": True, "total": True}, "partial_day"),
])
async def test_device_controls_share_exact_confirmed_boolean_results(hass, installation, admin, action, desired, response, field):
    from custom_components.my_verisure.management_websocket import management_catalog
    entry, device_id, coordinator, client = installation
    client.execute.return_value = response
    await _call(hass, action, {"device_id": device_id, **desired}, admin)
    result = coordinator.management_device_settings(_reference(hass, device_id))
    assert result[field]["value"] is False
    assert management_catalog(hass, entry.entry_id)["selected"]["devices"][0]["settings"] == result
    client.execute.assert_awaited_once()


async def test_successive_device_controls_preserve_independent_confirmed_fields(hass, installation, admin):
    _, device_id, coordinator, client = installation
    await _call(hass, ManagementAction.RENAME_DEVICE, {"device_id": device_id, "alias": "Example"}, admin)
    runtime = coordinator._management_results
    client.execute.return_value = {"enabled": False}
    await _call(hass, ManagementAction.SET_DEVICE_CHIME, {"device_id": device_id, "enabled": False}, admin)
    fields = coordinator.management_device_settings(_reference(hass, device_id))
    assert fields["alias"]["value"] == "Example" and fields["chime"]["value"] is False
    assert coordinator._management_results is runtime
    assert client.execute.await_count == 2


@pytest.mark.parametrize("failure", ["malformed", "vanished"])
async def test_unreconciled_device_results_are_never_redirected_or_replayed(hass, installation, admin, failure):
    from custom_components.my_verisure.management_websocket import management_catalog
    entry, device_id, coordinator, client = installation

    async def execute(*args):
        if failure == "vanished":
            coordinator.data["detailed_installation"]["installation"]["devices"] = []
            return {"alias": "Example"}
        return {"alias": "Different", "secret": "PRIVATE"}

    client.execute.side_effect = execute
    with pytest.raises(HomeAssistantError) as caught:
        await _call(hass, ManagementAction.RENAME_DEVICE, {"device_id": device_id, "alias": "Example"}, admin)
    assert "PRIVATE" not in str(caught.value)
    if failure == "vanished":
        assert "confirmed" in str(caught.value)
        assert management_catalog(hass, entry.entry_id)["selected"]["devices"] == []
    else:
        assert coordinator.management_device_settings(_reference(hass, device_id))["alias"]["state"] == "unconfirmed"
    client.execute.assert_awaited_once()


async def test_device_permission_denial_does_not_create_pending_state(hass, installation, admin):
    _, device_id, coordinator, client = installation
    coordinator.data["detailed_installation"]["installation"]["services"][0]["active"] = False
    with pytest.raises(HomeAssistantError, match="unavailable"):
        await _call(hass, ManagementAction.RENAME_DEVICE, {"device_id": device_id, "alias": "Example"}, admin)
    assert "_management_results" not in coordinator.__dict__
    client.execute.assert_not_awaited()


async def test_surprise_device_challenge_stops_automation_and_clears_pending_state(hass, installation):
    entry, device_id, coordinator, client = installation
    hass.config_entries.async_update_entry(entry, options={CONF_MANAGEMENT_ENABLED: True, "automation_actions": ["rename_device"]})
    challenge = KeyRenameChallenge(
        KeyRenameIntent("test", "SDVFAST", "session", "a" * 64, "PRIVATE_ALIAS", "original"),
        "PRIVATE_CHALLENGE", ((72, "••••98"),),
    )
    client.execute.side_effect = KeyRenameVerificationRequired(challenge)
    result = await _call(hass, ManagementAction.RENAME_DEVICE, {"device_id": device_id, "alias": "Example"}, response=True)
    assert result == {"outcome": "intervention_required", "reason": "sms_verification_required", "action": "rename_device"}
    view = coordinator.management_device_settings(_reference(hass, device_id))
    assert view["alias"]["state"] == "unconfirmed" and view["alias"]["value"] is None
    assert "PRIVATE" not in repr(result) + repr(view)
    client.execute.assert_awaited_once()


@pytest.mark.parametrize("sms", [False, True])
@pytest.mark.parametrize("accepted", [False, True])
async def test_visit_automation_challenge_reports_intervention_and_known_acceptance(hass, installation, sms, accepted):
    entry, _, coordinator, client = installation
    hass.config_entries.async_update_entry(entry, options={CONF_MANAGEMENT_ENABLED: True, "automation_actions": ["schedule_maintenance"]})
    coordinator.data["detailed_installation"]["installation"]["services"].append({"id_service": "67", "active": True, "visible": True})
    client.execute.side_effect = ManagementVerificationRequired(sms=sms, operation_accepted=accepted)
    result = await _call(hass, ManagementAction.SCHEDULE_MAINTENANCE, {
        "config_entry_id": entry.entry_id, "appointment_ref": "a" * 64,
        "date": "2027-01-09", "slot": "9-13", "confirm": True,
    }, response=True)
    expected = {"outcome": "intervention_required", "reason": "sms_verification_required" if sms else "official_app_verification_required", "action": "schedule_maintenance"}
    if accepted:
        expected["operation_accepted"] = True
    assert result == expected
    client.execute.assert_awaited_once()


async def test_interactive_visit_service_does_not_handle_or_send_private_proof(hass, installation, admin):
    entry, _, _, client = installation
    client.execute.side_effect = ManagementVerificationRequired(sms=False)
    with pytest.raises(HomeAssistantError):
        await _call(hass, ManagementAction.LIST_MAINTENANCE, {"config_entry_id": entry.entry_id}, admin, response=True)
    client.execute.assert_awaited_once()


async def test_device_action_resolves_opaque_target_and_waits_for_confirmation(hass, installation, admin):
    _, device_id, _, client = installation
    result = await _call(
        hass, ManagementAction.RENAME_DEVICE, {"device_id": device_id, "alias": "Example"},
        admin, response=True,
    )
    assert result == {"alias": "Example"}
    action, context, target, values = client.execute.await_args.args
    assert (action, context.installation_id, target.code, values) == (
        ManagementAction.RENAME_DEVICE, "test", "06", {"alias": "Example"},
    )


@pytest.mark.parametrize("parent_id", [None, "script-parent"])
async def test_actions_require_an_administrator_when_a_user_is_supplied(hass, installation, admin, parent_id):
    _, device_id, coordinator, client = installation
    user = await hass.auth.async_create_user("Member", group_ids=[GROUP_ID_USER])
    assert not user.is_admin
    context = Context(user_id=user.id, parent_id=parent_id)
    with pytest.raises(Unauthorized):
        await _call(
            hass, ManagementAction.RENAME_DEVICE,
            {"device_id": device_id, "alias": "Example"}, context,
        )
    coordinator.async_login.assert_not_awaited()
    client.execute.assert_not_awaited()


@pytest.mark.parametrize("origin", ["system", "child", "empty_user"])
async def test_automation_can_read_an_enabled_owned_installation(hass, installation, origin):
    entry, _, _, client = installation
    context = {
        "system": Context(), "child": Context(parent_id="automation-parent"),
        "empty_user": Context(user_id=""),
    }[origin]
    client.execute.return_value = {"items": []}
    assert await _call(
        hass, ManagementAction.LIST_KEYS, {"config_entry_id": entry.entry_id}, context, response=True,
    ) == {"items": []}
    client.execute.assert_awaited_once()


@pytest.mark.parametrize("origin", ["system", "admin_child", "empty_user"])
async def test_automation_write_requires_per_action_opt_in(hass, installation, admin, origin):
    _, device_id, coordinator, client = installation
    context = {
        "system": Context(), "admin_child": Context(user_id=admin.user_id, parent_id="script-parent"),
        "empty_user": Context(user_id=""),
    }[origin]
    with pytest.raises(HomeAssistantError, match="not enabled for automation"):
        await _call(
            hass, ManagementAction.RENAME_DEVICE, {"device_id": device_id, "alias": "Example"}, context,
        )
    coordinator.async_login.assert_not_awaited()
    client.execute.assert_not_awaited()


@pytest.mark.parametrize("origin", ["system", "admin_child", "empty_user"])
async def test_enabled_automatic_write_keeps_the_same_owner_and_target_checks(hass, installation, admin, origin):
    entry, device_id, _, client = installation
    hass.config_entries.async_update_entry(
        entry, options={CONF_MANAGEMENT_ENABLED: True, "automation_actions": ["rename_device"]},
    )
    context = {
        "system": Context(), "admin_child": Context(user_id=admin.user_id, parent_id="script-parent"),
        "empty_user": Context(user_id=""),
    }[origin]
    assert await _call(
        hass, ManagementAction.RENAME_DEVICE, {"device_id": device_id, "alias": "Example"}, context, response=True,
    ) == {"alias": "Example"}
    client.execute.assert_awaited_once()
    assert client.execute.await_args.args[1].installation_id == "test"
    assert client.execute.await_args.args[2].code == "06"


async def test_another_action_grant_does_not_authorize_a_write(hass, installation):
    entry, device_id, coordinator, client = installation
    hass.config_entries.async_update_entry(
        entry, options={CONF_MANAGEMENT_ENABLED: True, "automation_actions": ["rename_key"]},
    )
    with pytest.raises(HomeAssistantError, match="not enabled for automation"):
        await _call(hass, ManagementAction.RENAME_DEVICE, {"device_id": device_id, "alias": "Example"})
    coordinator.async_login.assert_not_awaited()
    client.execute.assert_not_awaited()


async def test_automation_write_grant_does_not_cross_entry_boundaries(hass, installation):
    entry, _, _, client = installation
    hass.config_entries.async_update_entry(
        entry, options={CONF_MANAGEMENT_ENABLED: True, "automation_actions": ["rename_key"]},
    )
    other = MockConfigEntry(
        domain=DOMAIN, state=ConfigEntryState.LOADED, data={"installation_id": "other"},
        options={CONF_MANAGEMENT_ENABLED: True},
    )
    other.add_to_hass(hass)
    coordinator = object.__new__(MyVerisureDataUpdateCoordinator)
    coordinator.config_entry = other
    coordinator.installation_id = "other"
    coordinator.async_login = AsyncMock(return_value=True)
    other.runtime_data = coordinator
    values = {"config_entry_id": other.entry_id, "key_ref": "a" * 64, "alias": "Example"}
    with pytest.raises(HomeAssistantError, match="not enabled for automation"):
        await _call(hass, ManagementAction.RENAME_KEY, values)
    coordinator.async_login.assert_not_awaited()
    client.execute.assert_not_awaited()
    await _call(hass, ManagementAction.RENAME_KEY, {**values, "config_entry_id": entry.entry_id})
    client.execute.assert_awaited_once()
    assert client.execute.await_args.args[1].installation_id == "test"


@pytest.mark.parametrize("revoke_management", [True, False])
async def test_permission_revoked_during_authentication_stops_before_dispatch(hass, installation, revoke_management):
    entry, device_id, coordinator, client = installation
    hass.config_entries.async_update_entry(
        entry, options={CONF_MANAGEMENT_ENABLED: True, "automation_actions": ["rename_device"]},
    )

    async def login_then_revoke():
        hass.config_entries.async_update_entry(entry, options={
            CONF_MANAGEMENT_ENABLED: not revoke_management,
            "automation_actions": ["rename_device"] if revoke_management else [],
        })
        return True

    coordinator.async_login.side_effect = login_then_revoke
    with pytest.raises(HomeAssistantError, match="Enable installation management|not enabled for automation"):
        await _call(hass, ManagementAction.RENAME_DEVICE, {"device_id": device_id, "alias": "Example"})
    coordinator.async_login.assert_awaited_once()
    client.execute.assert_not_awaited()


@pytest.mark.parametrize("response", [True, False])
async def test_automated_sms_challenge_requires_intervention_without_sending_sms(hass, installation, response):
    entry, _, _, client = installation
    hass.config_entries.async_update_entry(
        entry, options={CONF_MANAGEMENT_ENABLED: True, "automation_actions": ["rename_key"]},
    )
    challenge = KeyRenameChallenge(
        KeyRenameIntent("test", "SDVFAST", "session", "a" * 64, "PRIVATE_ALIAS", "original"),
        "PRIVATE_CHALLENGE", ((72, "••••98"),),
    )
    client.execute.side_effect = KeyRenameVerificationRequired(challenge)
    values = {"config_entry_id": entry.entry_id, "key_ref": "a" * 64, "alias": "PRIVATE_ALIAS"}
    if response:
        result = await _call(hass, ManagementAction.RENAME_KEY, values, response=True)
        assert result == {
            "outcome": "intervention_required", "reason": "sms_verification_required", "action": "rename_key",
        }
        public = repr(result)
    else:
        with pytest.raises(HomeAssistantError, match="SMS verification") as caught:
            await _call(hass, ManagementAction.RENAME_KEY, values)
        public = str(caught.value)
    assert "PRIVATE_ALIAS" not in public
    assert "PRIVATE_CHALLENGE" not in public
    assert "••••98" not in public
    assert [call.args[0] for call in client.execute.await_args_list] == [ManagementAction.RENAME_KEY]


@pytest.mark.parametrize("state", ["disabled", "busy", "unloading", "role"])
async def test_automatic_read_keeps_management_lifecycle_and_role_guards(hass, installation, state):
    entry, _, coordinator, client = installation
    if state == "disabled":
        hass.config_entries.async_update_entry(entry, options={})
    elif state == "busy":
        await coordinator._get_operation_state().lock.acquire()
    elif state == "unloading":
        coordinator._closing = True
    else:
        coordinator.data["detailed_installation"]["installation"]["role"] = "GUEST"
    try:
        with pytest.raises(HomeAssistantError):
            await _call(hass, ManagementAction.LIST_KEYS, {"config_entry_id": entry.entry_id}, response=True)
    finally:
        if state == "busy":
            coordinator._get_operation_state().lock.release()
    client.execute.assert_not_awaited()


@pytest.mark.parametrize("field", ["origin", "automatic"])
async def test_service_payload_cannot_choose_its_own_admission_origin(hass, installation, field):
    _, device_id, coordinator, client = installation
    with pytest.raises(probatio.Invalid):
        await _call(
            hass, ManagementAction.RENAME_DEVICE,
            {"device_id": device_id, "alias": "Example", field: "interactive"},
        )
    coordinator.async_login.assert_not_awaited()
    client.execute.assert_not_awaited()


async def test_unknown_user_is_rejected_before_provider_admission(hass, installation):
    _, device_id, coordinator, client = installation
    with pytest.raises(UnknownUser):
        await _call(
            hass, ManagementAction.RENAME_DEVICE, {"device_id": device_id, "alias": "Example"},
            Context(user_id="unknown-user"),
        )
    coordinator.async_login.assert_not_awaited()
    client.execute.assert_not_awaited()


@pytest.mark.parametrize("action", [
    ManagementAction.SET_WIFI_CONFIGURATION, ManagementAction.SEND_KEY_RENAME_SMS,
    ManagementAction.CONFIRM_KEY_RENAME,
])
async def test_private_automation_phase_is_denied_even_at_coordinator_boundary(installation, action):
    _, _, coordinator, client = installation
    with pytest.raises(ManagementError, match="interactive administrator"):
        await coordinator.async_manage_installation(action, frozenset(), {}, origin=ManagementOrigin.AUTOMATION)
    coordinator.async_login.assert_not_awaited()
    client.execute.assert_not_awaited()


async def test_permission_revoked_during_generation_stops_before_dispatch(hass, installation):
    entry, device_id, coordinator, client = installation
    hass.config_entries.async_update_entry(
        entry, options={CONF_MANAGEMENT_ENABLED: True, "automation_actions": ["rename_device"]},
    )

    async def generation_then_revoke():
        hass.config_entries.async_update_entry(entry, options={CONF_MANAGEMENT_ENABLED: True})

    coordinator._advance_state_generation = AsyncMock(side_effect=generation_then_revoke)
    with pytest.raises(HomeAssistantError, match="not enabled for automation"):
        await _call(hass, ManagementAction.RENAME_DEVICE, {"device_id": device_id, "alias": "Example"})
    coordinator._advance_state_generation.assert_awaited_once()
    client.execute.assert_not_awaited()


@pytest.mark.parametrize("permission", [["rename_device", "unknown"], "rename_device", ["send_key_rename_sms"]])
async def test_malformed_stored_grants_cannot_enable_automatic_writes(hass, installation, permission):
    entry, device_id, coordinator, client = installation
    hass.config_entries.async_update_entry(
        entry, options={CONF_MANAGEMENT_ENABLED: True, "automation_actions": permission},
    )
    with pytest.raises(HomeAssistantError, match="not enabled for automation"):
        await _call(hass, ManagementAction.RENAME_DEVICE, {"device_id": device_id, "alias": "Example"})
    coordinator.async_login.assert_not_awaited()
    client.execute.assert_not_awaited()


@pytest.mark.parametrize("finish", ["complete", "unload"])
async def test_automatic_work_serializes_and_unload_drains_the_active_operation(hass, installation, finish):
    entry, device_id, coordinator, client = installation
    hass.config_entries.async_update_entry(
        entry, options={CONF_MANAGEMENT_ENABLED: True, "automation_actions": ["rename_device"]},
    )
    entered, release = asyncio.Event(), asyncio.Event()

    async def wait_for_provider(*args):
        entered.set()
        await release.wait()
        return {"alias": "Example"}

    client.execute.side_effect = wait_for_provider
    values = {"device_id": device_id, "alias": "Example"}
    first = asyncio.create_task(_call(hass, ManagementAction.RENAME_DEVICE, values))
    try:
        await asyncio.wait_for(entered.wait(), 5)
        with pytest.raises(HomeAssistantError, match="already in progress"):
            await _call(hass, ManagementAction.RENAME_DEVICE, values)
        assert client.execute.await_count == 1
        if finish == "complete":
            release.set()
            await first
        else:
            coordinator.async_shutdown = AsyncMock()
            await MyVerisureDataUpdateCoordinator.async_cleanup(coordinator)
            with pytest.raises(asyncio.CancelledError):
                await first
            coordinator.async_shutdown.assert_awaited_once()
        assert coordinator._operation_tasks == {}
        assert not coordinator._get_operation_state().lock.locked()
        assert client.execute.await_count == 1
    finally:
        release.set()
        first.cancel()
        await asyncio.gather(first, return_exceptions=True)


@pytest.mark.parametrize("data", [{"alias": "_invalid"}, {"alias": "    "}, {"alias": "Nice", "other": "unexpected"}])
async def test_invalid_or_extra_parameters_stop_before_authentication(hass, installation, admin, data):
    _, device_id, coordinator, client = installation
    with pytest.raises(probatio.Invalid):
        await _call(hass, ManagementAction.RENAME_DEVICE, {"device_id": device_id, **data}, admin)
    coordinator.async_login.assert_not_awaited()
    client.execute.assert_not_awaited()


async def test_sensor_mode_write_requires_one_partial_mode(hass, installation, admin):
    _, device_id, _, client = installation
    with pytest.raises(probatio.Invalid, match="partial_day or partial_night"):
        await _call(hass, ManagementAction.SET_SENSOR_MODES, {"device_id": device_id}, admin)
    client.execute.assert_not_awaited()


@pytest.mark.parametrize("failure", ["disabled", "foreign", "role", "vanished", "busy"])
async def test_target_and_permissions_fail_without_provider_management_requests(
    hass, installation, admin, failure,
):
    entry, device_id, coordinator, client = installation
    if failure == "disabled":
        hass.config_entries.async_update_entry(entry, options={})
    elif failure == "foreign":
        device_id = "not-in-the-registry"
    elif failure == "role":
        coordinator.data["detailed_installation"]["installation"]["role"] = "GUEST"
    elif failure == "vanished":
        coordinator.data["detailed_installation"]["installation"]["devices"] = []
    else:
        await coordinator._get_operation_state().lock.acquire()
    try:
        with pytest.raises(HomeAssistantError):
            await _call(hass, ManagementAction.RENAME_DEVICE, {"device_id": device_id, "alias": "Example"}, admin)
    finally:
        if failure == "busy":
            coordinator._get_operation_state().lock.release()
    client.execute.assert_not_awaited()


async def test_installation_action_resolves_only_loaded_selected_entry(hass, installation, admin):
    entry, _, _, client = installation
    unloaded = MockConfigEntry(domain=DOMAIN, data={"installation_id": "outside"})
    unloaded.add_to_hass(hass)
    action = ManagementAction.LIST_MAINTENANCE
    with pytest.raises(HomeAssistantError, match="unavailable"):
        await _call(hass, action, {"config_entry_id": unloaded.entry_id}, admin, response=True)
    await _call(hass, action, {"config_entry_id": entry.entry_id}, admin, response=True)
    client.execute.assert_awaited_once()
    assert client.execute.await_args.args[2] is None


@pytest.mark.parametrize("action,values", [
    (ManagementAction.LIST_MAINTENANCE_SLOTS, {"date_from": "2027-01-09"}),
    (ManagementAction.SCHEDULE_MAINTENANCE, {"date": "2027-01-09", "slot": "9-13", "confirm": True}),
    (ManagementAction.CANCEL_MAINTENANCE, {"reason": "dontWant", "confirm": True}),
])
@pytest.mark.parametrize("observed", [False, True])
async def test_visit_service_preserves_optional_observed_revision(hass, installation, admin, action, values, observed):
    entry, _, coordinator, client = installation
    coordinator.data["detailed_installation"]["installation"]["services"].append({
        "id_service": "67", "active": True, "visible": True,
    })
    request = {"appointment_ref": "a" * 64, **values}
    if observed:
        request["expected_revision"] = "b" * 64
    client.execute.return_value = {"changed": False}
    await _call(hass, action, {"config_entry_id": entry.entry_id, **request}, admin, response=True)
    selected, context, target, forwarded = client.execute.await_args.args
    assert (selected, context.installation_id, target, forwarded) == (action, "test", None, request)


@pytest.mark.parametrize("action,values", [
    (ManagementAction.LIST_MAINTENANCE_SLOTS, {"date_from": "2027-01-09"}),
    (ManagementAction.SCHEDULE_MAINTENANCE, {"date": "2027-01-09", "slot": "9-13", "confirm": True}),
    (ManagementAction.CANCEL_MAINTENANCE, {"reason": "dontWant", "confirm": True}),
])
async def test_visit_service_rejects_nontext_revision_before_shared_client(hass, installation, admin, action, values):
    entry, _, _, client = installation
    with pytest.raises(probatio.Invalid):
        await _call(hass, action, {
            "config_entry_id": entry.entry_id, "appointment_ref": "a" * 64,
            "expected_revision": False, **values,
        }, admin, response=True)
    client.execute.assert_not_awaited()


@pytest.mark.parametrize(
    ("action", "values", "returned"),
    [
        (ManagementAction.RENAME_KEY, {"key_ref": "a" * 64, "alias": "Example"}, {"changed": True}),
        (ManagementAction.GET_BATTERY_DELIVERY, {"case_ref": "b" * 64}, {"courierCompany": "Example"}),
        (ManagementAction.SET_ROUTINE_NOTIFICATIONS, {"only_failures": False}, {"notify_only_failures": False, "changed": False}),
        (ManagementAction.RENAME_REMINDER, {"reminder_ref": "c" * 64, "name": "Example"}, {"name": "Example", "changed": False, "reminder_state": "d" * 64}),
        (ManagementAction.LIST_INSTALLATION_USERS, {}, {"items": [{"role": "OWNER"}]}),
        (ManagementAction.GET_BATTERY_DELIVERY_HISTORY, {"case_ref": "b" * 64}, {"events": []}),
    ],
)
async def test_followup_actions_forward_typed_parameters_for_selected_installation(
    hass, installation, admin, action, values, returned,
):
    entry, _, coordinator, client = installation
    if action in (ManagementAction.SET_ROUTINE_NOTIFICATIONS, ManagementAction.RENAME_REMINDER):
        coordinator.data["detailed_installation"]["installation"]["services"].extend([
            {"id_service": code, "active": True, "visible": True} for code in ("60", "62")
        ])
    client.execute.return_value = returned
    assert await _call(
        hass, action, {"config_entry_id": entry.entry_id, **values}, admin, response=True,
    ) == returned
    selected, context, target, request = client.execute.await_args.args
    assert (selected, context.installation_id, target, request) == (action, "test", None, values)


@pytest.mark.parametrize("confirmed", [True, False])
async def test_wifi_configuration_uses_private_flow_and_discards_passphrase(
    hass, installation, enable_custom_integrations, confirmed,
):
    entry, _, coordinator, client = installation
    old_data = dict(entry.data)
    old_options = dict(entry.options)
    coordinator.data["detailed_installation"]["installation"]["services"].append({"id_service": "509", "active": True, "visible": True})
    client.execute.return_value = {"confirmed": True}
    initial = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": "reconfigure", "entry_id": entry.entry_id},
    )
    assert initial["menu_options"] == ["wifi_status", "alarm_wifi", "visits"]
    initial = await hass.config_entries.flow.async_configure(initial["flow_id"], {"next_step_id": "alarm_wifi"})
    assert initial["type"] == "form"
    password_field = next(key for key in initial["data_schema"].schema if key.schema == "wifi_passphrase")
    assert initial["data_schema"].schema[password_field].config["type"] == "password"
    assert not hass.services.has_service(DOMAIN, ManagementAction.SET_WIFI_CONFIGURATION.value)

    result = await hass.config_entries.flow.async_configure(initial["flow_id"], {
        "wifi_ssid": "Example", "wifi_passphrase": "test-passphrase", "wifi_confirm": confirmed,
    })
    assert "test-passphrase" not in repr(result)
    if confirmed:
        assert result["reason"] == "reconfigure_successful"
        assert client.execute.await_args.args[0] is ManagementAction.SET_WIFI_CONFIGURATION
        assert client.execute.await_args.args[3]["network"].passphrase == "test-passphrase"
    else:
        assert result["errors"] == {"wifi_confirm": "wifi_confirm_required"}
        client.execute.assert_not_awaited()
    assert dict(entry.data) == old_data
    assert dict(entry.options) == old_options
    if result["type"] == "form":
        hass.config_entries.flow.async_abort(result["flow_id"])


async def _open_key_rename(hass, coordinator, client, entry, items):
    detail = coordinator.data["detailed_installation"]["installation"]
    detail.update({"panel": "SDVFAST", "capabilities": "permissions"})
    detail["services"].append({"id_service": "40", "active": True, "visible": True})
    client.execute.return_value = {"items": items}
    menu = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": "reconfigure", "entry_id": entry.entry_id},
    )
    assert menu["type"] == "menu"
    assert menu["menu_options"] == ["key_rename", "visits"]
    client.execute.assert_not_awaited()
    return await hass.config_entries.flow.async_configure(menu["flow_id"], {"next_step_id": "key_rename"})


@pytest.mark.parametrize("terminal", ["confirmed", "sms_failed", "cancelled"])
async def test_inline_alias_private_rest_transport(
    hass, hass_client, installation, enable_custom_integrations, terminal,
):
    """Exercise the panel's real HA REST contract using only synthetic provider data."""
    from custom_components.my_verisure.core.application.exceptions import MyVerisureError

    entry, _, coordinator, client = installation
    coordinator.data["detailed_installation"]["installation"]["services"].append(
        {"id_service": "40", "active": True, "visible": True},
    )
    assert await async_setup_component(hass, "http", {})
    assert config_entry_api.async_setup(hass)
    http = await hass_client()
    root = "/api/config/config_entries/flow"
    response = await http.post(root, json={"handler": DOMAIN, "entry_id": entry.entry_id})
    assert response.status == 200
    menu = await response.json()
    assert menu["type"] == "menu" and menu["handler"] == DOMAIN
    client.execute.assert_not_awaited()
    resource = f"{root}/{menu['flow_id']}"
    ref = "a" * 64
    client.execute.return_value = {"items": [{"alias": "Synthetic key", "key_ref": ref}]}
    response = await http.post(resource, json={"next_step_id": "key_rename"})
    assert response.status == 200
    form = await response.json()
    assert form["flow_id"] == menu["flow_id"] and form["step_id"] == "key_rename"
    assert form["data_schema"][0]["options"] == [[ref, "Synthetic key"]]
    challenge = KeyRenameChallenge(
        KeyRenameIntent("test", "SDVFAST", "digest", ref, "Synthetic alias", "original"),
        "synthetic-challenge", ((72, "••••98"),),
    )
    client.execute.side_effect = KeyRenameVerificationRequired(challenge)
    response = await http.post(resource, json={"key_ref": ref, "key_alias": "Synthetic alias", "key_confirm": True})
    phone = await response.json()
    assert phone["step_id"] == "key_rename_phone"
    assert phone["data_schema"][0]["options"] == [["0", "••••98"]]
    assert "synthetic-challenge" not in repr(phone)
    if terminal == "cancelled":
        response = await http.delete(resource)
        assert response.status == 200
        assert not hass.config_entries.flow.async_progress()
        assert client.execute.await_count == 2
        return
    client.execute.side_effect = MyVerisureError("synthetic-private-body") if terminal == "sms_failed" else None
    client.execute.return_value = {"sent": True}
    response = await http.post(resource, json={"phone_id": "0"})
    verify = await response.json()
    if terminal == "sms_failed":
        assert verify["type"] == "abort" and verify["reason"] == "key_rename_sms_unconfirmed"
        assert "data_schema" not in verify
        assert "synthetic-private-body" not in repr(verify)
        return
    assert verify["step_id"] == "key_rename_verify"
    assert verify["data_schema"][0]["selector"]["text"]["type"] == "password"
    client.execute.return_value = {"alias": "Synthetic alias", "changed": True}
    response = await http.post(resource, json={"otp_code": "001234"})
    finished = await response.json()
    assert finished["type"] == "abort" and finished["reason"] == "key_rename_successful"
    assert "001234" not in repr(finished)
    assert not hass.config_entries.flow.async_progress()
    assert dict(entry.data) == {"installation_id": "test"}
    assert dict(entry.options) == {CONF_MANAGEMENT_ENABLED: True}


async def test_inline_alias_rest_start_requires_an_administrator(
    hass, hass_client, hass_read_only_access_token, installation,
):
    """A read-only HA account cannot open a protected installation flow."""
    entry, _, _, client = installation
    assert await async_setup_component(hass, "http", {})
    assert await async_setup_component(hass, "api", {})
    assert config_entry_api.async_setup(hass)
    http = await hass_client(hass_read_only_access_token)
    # Prove the account authenticates; HA maps require_admin's Unauthorized to 401.
    assert (await http.get("/api/")).status == 200
    response = await http.post("/api/config/config_entries/flow", json={"handler": DOMAIN, "entry_id": entry.entry_id})
    assert response.status == 401
    client.execute.assert_not_awaited()
    assert not hass.config_entries.flow.async_progress()


@pytest.mark.parametrize("terminal", ["confirmed", "sms_failed", "blocked", "cancelled", "expired", "expired_after_send"])
async def test_key_rename_sms_uses_private_flow(
    hass, installation, enable_custom_integrations, terminal,
):
    from custom_components.my_verisure.core.application.exceptions import (
        MyVerisureError, MyVerisureServiceBlockedError,
    )

    entry, _, coordinator, client = installation
    old_data, old_options = dict(entry.data), dict(entry.options)
    ref = "a" * 64
    rename = await _open_key_rename(hass, coordinator, client, entry, [
        {"alias": "Example", "key_ref": ref},
        {"alias": "Example", "key_ref": "b" * 64},
        {"alias": "Uneditable"},
    ])
    assert rename["step_id"] == "key_rename"
    assert client.execute.await_args.args[0] is ManagementAction.LIST_KEYS
    flow_id = rename["flow_id"]
    rename_inputs = {"key_ref": ref, "key_alias": "New example", "key_confirm": True}
    result = await hass.config_entries.flow.async_configure(flow_id, {**rename_inputs, "key_confirm": False})
    assert result["errors"] == {"key_confirm": "key_confirm_required"}
    result = await hass.config_entries.flow.async_configure(flow_id, {**rename_inputs, "key_alias": " "})
    assert result["errors"] == {"key_alias": "key_alias_invalid"}
    assert client.execute.await_count == 1

    challenge = KeyRenameChallenge(
        KeyRenameIntent("test", "SDVFAST", "digest", ref, "New example", "original"),
        "private-challenge", ((72, "••••98"),),
    )
    client.execute.side_effect = KeyRenameVerificationRequired(challenge)
    phone = await hass.config_entries.flow.async_configure(flow_id, rename_inputs)
    assert phone["step_id"] == "key_rename_phone"
    assert "private-challenge" not in repr(phone)
    assert "••••98" in repr(phone["data_schema"])
    assert client.execute.await_args.args[0] is ManagementAction.RENAME_KEY
    assert client.execute.await_args.args[3] == {"key_ref": ref, "alias": "New example"}
    assert not hass.services.has_service(DOMAIN, ManagementAction.SEND_KEY_RENAME_SMS.value)
    assert not hass.services.has_service(DOMAIN, ManagementAction.CONFIRM_KEY_RENAME.value)
    if terminal == "cancelled":
        hass.config_entries.flow.async_abort(flow_id)
        assert client.execute.await_count == 2
        return
    if terminal == "expired":
        challenge.expires_at = 0
        result = await hass.config_entries.flow.async_configure(flow_id, {"phone_id": "0"})
        assert result["reason"] == "key_rename_expired"
        assert client.execute.await_count == 2
        return

    client.execute.side_effect = MyVerisureError("private response") if terminal == "sms_failed" else None
    client.execute.return_value = {"sent": True}
    verify = await hass.config_entries.flow.async_configure(flow_id, {"phone_id": "0"})
    assert client.execute.await_args.args[0] is ManagementAction.SEND_KEY_RENAME_SMS
    assert client.execute.await_args.args[3] == {"challenge": challenge, "phone": "0"}
    if terminal == "sms_failed":
        assert verify["reason"] == "key_rename_sms_unconfirmed"
        assert "private response" not in repr(verify)
        return
    assert verify["step_id"] == "key_rename_verify"
    code = next(key for key in verify["data_schema"].schema if key.schema == "otp_code")
    assert verify["data_schema"].schema[code].config["type"] == "password"
    invalid = await hass.config_entries.flow.async_configure(flow_id, {"otp_code": "12345"})
    assert invalid["errors"] == {"otp_code": "otp_invalid"}
    assert client.execute.await_count == 3
    if terminal == "expired_after_send":
        challenge.expires_at = 0
        result = await hass.config_entries.flow.async_configure(flow_id, {"otp_code": "001234"})
        assert result["reason"] == "key_rename_expired"
        assert client.execute.await_count == 3
        return
    client.execute.side_effect = MyVerisureServiceBlockedError("private response") if terminal == "blocked" else None
    client.execute.return_value = {"alias": "New example", "changed": True}
    finished = await hass.config_entries.flow.async_configure(flow_id, {"otp_code": "001234"})
    assert finished["reason"] == ("key_rename_provider_blocked" if terminal == "blocked" else "key_rename_successful")
    assert client.execute.await_args.args[0] is ManagementAction.CONFIRM_KEY_RENAME
    assert client.execute.await_args.args[3] == {"challenge": challenge, "code": "001234"}
    assert "001234" not in repr(finished)
    assert "private response" not in repr(finished)
    assert dict(entry.data) == old_data
    assert dict(entry.options) == old_options


async def test_key_rename_with_no_editable_keys_aborts_without_write(hass, installation, enable_custom_integrations):
    entry, _, coordinator, client = installation
    result = await _open_key_rename(hass, coordinator, client, entry, [{"alias": "Unavailable"}])
    assert result["reason"] == "key_rename_unavailable"
    assert client.execute.await_args.args[0] is ManagementAction.LIST_KEYS
    assert client.execute.await_count == 1


@pytest.mark.parametrize("outcome", ["allowed", "blocked", "denied"])
async def test_key_rename_without_otp_returns_final_result(hass, installation, enable_custom_integrations, outcome):
    from custom_components.my_verisure.core.application.exceptions import (
        MyVerisureError, MyVerisureServiceBlockedError,
    )

    entry, _, coordinator, client = installation
    ref = "a" * 64
    rename = await _open_key_rename(hass, coordinator, client, entry, [{"alias": "Example", "key_ref": ref}])
    client.execute.return_value = {"alias": "New example", "changed": True}
    client.execute.side_effect = {
        "blocked": MyVerisureServiceBlockedError("private"),
        "denied": MyVerisureError("private"),
    }.get(outcome)
    result = await hass.config_entries.flow.async_configure(rename["flow_id"], {
        "key_ref": ref, "key_alias": "New example", "key_confirm": True,
    })
    assert result["reason"] == {
        "allowed": "key_rename_successful", "blocked": "key_rename_provider_blocked", "denied": "key_rename_unconfirmed",
    }[outcome]
    assert client.execute.await_count == 2
    assert "private" not in repr(result)


async def test_management_port_is_available_in_the_real_composition_root(tmp_path):
    from custom_components.my_verisure.core.application.management import ManagementRepository
    from custom_components.my_verisure.core.dependency_injection.composition_root import (
        build_my_verisure_composition_root,
    )

    root = build_my_verisure_composition_root(project_root=tmp_path)
    assert isinstance(root.get(ManagementRepository), ManagementClient)


@pytest.mark.parametrize("error_name", ["auth", "blocked", "internal"])
async def test_management_provider_errors_never_expose_payloads(hass, installation, admin, error_name):
    from custom_components.my_verisure.core.application.exceptions import (
        MyVerisureAuthenticationError, MyVerisureServiceBlockedError, MyVerisureError,
    )

    _, device_id, _, client = installation
    error, message = {
        "auth": (MyVerisureAuthenticationError, "authentication"),
        "blocked": (MyVerisureServiceBlockedError, "blocked requests"),
        "internal": (MyVerisureError, "could not confirm"),
    }[error_name]
    client.execute.side_effect = error("private message")
    with pytest.raises(HomeAssistantError, match=message) as caught:
        await _call(hass, ManagementAction.RENAME_DEVICE, {"device_id": device_id, "alias": "Example"}, admin)
    assert "private message" not in str(caught.value)


async def test_sensor_mode_write_accepts_explicit_false(hass, installation, admin):
    _, device_id, _, client = installation
    client.execute.return_value = {"partial_day": True, "partial_night": False, "total": True}
    await _call(
        hass, ManagementAction.SET_SENSOR_MODES,
        {"device_id": device_id, "partial_night": False}, admin,
    )
    assert client.execute.await_args.args[3] == {"partial_night": False}


async def test_installation_hub_is_not_a_physical_management_target(hass, installation, admin):
    entry, _, coordinator, client = installation
    hub = dr.async_get(hass).async_get_device_by_identifier((DOMAIN, entry.entry_id), entry.entry_id)
    with pytest.raises(HomeAssistantError, match="physical"):
        await _call(hass, ManagementAction.RENAME_DEVICE, {"device_id": hub.id, "alias": "Example"}, admin)
    coordinator.async_login.assert_not_awaited()
    client.execute.assert_not_awaited()
