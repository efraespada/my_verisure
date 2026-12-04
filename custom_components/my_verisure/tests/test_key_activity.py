"""Exercise the shared focused key timeline through real HA registry and HTTP."""

# flake8: noqa: F811
import json
import logging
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
from custom_components.my_verisure.keyring_read import KeyActivityRead
from custom_components.my_verisure.management_websocket import async_setup_management_catalog, management_catalog
from .test_keyring import keyring_snapshot, request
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
    hass.http.register_view(KeyActivityRead(hass))
    return entry, coordinator, records, behavior, calls


async def select(entry):
    result = (await keyring_snapshot(entry))["items"]
    first, other = result
    assert first["can_read_activity"] and not other["can_read_activity"]
    return first["device_id"], other["device_id"]


async def read(client, entry, device_id, page=None, scope=None):
    return await client.post(f"/api/my_verisure/key_activity/{entry.entry_id}/{device_id}",
                             headers={"X-My-Verisure-Scope": scope or entry.runtime_data.key_activity_view()},
                             json={} if page is None else page)


async def test_native_button_and_panel_share_private_activity_and_bound_page(hass, hass_ws_client, hass_client, hass_owner_user, hass_read_only_user, activity, monkeypatch, caplog):
    entry, _, _, _, calls = activity
    add = Mock()
    async_discover_key_controls(hass, entry, add)
    client = await hass_client()
    device, _ = await select(entry)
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
    caplog.set_level(logging.DEBUG, "homeassistant.components.websocket_api.http")
    websocket = await hass_ws_client(hass)
    obsolete = await request(websocket, "activity", config_entry_id=entry.entry_id, device_id=device, page={})
    assert obsolete["error"]["code"] == "unknown_command" and len(calls) == 1
    response = await read(client, entry, device)
    assert response.status == 200 and response.headers["Cache-Control"] == "no-store"
    page = await response.json()
    assert page["entry_id"] == entry.entry_id and page["device_id"] == device and page["scope"] == view["key_activity_view"]
    assert page["items"][0]["title"] == "Read from this key" and page["unattributed"] == 29
    assert all(value not in json.dumps(page) for value in ("synthetic-slot", "invented-signal", "unrelated"))
    assert page["alias"] not in caplog.text and "Read from this key" not in caplog.text
    continued = await (await read(client, entry, device, page["next"])).json()
    assert continued["offset"] == 30 and continued["next"] is None
    assert [root for root, _ in calls] == ["xSKeys", "xSKeys", "xSActV2", "xSKeys", "xSActV2"]
    assert calls[-1][1]["offset"] == 30


async def test_admin_current_device_and_exact_schema_are_required(hass_client, hass_read_only_access_token, activity):
    entry, _, _, _, calls = activity
    client = await hass_client()
    viewer = await hass_client(hass_read_only_access_token)
    device, unsupported = await select(entry)
    assert (await read(viewer, entry, device)).status == 403
    assert (await read(client, entry, device, scope="a" * 64)).status == 404
    for target, page, status in [(unsupported, {}, 404), ("0" * 32, {}, 404), (device, "private", 400), (device, {"alias": "private"}, 400)]:
        rejected = await read(client, entry, target, page)
        assert rejected.status == status and "private" not in await rejected.text()
    assert len(calls) == 1


@pytest.mark.parametrize("transition", ["remove", "disable", "scope", "revoke"])
async def test_activity_rejects_lost_target_or_grant_after_inventory(hass, hass_client, activity, transition):
    entry, coordinator, _, behavior, calls = activity
    client = await hass_client()
    first, _ = await select(entry)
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
    assert rejected.status == 404
    assert [root for root, _ in calls] == ["xSKeys", "xSKeys"]


async def test_provider_verification_requires_intervention_instead_of_sending_sms(hass_client, activity):
    entry, _, _, behavior, calls = activity
    client = await hass_client()
    device, _ = await select(entry)
    behavior["challenge"] = True
    result = await read(client, entry, device)
    assert result.status == 409 and result.headers["Cache-Control"] == "no-store"
    assert [root for root, _ in calls] == ["xSKeys", "xSKeys", "xSActV2"]
