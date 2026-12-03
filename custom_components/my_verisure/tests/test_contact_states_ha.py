"""Verify Home Status through actual HA services, registry and paced transport.

Generated with ha-integration@aurora-smart-home v1.1.0
https://github.com/tonylofgren/aurora-smart-home
"""

# Imported shared pytest fixtures are intentionally shadowed by fixture arguments.
# flake8: noqa: F811

from copy import deepcopy
from unittest.mock import Mock

import pytest
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.device_registry import DeviceEntryDisabler

from custom_components.my_verisure.contact_entities import ContactReadButton, ContactStatusSensor, async_discover_contact_controls
from custom_components.my_verisure.core.api import management_client
from custom_components.my_verisure.core.api.management_client import ManagementClient
from custom_components.my_verisure.core.application.management import ManagementAction as A, ManagementError
from custom_components.my_verisure.core.tests.unit.test_inbox_read_state_client import challenge
from custom_components.my_verisure.management_websocket import management_catalog
from .test_management_services import _call, admin, installation  # noqa:F401

ROOT = "xSGetDSRDevicesInfo"


@pytest.fixture
async def contacts(installation, monkeypatch):
    entry, _, coordinator, _ = installation
    stored = coordinator.data["detailed_installation"]["installation"]
    stored["services"].append({"id_service": "531", "active": True, "visible": True})
    stored["devices"].extend([
        {"id": "test-magnetic", "id_service": "1", "type": "MR", "code": "08", "is_active": True, "name": "Invented contact"},
        {"id": "unrelated", "id_service": "1", "type": "YP", "code": "06", "is_active": True, "name": "Invented camera"},
    ])
    coordinator.async_update_listeners()
    session = Mock(hash_token="session", get_current_session_data=Mock(return_value={"user": "invented-owner"}))
    client = ManagementClient(session)
    coordinator.composition_root.get.return_value = client
    calls = []
    behavior = {"devices": [
        {"id": "provider-private-1", "zoneId": "MG06", "magneticState": {"value": "open", "timestamp": "reported"},
         "firmwareVersion": {"value": "ignored"}},
        {"id": "provider-private-2", "zoneId": "MR08", "magneticState": {"value": "closed", "timestamp": 0}},
        {"zoneId": "YP06", "magneticState": {"value": "closed", "timestamp": 1}},
    ]}

    async def execute(query, variables, headers):
        calls.append((query, variables, headers["panel"]))
        assert query == "query xSGetDSRDevicesInfo($numinst: String!) { xSGetDSRDevicesInfo(numinst: $numinst) { res devices { zoneId magneticState { value timestamp } } } }"
        assert headers["numinst"] == "test" and "Security" not in headers
        if behavior.get("challenge"):
            return challenge(ROOT)
        if callback := behavior.get("before_reply"):
            callback()
        return {"data": {ROOT: {"res": "OK", "devices": deepcopy(behavior["devices"])}}}

    monkeypatch.setattr(management_client, "_POLL_SECONDS", 0)
    monkeypatch.setattr(client, "_execute_query_direct", execute)
    try:
        yield entry, coordinator, client, calls, behavior
    finally:
        coordinator._contact_results().close()


def discover(hass, entry, factory):
    entities = []

    def add(new):
        for entity in new:
            entity.hass = hass
        entities.extend(new)

    async_discover_contact_controls(hass, entry, add, factory)
    return entities


async def test_device_cards_and_catalog_share_one_fresh_installation_read(hass, contacts, admin):
    entry, coordinator, _, calls, behavior = contacts
    contacts = discover(hass, entry, ContactStatusSensor)
    buttons = discover(hass, entry, ContactReadButton)
    assert len(contacts) == 2 and len(buttons) == 3
    assert len({entity.unique_id for entity in contacts + buttons}) == 5
    assert all(sensor.available and sensor.is_on is None for sensor in contacts)
    baseline = management_catalog(hass, entry.entry_id)["selected"]
    assert "get_contact_states" in baseline["actions"] and baseline["contact_states"]["state"] == "unknown"
    assert not calls
    detector = next(sensor for sensor in contacts if sensor._reference is not None
                    and (device := dr.async_get(hass).async_get_device_by_identifier(sensor._identifier, entry.entry_id)).model == "ShockSensor")
    other = next(sensor for sensor in contacts if sensor is not detector)
    button = next(item for item in buttons if item._reference == detector._reference)
    button.async_set_context(admin)
    await button.async_press()
    assert calls[0][1:] == ({"numinst": "test"}, "SDVFAST")
    assert len(calls) == 1
    assert detector.is_on is True and other.is_on is False
    assert detector.extra_state_attributes["provider_reported_at"] == "reported"
    assert other.extra_state_attributes["provider_reported_at"] == 0
    selected = management_catalog(hass, entry.entry_id)["selected"]
    view = selected["contact_states"]
    assert view["state"] == "confirmed" and view["observed_at"] == detector.extra_state_attributes["observed_at"]
    assert view["contacts"][other._reference] == {"open": False, "reported_at": 0}
    assert all(not word in repr(view) for word in ("MG06", "MR08", "provider-private", "firmwareVersion"))
    assert len(calls) == 1

    behavior["devices"].pop(0)
    result = await _call(hass, A.GET_CONTACT_STATES, {"config_entry_id": entry.entry_id}, admin, response=True)
    assert result["contacts"][detector._reference] == {"open": None, "reported_at": None}
    assert detector.is_on is None and other.is_on is False
    assert len(calls) == 2
    observation = coordinator._contact_results()
    observation._timer.cancel()
    observation._expire()
    assert other.is_on is None and other.extra_state_attributes["observation_state"] == "stale"
    assert len(calls) == 2


