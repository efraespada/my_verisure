"""Private Wi-Fi forms cannot outlive or silently switch their session.

Generated with ha-integration@aurora-smart-home v1.1.0
https://github.com/tonylofgren/aurora-smart-home
"""

# Imported shared pytest fixtures are intentionally shadowed by test arguments.
# flake8: noqa: F811

import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.components.config import config_entries as config_entry_api
from homeassistant.helpers import device_registry as dr, area_registry as ar
from homeassistant.setup import async_setup_component
from pytest_homeassistant.common import MockConfigEntry

from custom_components.my_verisure.core.api.exceptions import MyVerisureServiceBlockedError
from custom_components.my_verisure.core.application.management import ManagementAction as A, ManagementContext, ManagementError, WifiNetwork
from custom_components.my_verisure.core.const import DOMAIN
from custom_components.my_verisure.wifi_config_flow import WifiConfigFlow
from custom_components.my_verisure.device import async_setup_device, get_device_info
from custom_components.my_verisure.management_websocket import management_catalog
from custom_components.my_verisure.tests.test_management_services import installation, admin  # noqa: F401

INPUT = {"wifi_ssid": "Synthetic network", "wifi_passphrase": "synthetic-passphrase", "wifi_confirm": True}


async def open_wifi(hass, installation):
    entry, _, coordinator, client = installation
    coordinator.data["detailed_installation"]["installation"]["services"].append({"id_service": "509", "active": True, "visible": True})
    client.execute.return_value = {"confirmed": True}
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "reconfigure", "entry_id": entry.entry_id})
    if result["type"] == "menu":
        result = await hass.config_entries.flow.async_configure(result["flow_id"], {"next_step_id": "alarm_wifi"})
    return result


async def test_open_wifi_form_cannot_submit_under_a_replacement_session(hass, installation, enable_custom_integrations):
    _, _, coordinator, client = installation
    form = await open_wifi(hass, installation)
    coordinator.get_session_hash.return_value = "replacement-session"
    result = await hass.config_entries.flow.async_configure(form["flow_id"], INPUT)
    assert result["type"] == "abort" and result["reason"] == "wifi_form_expired"
    client.execute.assert_not_awaited()


@pytest.mark.parametrize("response", [None, {}, {"confirmed": False}, {"confirmed": 1}, {"confirmed": True, "ssid": "PRIVATE"}])
async def test_wifi_form_only_reports_exact_provider_confirmation(hass, installation, enable_custom_integrations, response):
    _, _, _, client = installation
    form = await open_wifi(hass, installation)
    client.execute.return_value = response
    result = await hass.config_entries.flow.async_configure(form["flow_id"], INPUT)
    assert result["type"] == "abort" and result["reason"] == "wifi_change_unconfirmed"
    assert "PRIVATE" not in repr(result)
    assert client.execute.await_args.args[0] is A.SET_WIFI_CONFIGURATION


@pytest.fixture
def private_wifi():
    clock = SimpleNamespace(now=0, handles=[])

    def call_at(deadline, callback):
        handle = SimpleNamespace(deadline=deadline, callback=callback, cancel=Mock())
        clock.handles.append(handle)
        return handle

    hass = SimpleNamespace(loop=SimpleNamespace(time=lambda: clock.now, call_at=call_at))
    flow = WifiConfigFlow(hass, lambda **values: {"type": "form", **values}, lambda **values: {"type": "abort", **values})
    coordinator = SimpleNamespace(config_entry=SimpleNamespace(options={"management_enabled": True}),
        wifi_form_context=Mock(return_value=ManagementContext("synthetic", "SDVFAST", "permissions", {"509": {}})),
        wifi_form_generation=Mock(return_value=0),
        get_session_hash=Mock(return_value="session"), async_manage_installation=AsyncMock(return_value={"confirmed": True}))
    return flow, clock, coordinator


async def test_wifi_requires_opening_a_form_before_submitting_credentials(private_wifi):
    flow, _, coordinator = private_wifi
    result = await flow.async_step(coordinator, "alarm_wifi", INPUT)
    assert result == {"type": "abort", "reason": "wifi_form_expired"}
    coordinator.async_manage_installation.assert_not_awaited()


