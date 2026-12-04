"""Real HA device registry, administrator WebSocket and private REST alias flow."""

# flake8: noqa: F811
import logging
from unittest.mock import Mock

import pytest
from homeassistant.components.config import config_entries as config_entry_api
from homeassistant.core import Context, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr
from homeassistant.setup import async_setup_component

from custom_components.my_verisure.core.api.access_keys import keyring_inventory
from custom_components.my_verisure.core.application.key_rename import KeyRenameChallenge, KeyRenameIntent, KeyRenameVerificationRequired
from custom_components.my_verisure.core.application.management import ManagementAction, ManagementError
from custom_components.my_verisure.core.const import DOMAIN
from custom_components.my_verisure.core.tests.unit.test_keyring_projection import key
from custom_components.my_verisure.keyring import async_discover_key_controls, async_key_rename_options, async_sync_keyring, key_device_identity
from custom_components.my_verisure.keyring_read import KeyringRead
from custom_components.my_verisure.management_websocket import async_setup_management_catalog
from custom_components.my_verisure.tests.test_management_services import installation  # noqa:F401


async def request(client, action, **data):
    await client.send_json_auto_id({"type": f"my_verisure/keyring/{action}", **data})
    return await client.receive_json()


def keyring_path(entry_id):
    return f"/api/my_verisure/keyring/{entry_id}"


async def keyring_snapshot(entry):
    """Set up identified child devices for tests of downstream actions."""
    return await async_sync_keyring(entry.runtime_data, lambda: None)


@pytest.fixture
async def keyring(hass, installation):
    entry, _, coordinator, client = installation
    coordinator.data["detailed_installation"]["installation"]["services"].append({
        "id_service": "40", "active": True, "visible": True,
    })
    records = [key(), key(lix="second-slot", activate=False, alias=None)]

    async def execute(action, context, device, values):
        assert action is ManagementAction.LIST_KEYRING
        assert context.installation_id == "test" and device is None and not values
        return {"items": [row.view() for row in keyring_inventory(context.installation_id, records)]}

    client.execute.side_effect = execute
    assert await async_setup_component(hass, "websocket_api", {})
    async_setup_management_catalog(hass)
    hass.http.register_view(KeyringRead(hass))
    return entry, coordinator, client, records


async def test_keyring_alias_is_absent_from_ha_websocket_debug(hass, hass_ws_client, hass_client, keyring, caplog):
    entry, _, provider, records = keyring
    private_alias = records[0]["alias"]
    with caplog.at_level(logging.DEBUG, "homeassistant.components.websocket_api.http"):
        client = await hass_ws_client(hass)
        obsolete = await request(client, "read", config_entry_id=entry.entry_id)
        provider.execute.assert_not_awaited()
        http = await hass_client()
        response = await http.post(keyring_path(entry.entry_id))
        result = await response.json()
    assert obsolete["error"]["code"] == "unknown_command"
    assert response.status == 200 and response.headers["Cache-Control"] == "no-store"
    assert result["items"][0]["alias"] == private_alias
    assert private_alias not in caplog.text
    assert provider.execute.await_count == 1


async def test_keyring_registry_is_stable_across_aliases_order_and_local_name(hass, keyring, monkeypatch):
    entry, coordinator, provider, records = keyring
    registry = dr.async_get(hass)
    add = Mock()
    async_discover_key_controls(hass, entry, add)
    add.assert_not_called()
    first = await keyring_snapshot(entry)
    await hass.async_block_till_done()
    assert provider.execute.await_count == 1 and coordinator.async_login.await_count == 1
    rows = first["items"]
    assert [row["can_rename"] for row in rows] == [True, False]
    children = list(dr.async_entries_for_parent_device(registry, first["keyring_id"]))
    assert {child.id for child in children} == {row["device_id"] for row in rows}
    assert "Invented old label" not in repr(children) and "synthetic-slot" not in repr(children)
    native_name_buttons = add.call_args.args[0]
    assert [button._device_id for button in native_name_buttons] == [rows[0]["device_id"]]
    name_button = native_name_buttons[0]
    name_button.hass = hass
    native_states = []

    @callback
    def write_state():
        native_states.append(name_button.available)

    monkeypatch.setattr(name_button, "async_write_ha_state", write_state)
    await name_button.async_added_to_hass()
    assert name_button.available
    first_id = rows[0]["device_id"]
    registry.async_update_child_device(first_id, name_by_user="Local custom name")
    assert provider.execute.await_count == 1
    records[0]["alias"] = "New provider label"
    records.reverse()
    latest = await keyring_snapshot(entry)
    assert latest["items"][1]["device_id"] == first_id
    assert latest["items"][1]["alias"] == "New provider label"
    assert registry.async_get(first_id).name_by_user == "Local custom name"
    add.assert_called_once()
    records[1]["activate"] = False
    latest = await keyring_snapshot(entry)
    assert not latest["items"][1]["can_rename"] and not name_button.available
    assert native_states == [True, False]


