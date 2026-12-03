"""Exercise the shared focused key timeline through real HA registry and WebSocket."""

# flake8: noqa: F811
import json
import re
from unittest.mock import Mock

import pytest
from homeassistant.core import Context
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr
from homeassistant.setup import async_setup_component

from custom_components.my_verisure.core.api import management_client
from custom_components.my_verisure.core.api.management_client import ManagementClient
from custom_components.my_verisure.core.tests.unit.test_key_activity import event, tracked
from custom_components.my_verisure.core.tests.unit.test_protected_key_activation import denial
from custom_components.my_verisure.keyring import async_discover_key_controls
from custom_components.my_verisure.management_websocket import async_setup_management_catalog, management_catalog
from .test_keyring import request
from .test_management_services import installation  # noqa:F401


@pytest.fixture
async def activity(hass, installation, enable_custom_integrations, monkeypatch):
    entry, _, coordinator, _ = installation
    stored = coordinator.data["detailed_installation"]["installation"]
    for service in ("40", "506"):
        stored["services"].append({"id_service": service, "active": True, "visible": True})
    session = Mock(hash_token="session", get_current_session_data=Mock(return_value={"user": "fixture-owner"}))
    client = ManagementClient(session)
    coordinator.composition_root.get.return_value = client
    records = [tracked(), tracked(lix="different-slot", alias="No tracking", controlled=False)]
    behavior = {"challenge": False}
    calls = []

    async def execute(query, variables, headers):
        name = re.match(r"query (\w+)\(", query)
        assert name and "Security" not in headers
        root = name[1]
        calls.append((root, variables))
        if root == "xSKeys":
            value = {"keysList": [row.copy() for row in records]}
            if behavior.get("revoke"):
                behavior["revoke"]()
        else:
            assert root == "xSActV2" and all(field in query for field in ("$alias", "$lix", "keyname"))
            assert all(field not in query for field in ("myVerisureUser", "tagId", "mediaPlatform"))
            if behavior["challenge"]:
                result = denial()
                result["data"] = {root: None}
                result["errors"][0]["path"] = [root]
                return result
            row = event(alias="Read from this key")
            value = {"reg": [row] + [event(keyname="unrelated")] * 29 if not variables["offset"] else [row]}
        return {"data": {root: value}}

    monkeypatch.setattr(management_client, "_POLL_SECONDS", 0)
    monkeypatch.setattr(client, "_execute_query_direct", execute)
    assert await async_setup_component(hass, "websocket_api", {})
    async_setup_management_catalog(hass)
    return entry, coordinator, records, behavior, calls


async def select(client, entry):
    result = (await request(client, "read", config_entry_id=entry.entry_id))["result"]["items"]
    first, other = result
    assert first["can_read_activity"] and not other["can_read_activity"]
    return first["device_id"], other["device_id"]


async def read(client, entry, device_id, page=None):
    return await request(client, "activity", config_entry_id=entry.entry_id, device_id=device_id,
                         page={} if page is None else page)


async def test_native_button_and_panel_share_private_activity_and_bound_page(hass, hass_ws_client, hass_owner_user, hass_read_only_user, activity, monkeypatch):
    entry, _, _, _, calls = activity
    add = Mock()
    async_discover_key_controls(hass, entry, add)
    client = await hass_ws_client(hass)
    device, _ = await select(client, entry)
    await hass.async_block_till_done()
    button, = (item for item in add.call_args.args[0] if item.translation_key == "key_verisure_activity")
    button.hass = hass
    notification = Mock()
    monkeypatch.setattr("custom_components.my_verisure.keyring.async_create", notification)
    button.async_set_context(Context(user_id=hass_read_only_user.id))
    with pytest.raises(HomeAssistantError):
        await button.async_press()
    button.async_set_context(Context(user_id=hass_owner_user.id))
    await button.async_press()
    assert notification.call_args.kwargs["title"] == "Key activity in Verisure"
    assert f"key_device_id={device}" in notification.call_args.args[1] and "Invented" not in notification.call_args.args[1]
    assert len(calls) == 1
    view = management_catalog(hass, entry.entry_id)["selected"]
    assert "key_activity" in view["private_actions"] and len(view["key_activity_view"]) == 64
    page = (await read(client, entry, device))["result"]
    assert page["entry_id"] == entry.entry_id and page["device_id"] == device and page["scope"] == view["key_activity_view"]
    assert page["items"][0]["title"] == "Read from this key" and page["unattributed"] == 29
    assert all(value not in json.dumps(page) for value in ("synthetic-slot", "invented-signal", "unrelated"))
    continued = (await read(client, entry, device, page["next"]))["result"]
    assert continued["offset"] == 30 and continued["next"] is None
    assert [root for root, _ in calls] == ["xSKeys", "xSKeys", "xSActV2", "xSKeys", "xSActV2"]
    assert calls[-1][1]["offset"] == 30


async def test_admin_current_device_and_exact_schema_are_required(hass, hass_ws_client, hass_read_only_access_token, activity):
    entry, _, _, _, calls = activity
    client = await hass_ws_client(hass)
    viewer = await hass_ws_client(hass, access_token=hass_read_only_access_token)
    device, unsupported = await select(client, entry)
    assert (await read(viewer, entry, device))["error"]["code"] == "unauthorized"
    for target, page in [(unsupported, {}), ("0" * 32, {}), ({}, {}), (device, "private"), (device, {"alias": "private"})]:
        rejected = await read(client, entry, target, page)
        assert rejected["error"]["code"] == "key_activity_unavailable" and "private\"" not in json.dumps(rejected)
    assert len(calls) == 1


@pytest.mark.parametrize("transition", ["remove", "disable", "scope", "revoke"])
async def test_activity_rejects_lost_target_or_grant_after_inventory(hass, hass_ws_client, activity, transition):
    entry, coordinator, _, behavior, calls = activity
    client = await hass_ws_client(hass)
    first, _ = await select(client, entry)
    registry = dr.async_get(hass)
    if transition == "remove":
        behavior["revoke"] = lambda: registry.async_remove_device(first)
    elif transition == "disable":
        behavior["revoke"] = lambda: registry.async_update_child_device(first, disabled_by=dr.DeviceEntryDisabler.USER)
    elif transition == "scope":
        behavior["revoke"] = lambda: coordinator.get_session_hash.configure_mock(return_value="different-session")
    else:
        behavior["revoke"] = coordinator.data["detailed_installation"]["installation"]["services"].clear
    rejected = await read(client, entry, first)
    assert rejected["error"]["code"] == "key_activity_unavailable"
    assert [root for root, _ in calls] == ["xSKeys", "xSKeys"]


async def test_provider_verification_requires_intervention_instead_of_sending_sms(hass, hass_ws_client, activity):
    entry, _, _, behavior, calls = activity
    client = await hass_ws_client(hass)
    device, _ = await select(client, entry)
    behavior["challenge"] = True
    result = await read(client, entry, device)
    assert result["error"]["code"] == "key_activity_verification_required"
    assert [root for root, _ in calls] == ["xSKeys", "xSKeys", "xSActV2"]