@pytest.mark.parametrize("values,error", [
    ({}, "wifi_invalid_network"), ({**INPUT, "extra": "PRIVATE"}, "wifi_invalid_network"),
    ({**INPUT, "wifi_ssid": True}, "wifi_invalid_network"), ({**INPUT, "wifi_passphrase": True}, "wifi_invalid_network"),
    ({**INPUT, "wifi_confirm": False}, "wifi_confirm_required"),
])
async def test_input_errors_preserve_the_original_lease_without_retaining_credentials(private_wifi, values, error):
    flow, clock, coordinator = private_wifi
    await flow.async_step(coordinator, "alarm_wifi", None)
    scope = flow._scope
    clock.now = 100
    result = await flow.async_step(coordinator, "alarm_wifi", values)
    assert error in result["errors"].values()
    assert flow._scope is scope and scope.deadline == 300 and len(clock.handles) == 1
    assert "PRIVATE" not in repr(result)
    assert all(value not in repr(vars(flow)) for value in (INPUT["wifi_ssid"], INPUT["wifi_passphrase"]))
    flow.close(); flow.close()
    clock.handles[0].cancel.assert_called_once()
    coordinator.async_manage_installation.assert_not_awaited()


@pytest.mark.parametrize("fire_callback", [False, True])
async def test_server_expiry_cannot_be_extended_by_an_old_form(private_wifi, fire_callback):
    flow, clock, coordinator = private_wifi
    await flow.async_step(coordinator, "alarm_wifi", None)
    clock.now = 300
    if fire_callback:
        clock.handles[0].callback()
    result = await flow.async_step(coordinator, "alarm_wifi", INPUT)
    assert result == {"type": "abort", "reason": "wifi_form_expired"}
    assert flow._scope is None and flow._timer is None
    coordinator.async_manage_installation.assert_not_awaited()


@pytest.mark.parametrize("initial", [False, True])
async def test_permission_and_context_revocation_are_checked_before_input(private_wifi, initial):
    flow, _, coordinator = private_wifi
    if initial:
        await flow.async_step(coordinator, "alarm_wifi", None)
    coordinator.wifi_form_context.side_effect = ManagementError("PRIVATE")
    result = await flow.async_step(coordinator, "alarm_wifi", INPUT if initial else None)
    assert result["reason"] == ("wifi_form_expired" if initial else "wifi_installation_unavailable")
    coordinator.async_manage_installation.assert_not_awaited()


async def test_disabled_management_closes_a_private_form(private_wifi):
    flow, _, coordinator = private_wifi
    await flow.async_step(coordinator, "alarm_wifi", None)
    coordinator.config_entry.options["management_enabled"] = False
    assert await flow.async_step(coordinator, "alarm_wifi", INPUT) == {"type": "abort", "reason": "management_disabled"}
    assert flow._scope is None and flow._timer is None


@pytest.mark.parametrize("error", [MyVerisureServiceBlockedError("PRIVATE"), RuntimeError("PRIVATE"), asyncio.CancelledError()])
async def test_a_submitted_form_is_consumed_even_on_failure_or_cancellation(private_wifi, error):
    flow, clock, coordinator = private_wifi
    await flow.async_step(coordinator, "alarm_wifi", None)
    coordinator.async_manage_installation.side_effect = error
    if isinstance(error, asyncio.CancelledError):
        with pytest.raises(asyncio.CancelledError):
            await flow.async_step(coordinator, "alarm_wifi", INPUT)
    else:
        result = await flow.async_step(coordinator, "alarm_wifi", INPUT)
        assert result["reason"] == ("wifi_provider_blocked" if isinstance(error, MyVerisureServiceBlockedError) else "wifi_change_unconfirmed")
        assert "PRIVATE" not in repr(result)
    assert flow._scope is None and flow._timer is None
    clock.handles[0].cancel.assert_called_once()
    assert await flow.async_step(coordinator, "alarm_wifi", INPUT) == {"type": "abort", "reason": "wifi_form_expired"}
    coordinator.async_manage_installation.assert_awaited_once()