@pytest.mark.parametrize("loss", ["expiry", "session"])
async def test_stale_native_or_panel_rename_requires_another_roster(hass, hass_ws_client, keyring, monkeypatch, loss):
    entry, coordinator, provider, _ = keyring
    add = Mock()
    async_discover_key_controls(hass, entry, add)
    client = await hass_ws_client(hass)
    inventory = await keyring_snapshot(entry)
    device_id = inventory["items"][0]["device_id"]
    await hass.async_block_till_done()
    button = add.call_args.args[0][0]
    button.hass = hass
    assert button.available
    if loss == "expiry":
        binding, _, devices = coordinator._key_edit_devices
        monkeypatch.setattr(coordinator, "_key_edit_devices", (binding, 0, devices))
    else:
        coordinator.get_session_hash.return_value = "another-session"
    assert not button.available
    denied = await request(client, "rename", config_entry_id=entry.entry_id, device_id=device_id)
    assert denied["error"]["code"] == "keyring_unavailable"
    assert provider.execute.await_count == 1
    refreshed = await keyring_snapshot(entry)
    assert refreshed["items"][0]["can_rename"] and button.available
    assert provider.execute.await_count == 2


@pytest.mark.parametrize("language, title", [("en", "Name in Verisure"), ("es", "Nombre en Verisure")])
async def test_card_button_creates_only_local_navigation_for_admin(hass, keyring, hass_owner_user, hass_read_only_user, monkeypatch, language, title):
    entry, _, provider, _ = keyring
    add = Mock()
    async_discover_key_controls(hass, entry, add)
    result = await keyring_snapshot(entry)
    await hass.async_block_till_done()
    button = add.call_args.args[0][0]
    button.hass = hass
    hass.config.language = language
    notice = Mock()
    monkeypatch.setattr("custom_components.my_verisure.keyring.async_create", notice)
    with pytest.raises(HomeAssistantError):
        await button.async_press()
    button.async_set_context(Context(user_id=hass_read_only_user.id))
    with pytest.raises(HomeAssistantError):
        await button.async_press()
    button.async_set_context(Context(user_id=hass_owner_user.id))
    await button.async_press()
    path = notice.call_args.args[1]
    assert entry.entry_id in path and result["items"][0]["device_id"] in path
    assert "Invented" not in path and "synthetic" not in path
    assert notice.call_args.kwargs["title"] == title
    button.coordinator.last_update_success = False
    with pytest.raises(HomeAssistantError):
        await button.async_press()
    notice.assert_called_once()
    assert provider.execute.await_count == 1