@pytest.mark.parametrize("change", ["role", "service", "session", "inventory", "unload"])
async def test_scope_revocation_during_query_never_publishes(hass, contacts, admin, change):
    entry, coordinator, _, calls, behavior = contacts

    def revoke():
        scope = coordinator.data["detailed_installation"]["installation"]
        if change == "role": scope["role"] = "MEMBER"
        if change == "service": scope["services"].pop()
        if change == "session": coordinator.get_session_hash.return_value = "other"
        if change == "inventory": scope["devices"][0]["code"] = "10"
        if change == "unload": coordinator._closing = True

    behavior["before_reply"] = revoke
    with pytest.raises(HomeAssistantError):
        await _call(hass, A.GET_CONTACT_STATES, {"config_entry_id": entry.entry_id}, admin, response=True)
    assert coordinator.management_contacts()["state"] == "unknown"
    assert len(calls) == 1


async def test_invalid_entitlement_empty_target_and_external_scope_never_query(hass, contacts, admin):
    entry, coordinator, client, calls, _ = contacts
    stored = coordinator.data["detailed_installation"]["installation"]
    service = stored["services"].pop()
    with pytest.raises(HomeAssistantError):
        await _call(hass, A.GET_CONTACT_STATES, {"config_entry_id": entry.entry_id}, admin, response=True)
    assert not discover(hass, entry, ContactReadButton)
    stored["services"].append(service)
    context, _ = coordinator._private_history_scope()  # Scope wrapper only returns granted history services.
    assert context is None
    context = coordinator._private_owner_context("fixture")
    for values in ({}, {"contact_scope": {}}, {"contact_scope": coordinator._contact_scope(), "page": 1}):
        with pytest.raises(ManagementError):
            await client.execute(A.GET_CONTACT_STATES, context, None, values)
    stored["devices"] = []
    with pytest.raises(HomeAssistantError):
        await _call(hass, A.GET_CONTACT_STATES, {"config_entry_id": entry.entry_id}, admin, response=True)
    assert not calls


async def test_automation_read_challenge_returns_intervention_without_sms(hass, contacts):
    entry, coordinator, _, calls, behavior = contacts
    behavior["challenge"] = True
    result = await _call(hass, A.GET_CONTACT_STATES, {"config_entry_id": entry.entry_id}, response=True)
    assert result["outcome"] == "intervention_required"
    assert coordinator.management_contacts()["state"] == "unconfirmed"
    assert len(calls) == 1
    button = next(item for item in discover(hass, entry, ContactReadButton) if item._reference is None)
    with pytest.raises(HomeAssistantError, match="Manual verification"):
        await button.async_press()
    assert len(calls) == 2


async def test_disabled_native_device_can_return_without_duplicate_controls(hass, contacts):
    entry, coordinator, _, calls, _ = contacts
    registry = dr.async_get(hass)
    detector = next(device for device in dr.async_entries_for_config_entry(registry, entry.entry_id) if device.model == "ShockSensor")
    registry.async_update_device(detector.id, disabled_by=DeviceEntryDisabler.USER)
    sensors, buttons = discover(hass, entry, ContactStatusSensor), discover(hass, entry, ContactReadButton)
    assert len(sensors) == 1 and len(buttons) == 2
    registry.async_update_device(detector.id, disabled_by=None)
    coordinator.async_update_listeners()
    coordinator.async_update_listeners()
    assert len(sensors) == 2 and len(buttons) == 3
    button = next(item for item in buttons if item._identifier in detector.identifiers)
    registry.async_update_device(detector.id, disabled_by=DeviceEntryDisabler.USER)
    assert not button.available
    with pytest.raises(HomeAssistantError, match="unavailable"):
        await button.async_press()
    assert not calls


async def test_local_listener_failure_does_not_change_completed_contact_read(hass, contacts, admin, monkeypatch, caplog):
    entry, coordinator, _, calls, _ = contacts
    observations = coordinator._contact_results()

    def broken_listener():
        raise RuntimeError("PRIVATE")

    monkeypatch.setattr(observations, "_notify", broken_listener)
    response = await _call(hass, A.GET_CONTACT_STATES, {"config_entry_id": entry.entry_id}, admin, response=True)
    assert len(response["contacts"]) == 2 and len(calls) == 1
    assert observations.view()["state"] == "confirmed"
    assert "Could not publish contact observations" in caplog.text and "PRIVATE" not in caplog.text