async def test_duplicate_submissions_cannot_share_the_same_lease(private_wifi):
    flow, clock, coordinator = private_wifi
    await flow.async_step(coordinator, "alarm_wifi", None)
    entered, release = asyncio.Event(), asyncio.Event()

    async def execute(*args, **kwargs):
        entered.set()
        await release.wait()
        return {"confirmed": True}

    coordinator.async_manage_installation.side_effect = execute
    first = asyncio.create_task(flow.async_step(coordinator, "alarm_wifi", INPUT))
    try:
        await asyncio.wait_for(entered.wait(), 5)
        assert await flow.async_step(coordinator, "alarm_wifi", INPUT) == {"type": "abort", "reason": "wifi_form_expired"}
        release.set()
        assert await first == {"type": "abort", "reason": "reconfigure_successful"}
        coordinator.async_manage_installation.assert_awaited_once()
        clock.handles[0].cancel.assert_called_once()
    finally:
        release.set()
        first.cancel()
        await asyncio.gather(first, return_exceptions=True)


@pytest.mark.parametrize("phase", ["login", "response"])
async def test_authentication_and_late_results_cannot_rebind_the_private_wifi_intent(hass, installation, enable_custom_integrations, phase):
    _, _, coordinator, client = installation
    form = await open_wifi(hass, installation)

    async def login():
        coordinator.get_session_hash.return_value = "replacement-session"
        return True

    async def response(*args):
        coordinator.get_session_hash.return_value = "replacement-session"
        return {"confirmed": True}

    if phase == "login":
        coordinator.async_login.side_effect = login
    else:
        client.execute.side_effect = response
    result = await hass.config_entries.flow.async_configure(form["flow_id"], INPUT)
    assert result == {"type": "abort", "flow_id": form["flow_id"], "handler": DOMAIN, "reason": "wifi_change_unconfirmed", "description_placeholders": None}
    assert client.execute.await_count == (0 if phase == "login" else 1)


async def test_unscoped_private_wifi_write_is_denied_at_the_coordinator_boundary(hass, installation):
    _, _, coordinator, client = installation
    with pytest.raises(ManagementError):
        await coordinator.async_manage_installation(A.SET_WIFI_CONFIGURATION, frozenset(), {"network": WifiNetwork(INPUT["wifi_ssid"], INPUT["wifi_passphrase"])})
    client.execute.assert_not_awaited()


@pytest.mark.parametrize("first_confirmed", [True, False, "exception"])
async def test_an_older_independent_wifi_form_cannot_overwrite_a_later_attempt(hass, installation, enable_custom_integrations, first_confirmed):
    entry, _, _, client = installation
    first = await open_wifi(hass, installation)
    second_menu = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "reconfigure", "entry_id": entry.entry_id})
    assert second_menu["type"] == "menu"
    second = await hass.config_entries.flow.async_configure(second_menu["flow_id"], {"next_step_id": "alarm_wifi"})
    client.execute.return_value = {"confirmed": first_confirmed is True}
    if first_confirmed == "exception": client.execute.side_effect = ManagementError("PRIVATE")
    result = await hass.config_entries.flow.async_configure(first["flow_id"], INPUT)
    assert result["reason"] == ("reconfigure_successful" if first_confirmed is True else "wifi_change_unconfirmed")
    client.execute.return_value = {"confirmed": True}
    client.execute.side_effect = None
    stale = await hass.config_entries.flow.async_configure(second["flow_id"], {**INPUT, "wifi_ssid": "Other synthetic network"})
    assert stale["reason"] == "wifi_form_expired"
    client.execute.assert_awaited_once()


async def test_unrelated_device_changes_do_not_invalidate_the_wifi_resource_lease(hass, installation, enable_custom_integrations, admin):
    _, device_id, coordinator, client = installation
    form = await open_wifi(hass, installation)
    client.execute.return_value = {"alias": "Other"}
    await hass.services.async_call(DOMAIN, A.RENAME_DEVICE.value, {"device_id": device_id, "alias": "Other"}, context=admin, blocking=True)
    assert coordinator.wifi_form_generation() == 0
    client.execute.return_value = {"confirmed": True}
    result = await hass.config_entries.flow.async_configure(form["flow_id"], INPUT)
    assert result["reason"] == "reconfigure_successful" and coordinator.wifi_form_generation() == 1
    assert client.execute.await_count == 2