async def test_device_rename_opens_single_fresh_choice_and_uses_existing_sms_flow(hass, hass_ws_client, hass_client, keyring, enable_custom_integrations):
    entry, coordinator, provider, records = keyring
    assert await async_setup_component(hass, "config", {})
    config_entry_api.async_setup(hass)
    client = await hass_ws_client(hass)
    initial = await keyring_snapshot(entry)
    first_id, second_id = (row["device_id"] for row in initial["items"])
    records[0]["alias"] = "Refreshed label"
    response = await request(client, "rename", config_entry_id=entry.entry_id, device_id=first_id)
    assert response["success"] and response["result"]["type"] == "form"
    http = await hass_client()
    url = "/api/config/config_entries/flow/" + response["result"]["flow_id"]
    form = await (await http.get(url)).json()
    assert form["step_id"] == "key_rename"
    expected_ref = keyring_inventory("test", records)[0].edit_ref
    choices = next(field["options"] for field in form["data_schema"] if field["name"] == "key_ref")
    assert choices == [[expected_ref, "Refreshed label"]]
    assert provider.execute.await_count == 2
    assert (await http.post(url, json={"key_ref": "foreign", "key_alias": "Example", "key_confirm": True})).status == 400
    assert provider.execute.await_count == 2

    original = provider.execute.side_effect
    async def execute(action, context, device, values):
        if action is ManagementAction.RENAME_KEY:
            assert values == {"key_ref": expected_ref, "alias": "Example"}
            intent = KeyRenameIntent("test", "SDVFAST", "a" * 64, expected_ref, "Example", "b" * 64)
            raise KeyRenameVerificationRequired(KeyRenameChallenge(intent, "synthetic-hash", ((1, "••••01"),)))
        if action is ManagementAction.SEND_KEY_RENAME_SMS:
            values["challenge"].start_send(values["phone"])
            values["challenge"].mark_sent()
            return {"sent": True}
        if action is ManagementAction.CONFIRM_KEY_RENAME:
            assert values["code"] == "012345"
            return {"alias": "Example", "changed": True}
        return await original(action, context, device, values)

    provider.execute.side_effect = execute
    form = await (await http.post(url, json={"key_ref": expected_ref, "key_alias": "Example", "key_confirm": True})).json()
    assert form["step_id"] == "key_rename_phone"
    phone = form["data_schema"][0]["options"][0][0]
    form = await (await http.post(url, json={"phone_id": phone})).json()
    assert form["step_id"] == "key_rename_verify"
    assert form["data_schema"][0]["selector"]["text"]["type"] == "password"
    form = await (await http.post(url, json={"otp_code": "012345"})).json()
    assert form["reason"] == "key_rename_successful"
    calls = provider.execute.await_count
    assert (await request(client, "rename", config_entry_id=entry.entry_id, device_id=second_id))["error"]["code"] == "keyring_unavailable"
    assert provider.execute.await_count == calls


async def test_foreign_device_non_admin_and_loss_of_provider_grant_fail_closed(hass, hass_ws_client, hass_client, hass_client_no_auth, hass_read_only_access_token, keyring):
    entry, coordinator, provider, _ = keyring
    endpoint = keyring_path(entry.entry_id)
    http = await hass_client()
    viewer = await hass_client(hass_read_only_access_token)
    unauthenticated = await hass_client_no_auth()
    assert (await unauthenticated.post(endpoint)).status == 401
    assert (await viewer.post(endpoint)).status == 403
    assert (await http.post(keyring_path("unregistered"))).status == 404
    assert (await http.post(endpoint, json={"provider_ref": "wrong"})).status == 400
    assert (await http.post(endpoint + "?unexpected=1")).status == 400
    client = await hass_ws_client(hass)
    for fields in ({"device_id": "f" * 32}, {"config_entry_id": "", "device_id": "f" * 32},
                   {"config_entry_id": entry.entry_id, "device_id": "f" * 32, "provider_ref": "wrong"}):
        response = await request(client, "rename", **fields)
        assert response["error"]["code"] == "keyring_unavailable"
    for bad in ("", "f" * 32, {}):
        response = await request(client, "rename", config_entry_id=entry.entry_id, device_id=bad)
        assert response["error"]["code"] == "keyring_unavailable"
        assert key_device_identity(hass, entry, bad) is None
    assert key_device_identity(hass, entry, "f" * 32) is None
    coordinator.data["detailed_installation"]["installation"]["services"] = []
    assert (await http.post(endpoint)).status == 404
    provider.execute.assert_not_awaited()


async def test_disabled_or_unidentified_devices_are_not_advertised(hass, keyring):
    entry, _, _, records = keyring
    records.append(key(lix="unconfirmed", workOrder=None))
    inventory = await keyring_snapshot(entry)
    assert inventory["items"][2]["device_id"] is None
    child_id = inventory["items"][0]["device_id"]
    registry = dr.async_get(hass)
    registry.async_update_child_device(child_id, disabled_by=dr.DeviceEntryDisabler.USER)
    fresh = await keyring_snapshot(entry)
    assert fresh["items"][0]["device_id"] is None and not fresh["items"][0]["can_rename"]
    assert key_device_identity(hass, entry, child_id) is None


