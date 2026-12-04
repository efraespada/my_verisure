"""Verify panel exceptions through the existing alarm poll and private HA surfaces."""

# flake8: noqa: F811

from dataclasses import replace
import time
from unittest.mock import Mock

import pytest
from homeassistant.core import Context
from homeassistant.exceptions import HomeAssistantError
from homeassistant.setup import async_setup_component

from custom_components.my_verisure.core.application.coordinator_snapshot import persistable_snapshot
from custom_components.my_verisure.core.application.models.alarm import ArmResult
from custom_components.my_verisure.core.application.panel_exceptions import PANEL_EXCEPTIONS_RECEIPT
from custom_components.my_verisure.core.const import CONF_MANAGEMENT_ENABLED, DOMAIN
from custom_components.my_verisure.integration import async_setup
from custom_components.my_verisure.management_websocket import management_catalog
from custom_components.my_verisure.panel_exceptions_entities import PanelExceptionsButton
from custom_components.my_verisure.private_installation_entities import async_discover_private_installation_link
from .test_panel_power_ha import admin, installation, power  # noqa:F401

_ALIAS = "Synthetic panel alert alias"
_SCOPE = "X-My-Verisure-Scope"


@pytest.fixture
async def local_panel(hass, power):
    assert await async_setup_component(hass, "http", {})
    assert await async_setup(hass, {})
    return power


def path(entry):
    return f"/api/my_verisure/panel_exceptions/{entry.entry_id}"


def scope_for(hass, entry):
    return management_catalog(hass, entry.entry_id)["selected"]["panel_exceptions_scope"]


@pytest.mark.parametrize("poll", ["_async_update_data", "_async_refresh_alarm_only", "async_refresh_current_alarm_state"])
async def test_local_read_preserves_alarm_poll_and_keeps_alias_private(
    hass, hass_client, admin, local_panel, poll, monkeypatch, caplog,
):
    entry, coordinator, _, client, _, calls, raw = local_panel
    notify = Mock()
    monkeypatch.setattr("custom_components.my_verisure.private_installation_entities.async_create", notify)
    hass.config.language = "es"
    buttons = []
    async_discover_private_installation_link(entry, buttons.extend, PanelExceptionsButton)
    [button] = buttons
    button.hass = hass
    button.async_set_context(admin)
    await button.async_press()
    assert button.available and not button.extra_state_attributes
    assert notify.call_args.kwargs["title"] == "Avisos del panel Verisure"
    assert notify.call_args.args[1].endswith("#panel-exceptions)") and not calls
    assert not hass.services.has_service(DOMAIN, "panel_exceptions")

    raw["exceptions"] = [{"status": "2", "alias": _ALIAS, "deviceType": "MG"}, None]
    before = time.time()
    await getattr(coordinator, poll)()
    scope = scope_for(hass, entry)
    http = await hass_client()
    response = await http.post(path(entry), headers={_SCOPE: scope})
    assert response.status == 200 and response.headers["Cache-Control"] == "no-store"
    result = await response.json()
    observed = result["reading"]["observed_at"]
    assert before <= observed <= time.time()
    assert result == {"entry_id": entry.entry_id, "scope": scope, "reading": {
        "state": "reported", "incomplete": True, "observed_at": observed, "expires_at": observed + 660,
        "alerts": [{"kind": "low_battery", "alias": _ALIAS, "device_type": "MG"}],
    }}
    assert len(calls) == 1 and not client._execute_check_alarm_direct.await_count
    assert coordinator.data["alarm_status"]["data"]["internal"]["total"]["status"] is False
    assert all(_ALIAS not in repr(value) for value in (coordinator.data, persistable_snapshot(coordinator.data),
        management_catalog(hass, entry.entry_id), button.extra_state_attributes, notify.call_args, caplog.text))


async def test_actor_and_current_installation_grant_required(hass, hass_client, hass_read_only_access_token,
                                                           hass_client_no_auth, admin, local_panel):
    entry, coordinator, _, _, service, calls, _ = local_panel
    current = {_SCOPE: scope_for(hass, entry)}
    http = await hass_client()
    limited = await hass_client(hass_read_only_access_token)
    anonymous = await hass_client_no_auth()
    url = path(entry)
    assert (await limited.post(url, headers=current)).status == 403
    assert (await anonymous.post(url, headers=current)).status == 401
    assert (await http.get(url, headers=current)).status == 405
    assert (await http.post(url, headers={_SCOPE: "0" * 64})).status == 404
    assert (await http.post("/api/my_verisure/panel_exceptions/unrelated", headers=current)).status == 404
    assert (await http.post(url + "?numinst=other", headers=current)).status == 400
    assert (await http.post(url, headers=current, json={"numinst": "other"})).status == 400
    assert (await http.post(url)).status == 400
    button = PanelExceptionsButton(coordinator, entry)
    button.hass = hass
    button.async_set_context(Context(user_id=admin.user_id, parent_id="automated"))
    with pytest.raises(HomeAssistantError):
        await button.async_press()

    button.async_set_context(admin)
    service["active"] = False
    response = await http.post(url, headers=current)
    assert not button.available and response.status == 404 and response.headers["Cache-Control"] == "no-store"
    with pytest.raises(HomeAssistantError):
        await button.async_press()
    assert not calls


async def test_reported_empty_unknown_stale_and_session_change_remain_distinct(hass, hass_client, local_panel):
    entry, coordinator, session, _, _, calls, raw = local_panel
    http = await hass_client()

    async def read(scope):
        response = await http.post(path(entry), headers={_SCOPE: scope})
        assert response.status == 200
        return (await response.json())["reading"]

    binding = scope_for(hass, entry)
    assert await read(binding) == {"state": "unknown"}
    raw["exceptions"] = []
    await coordinator._async_refresh_alarm_only()
    receipt = coordinator.data[PANEL_EXCEPTIONS_RECEIPT]
    await coordinator._async_apply_command_state(ArmResult(True, "synthetic", confirmed_state="D"))
    assert coordinator.data[PANEL_EXCEPTIONS_RECEIPT] is receipt
    result = await read(binding)
    assert result["state"] == "reported" and result["alerts"] == [] and result["incomplete"] is False
    coordinator.data[PANEL_EXCEPTIONS_RECEIPT] = replace(
        receipt, sample=receipt.sample._replace(observed_at=time.time() - 661),
    )
    assert await read(binding) == {"state": "stale"}
    coordinator.get_session_hash.return_value = session.hash_token = "new-session"
    assert (await http.post(path(entry), headers={_SCOPE: binding})).status == 404
    binding = scope_for(hass, entry)
    assert await read(binding) == {"state": "unknown"}
    raw["exceptions"] = None
    await coordinator._async_refresh_alarm_only()
    assert await read(binding) == {"state": "unknown"} and len(calls) == 2
    hass.config_entries.async_update_entry(entry, options={CONF_MANAGEMENT_ENABLED: False})
    await coordinator._async_refresh_alarm_only()
    assert scope_for(hass, entry) is None and PANEL_EXCEPTIONS_RECEIPT not in coordinator.data