@pytest.mark.parametrize("mode", ["read", "change", "cancel", "session"])
async def test_real_private_wifi_rest_transport_uses_no_public_credentials_or_automatic_reads(hass, hass_client, installation, enable_custom_integrations, mode, caplog):
    entry, _, coordinator, client = installation
    coordinator.data["detailed_installation"]["installation"]["services"].append({"id_service": "509", "active": True, "visible": True})
    client.execute.return_value = {"ssid": "Synthetic [network]"} if mode == "read" else {"confirmed": True}
    assert await async_setup_component(hass, "http", {})
    assert config_entry_api.async_setup(hass)
    http = await hass_client()
    base = "/api/config/config_entries/flow"
    response = await http.post(base, json={"handler": DOMAIN, "entry_id": entry.entry_id})
    assert response.status == 200
    menu = await response.json()
    assert menu["menu_options"] == ["wifi_status", "alarm_wifi", "visits"]
    client.execute.assert_not_awaited()
    selected = management_catalog(hass, entry.entry_id)["selected"]
    assert selected["private_actions"] == ["set_wifi_configuration", "visits"]
    resource = base + "/" + menu["flow_id"]
    response = await http.post(resource, json={"next_step_id": "wifi_status" if mode == "read" else "alarm_wifi"})
    assert response.status == 200
    form = await response.json()
    if mode == "read":
        assert form["data_schema"] == [] and form["description_placeholders"]["ssid"] == r"Synthetic \[network\]"
        assert client.execute.await_args.args[0] is A.GET_WIFI_CONFIGURATION
        assert (await http.delete(resource)).status == 200
    elif mode == "cancel":
        client.execute.assert_not_awaited()
        assert (await http.delete(resource)).status == 200
    else:
        field = next(item for item in form["data_schema"] if item["name"] == "wifi_passphrase")
        assert field["selector"]["text"]["type"] == "password"
        client.execute.assert_not_awaited()
        if mode == "session":
            coordinator.get_session_hash.return_value = "replacement-session"
        response = await http.post(resource, json=INPUT)
        assert response.status == 200
        final = await response.json()
        assert final["reason"] == ("wifi_form_expired" if mode == "session" else "reconfigure_successful")
        assert INPUT["wifi_ssid"] not in repr(final) and INPUT["wifi_passphrase"] not in repr(final)
    assert not hass.config_entries.flow.async_progress()
    assert client.execute.await_count == (0 if mode in {"cancel", "session"} else 1)
    public = repr(management_catalog(hass, entry.entry_id)) + repr(hass.states.async_all()) + repr(entry.data) + repr(entry.options)
    assert all(value not in public + caplog.text for value in (INPUT["wifi_ssid"], INPUT["wifi_passphrase"], "Synthetic [network]"))


async def test_native_installation_link_updates_without_changing_identity_or_user_customizations(hass, installation):
    entry, _, coordinator, client = installation
    registry = dr.async_get(hass)
    original = registry.async_get_device_by_identifier((DOMAIN, entry.entry_id), entry.entry_id)
    area = ar.async_get(hass).async_create("Synthetic area")
    registry.async_update_device(original.id, name_by_user="Local installation", area_id=area.id,
                                 configuration_url="https://github.com/efraespada/my_verisure")
    await async_setup_device(hass, entry)
    updated = registry.async_get_device_by_identifier((DOMAIN, entry.entry_id), entry.entry_id)
    expected = f"homeassistant://my-verisure?config_entry_id={entry.entry_id}"
    assert updated.id == original.id and updated.name_by_user == "Local installation" and updated.area_id == area.id
    assert updated.configuration_url == get_device_info(entry)["configuration_url"] == expected
    client.execute.assert_not_awaited()
    coordinator.async_login.assert_not_awaited()