async def test_partitioned_keyring_reads_once_without_legacy_alias_controls(hass, hass_ws_client, keyring):
    entry, coordinator, provider, records = keyring
    install = coordinator.data["detailed_installation"]["installation"]
    install["panel"] = "SDVECU"
    coordinator._async_ensure_installation_context.return_value = ("SDVECU", "permissions")
    records[0].update(lixCu="partitioned-cu", serialNumber="partitioned-key", user={"idUser": "synthetic-user"})
    records[1].update(lixCu="partitioned-cu-two", serialNumber="partitioned-key-two")
    add = Mock()
    async_discover_key_controls(hass, entry, add)
    client = await hass_ws_client(hass)
    inventory = await keyring_snapshot(entry)
    assert [row["active"] for row in inventory["items"]] == [True, False]
    assert all(row["device_id"] and not row["can_rename"] for row in inventory["items"])
    assert provider.execute.await_count == 1
    assert provider.execute.await_args.args[1].panel == "SDVECU"
    await hass.async_block_till_done()
    add.assert_not_called()
    device_id = inventory["items"][0]["device_id"]
    assert await async_key_rename_options(coordinator, device_id) == {}
    refused = await request(client, "rename", config_entry_id=entry.entry_id, device_id=device_id)
    assert refused["error"]["code"] == "keyring_unavailable"
    assert provider.execute.await_count == 1
    install["services"] = []
    with pytest.raises(ManagementError):
        await keyring_snapshot(entry)
    assert provider.execute.await_count == 1


@pytest.mark.parametrize("loss", ["removed", "ineligible"])
async def test_target_lost_while_reconciling_the_fresh_rename_roster(hass, keyring, loss):
    entry, coordinator, provider, records = keyring
    assert await async_key_rename_options(coordinator, "f" * 32) == {}
    provider.execute.assert_not_awaited()
    inventory = await keyring_snapshot(entry)
    child_id = inventory["items"][0]["device_id"]
    original = provider.execute.side_effect

    async def lose_target(*args):
        if loss == "ineligible":
            records[0]["activate"] = False
            return await original(*args)
        result = await original(*args)
        dr.async_get(hass).async_remove_device(child_id)
        return result

    provider.execute.side_effect = lose_target
    assert await async_key_rename_options(coordinator, child_id) == {}
    assert provider.execute.await_count == 2


@pytest.mark.parametrize("loss", ["provider_scope", "ha_session"])
async def test_scope_revocation_during_read_prevents_device_registration(hass, hass_client, keyring, monkeypatch, loss):
    entry, coordinator, provider, _ = keyring
    original = provider.execute.side_effect
    async def revoked(*args):
        result = await original(*args)
        if loss == "provider_scope":
            coordinator.last_update_success = False
        else:
            monkeypatch.setattr(hass.auth, "async_get_refresh_token", lambda _: None)
        return result
    provider.execute.side_effect = revoked
    client = await hass_client()
    response = await client.post(keyring_path(entry.entry_id))
    assert response.status == 404 and response.headers["Cache-Control"] == "no-store"
    assert dr.async_get(hass).async_get_device_by_identifier((DOMAIN, f"keyring:{entry.entry_id}"), entry.entry_id) is None


@pytest.mark.parametrize("loss", ["expiry", "session", "removed", "grant"])
async def test_device_form_cannot_submit_after_its_target_or_scope_is_lost(hass, hass_ws_client, keyring, enable_custom_integrations, loss):
    entry, coordinator, provider, records = keyring
    client = await hass_ws_client(hass)
    inventory = await keyring_snapshot(entry)
    device_id = inventory["items"][0]["device_id"]
    response = await request(client, "rename", config_entry_id=entry.entry_id, device_id=device_id)
    flow_id = response["result"]["flow_id"]
    handler = hass.config_entries.flow._progress[flow_id]
    if loss == "expiry":
        handler._key_device_deadline = hass.loop.time()
    elif loss == "session":
        coordinator.get_session_hash.return_value = "another-session"
    elif loss == "removed":
        dr.async_get(hass).async_remove_device(device_id)
    else:
        coordinator.data["detailed_installation"]["installation"]["services"] = []
    reference = keyring_inventory("test", records)[0].edit_ref
    result = await hass.config_entries.flow.async_configure(flow_id, {
        "key_ref": reference, "key_alias": "Example", "key_confirm": True,
    })
    assert result["reason"] == "key_rename_expired"
    assert provider.execute.await_count == 2
    assert handler._key_rename_options == {} and handler._key_device_session is None