@pytest.mark.parametrize("revocation", ["disabled", "stale", "closing", "unloaded", "runtime", "entry_scope", "foreign_domain", "installation_scope", "snapshot_scope", "owner", "caps", "panel", "service"])
async def test_private_wifi_cached_context_requires_the_current_owned_entry_without_provider_access(hass, installation, revocation):
    entry, _, coordinator, client = installation
    coordinator.data["detailed_installation"]["installation"]["services"].append({"id_service": "509", "active": True, "visible": True})
    assert coordinator.wifi_form_context().installation_id == "test"
    detail = coordinator.data["detailed_installation"]["installation"]
    if revocation == "disabled":
        hass.config_entries.async_update_entry(entry, options={"management_enabled": False})
    elif revocation == "stale": coordinator.last_update_success = False
    elif revocation == "closing": coordinator._closing = True
    elif revocation == "unloaded": entry._async_set_state(hass, ConfigEntryState.NOT_LOADED, None)
    elif revocation == "runtime": entry.runtime_data = None
    elif revocation in {"entry_scope", "foreign_domain"}:
        other = MockConfigEntry(domain="foreign" if revocation == "foreign_domain" else DOMAIN, state=ConfigEntryState.LOADED,
                                data={"installation_id": "other" if revocation == "entry_scope" else "test"}, options={"management_enabled": True})
        other.runtime_data = coordinator
        coordinator.config_entry = other
    elif revocation == "installation_scope": coordinator.installation_id = "other"
    elif revocation == "snapshot_scope": detail["numinst"] = "other"
    elif revocation == "owner": detail["role"] = "MEMBER"
    elif revocation == "caps": detail["capabilities"] = None
    elif revocation == "panel": detail["panel"] = "UNKNOWN"
    else: detail["services"][-1]["active"] = False
    with pytest.raises(ManagementError): coordinator.wifi_form_context()
    client.execute.assert_not_awaited()
    coordinator.async_login.assert_not_awaited()


async def test_private_wifi_read_is_explicit_bounded_and_not_a_public_observation(private_wifi):
    flow, clock, coordinator = private_wifi
    coordinator.async_manage_installation.return_value = {"ssid": "Synthetic network"}
    result = await flow.async_read(coordinator, None)
    assert result["type"] == "form" and result["step_id"] == "wifi_status"
    assert result["description_placeholders"] == {"ssid": "Synthetic network"}
    assert not result["data_schema"].schema
    assert coordinator.async_manage_installation.await_args.args == (A.GET_WIFI_CONFIGURATION, frozenset(), {})
    assert "Synthetic network" not in repr(vars(flow))
    assert await flow.async_read(coordinator, {}) == {"type": "abort", "reason": "wifi_read_closed"}
    assert clock.handles[0].cancel.call_count == 1


async def test_native_markdown_does_not_interpret_network_names_as_links(private_wifi):
    flow, _, coordinator = private_wifi
    coordinator.async_manage_installation.return_value = {"ssid": "[test](https://bad.test)"}
    result = await flow.async_read(coordinator, None)
    assert result["description_placeholders"]["ssid"] == r"\[test\]\(https://bad\.test\)"
    flow.close()


def test_entry_callbacks_leave_loaded_forms_open_and_coalesce_unload_notifications(private_wifi):
    flow, _, coordinator = private_wifi
    loop = flow._hass.loop
    handle = SimpleNamespace(cancel=Mock())
    loop.call_soon = Mock(return_value=handle)
    unsubscribe, expired = Mock(), Mock()
    entry = SimpleNamespace(state=ConfigEntryState.LOADED, async_on_state_change=Mock(return_value=unsubscribe))
    watched = WifiConfigFlow(flow._hass, flow._show_form, flow._abort, expired, entry)
    changed = entry.async_on_state_change.call_args.args[0]
    changed()
    loop.call_soon.assert_not_called()
    entry.state = ConfigEntryState.UNLOAD_IN_PROGRESS
    changed(); changed()
    loop.call_soon.assert_called_once()
    watched.close()
    unsubscribe.assert_called_once(); handle.cancel.assert_called_once()
    expired.assert_not_called()


@pytest.mark.parametrize("result", [None, {}, {"ssid": None}, {"ssid": ""}, {"ssid": "x" * 33}, {"ssid": "line\nbreak"}, {"ssid": "test", "password": "PRIVATE"}])
async def test_private_wifi_read_rejects_missing_or_unexpected_network_data(private_wifi, result):
    flow, _, coordinator = private_wifi
    coordinator.async_manage_installation.return_value = result
    response = await flow.async_read(coordinator, None)
    assert response == {"type": "abort", "reason": "wifi_read_unconfirmed"}
    assert "PRIVATE" not in repr(response)


async def test_expired_or_replaced_read_scope_cannot_publish_ssid(private_wifi):
    flow, clock, coordinator = private_wifi

    async def read(*args):
        clock.now = 300
        return {"ssid": "PRIVATE_NETWORK"}

    coordinator.async_manage_installation.side_effect = read
    result = await flow.async_read(coordinator, None)
    assert result == {"type": "abort", "reason": "wifi_form_expired"}
    assert "PRIVATE_NETWORK" not in repr(result)


@pytest.mark.parametrize("error", [MyVerisureServiceBlockedError("PRIVATE"), RuntimeError("PRIVATE"), asyncio.CancelledError()])
async def test_read_errors_and_cancellation_end_the_private_scope(private_wifi, error):
    flow, _, coordinator = private_wifi
    coordinator.async_manage_installation.side_effect = error
    if isinstance(error, asyncio.CancelledError):
        with pytest.raises(asyncio.CancelledError):
            await flow.async_read(coordinator, None)
    else:
        result = await flow.async_read(coordinator, None)
        assert result["reason"] == ("wifi_provider_blocked" if isinstance(error, MyVerisureServiceBlockedError) else "wifi_read_unconfirmed")
    assert flow._ended and flow._scope is None and flow._timer is None
    assert (await flow.async_read(coordinator, None))["reason"] == "wifi_form_expired"


async def test_read_cannot_repeat_or_publish_after_local_close(private_wifi):
    flow, _, coordinator = private_wifi

    async def read(*args):
        flow.close()
        return {"ssid": "PRIVATE_NETWORK"}

    coordinator.async_manage_installation.side_effect = read
    assert (await flow.async_read(coordinator, None))["reason"] == "wifi_form_expired"


async def test_read_observation_is_single_use_without_a_provider_requery(private_wifi):
    flow, _, coordinator = private_wifi
    coordinator.async_manage_installation.return_value = {"ssid": "Synthetic network"}
    await flow.async_read(coordinator, None)
    assert (await flow.async_read(coordinator, None))["reason"] == "wifi_form_expired"
    coordinator.async_manage_installation.assert_awaited_once()


async def test_native_private_read_clears_its_flow_on_expiry_and_never_populates_public_state(hass, installation, enable_custom_integrations):
    entry, _, coordinator, client = installation
    opened = await open_wifi(hass, installation)
    hass.config_entries.flow.async_abort(opened["flow_id"])
    client.execute.reset_mock()
    client.execute.return_value = {"ssid": "Synthetic network"}
    menu = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "reconfigure", "entry_id": entry.entry_id})
    assert menu["menu_options"] == ["wifi_status", "alarm_wifi", "visits"]
    client.execute.assert_not_awaited()
    result = await hass.config_entries.flow.async_configure(menu["flow_id"], {"next_step_id": "wifi_status"})
    assert result["description_placeholders"] == {"ssid": "Synthetic network"}
    assert not result["data_schema"].schema
    native = hass.config_entries.flow._progress[result["flow_id"]]
    timer = native._wifi_flow._timer
    native._wifi_flow._expire()
    assert not hass.config_entries.flow.async_progress()
    assert timer.cancelled() and native._wifi_flow._entry_unsubscribe is None
    native._expire_wifi_flow()
    assert "Synthetic network" not in repr(coordinator.data) + repr(entry.data) + repr(entry.options) + repr(hass.states.async_all())
    client.execute.assert_awaited_once()


@pytest.mark.parametrize("cancel_first", [False, True])
async def test_entry_unload_closes_only_its_form_without_skipping_other_state_listeners(hass, installation, enable_custom_integrations, cancel_first):
    entry, _, _, _ = installation
    form = await open_wifi(hass, installation)
    native = hass.config_entries.flow._progress[form["flow_id"]]
    listener = Mock()
    unsubscribe = entry.async_on_state_change(listener)
    entry._async_set_state(hass, ConfigEntryState.UNLOAD_IN_PROGRESS, None)
    if cancel_first:
        hass.config_entries.flow.async_abort(form["flow_id"])
    await hass.async_block_till_done()
    assert not hass.config_entries.flow.async_progress()
    assert native._wifi_flow._timer is None and native._wifi_flow._entry_unsubscribe is None and native._wifi_flow._close_handle is None
    listener.assert_called_once()
    unsubscribe()
