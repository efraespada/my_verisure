"""Check the real HA services and registry with an invented inspection response."""

# Imported shared pytest fixtures are intentionally shadowed by fixture arguments.
# flake8: noqa: F811

from copy import deepcopy
from datetime import date
from unittest.mock import Mock

import pytest
from homeassistant.core import Context
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.device_registry import DeviceEntryDisabler

from custom_components.my_verisure.core.api import management_client
from custom_components.my_verisure.core.api.management_client import ManagementClient
from custom_components.my_verisure.core.application.management import ManagementAction, ManagementError
from custom_components.my_verisure.core.application.remote_revision import RemoteRevisionRead
from custom_components.my_verisure.core.const import DOMAIN
from custom_components.my_verisure.core.tests.unit.test_inbox_read_state_client import challenge
from custom_components.my_verisure.management_websocket import management_catalog
from custom_components.my_verisure.remote_revision_entities import (
    RemoteRevisionButton, RemoteRevisionSensor, async_discover_remote_revision,
)
from .test_management_services import _call, admin, installation  # noqa:F401

A = ManagementAction.GET_LAST_REMOTE_REVISION
ROOT = "xSGetLastRemoteRevision"


@pytest.fixture
async def remote_revision_fixture(installation, monkeypatch):
    entry, _, coordinator, _ = installation
    stored = coordinator.data["detailed_installation"]["installation"]
    stored["instIbs"] = "invented-installation-reference"
    stored["services"].extend({"id_service": code, "active": True, "visible": True} for code in ("97", "66"))
    session = Mock(hash_token="session", get_current_session_data=Mock(return_value={"user": "invented-owner"}))
    client = ManagementClient(session)
    coordinator.composition_root.get.return_value = client
    calls = []
    behavior = {"payload": {"res": "OK", "lastRemoteRevision": {"date": "2026-09-10", "report": "invented-private-report"}}}

    async def execute(query, variables, headers):
        calls.append((query, variables))
        assert query == "query xSGetLastRemoteRevision($numinst: String!, $instIBS: String!) { xSGetLastRemoteRevision(numinst: $numinst, instIBS: $instIBS) { res lastRemoteRevision { date } } }"
        assert "Security" not in headers
        if behavior.get("challenge"):
            return challenge(ROOT)
        if callback := behavior.get("before_reply"):
            callback()
        return {"data": {ROOT: deepcopy(behavior["payload"])}}

    monkeypatch.setattr(management_client, "_POLL_SECONDS", 0)
    monkeypatch.setattr(client, "_execute_query_direct", execute)
    try:
        yield entry, coordinator, client, stored, calls, behavior
    finally:
        coordinator._remote_revision_results().close()


def _discover(hass, entry, factory):
    entities = []

    def add(new):
        for entity in new:
            entity.hass = hass
        entities.extend(new)

    async_discover_remote_revision(hass, entry, add, factory)
    return entities


def test_preview_or_inactive_entries_do_not_discover_controls(hass):
    add = Mock()
    async_discover_remote_revision(hass, Mock(runtime_data=object()), add, RemoteRevisionButton)
    add.assert_not_called()


async def test_native_and_panel_show_same_date_and_receipt_after_one_read(hass, remote_revision_fixture, admin):
    entry, coordinator, _, _, calls, behavior = remote_revision_fixture
    [button] = _discover(hass, entry, RemoteRevisionButton)
    [sensor] = _discover(hass, entry, RemoteRevisionSensor)
    assert button.available and sensor.available and sensor.native_value is None
    assert management_catalog(hass, entry.entry_id)["selected"]["last_remote_revision"]["state"] == "unknown"
    assert not calls
    button.async_set_context(admin)
    await button.async_press()
    assert calls[0][1] == {"numinst": "test", "instIBS": "invented-installation-reference"}
    assert len(calls) == 1
    assert sensor.native_value == date(2026, 9, 10)
    selected = management_catalog(hass, entry.entry_id)["selected"]
    observation = selected["last_remote_revision"]
    assert observation == {"state": "confirmed", "date": "2026-09-10", "observed_at": sensor.extra_state_attributes["observed_at"]}
    assert "invented-installation-reference" not in repr(selected) and "invented-private-report" not in repr(selected)
    behavior["payload"]["lastRemoteRevision"] = None
    result = await _call(hass, A, {"config_entry_id": entry.entry_id}, admin, response=True)
    assert set(result) == {"date", "observed_at"} and result["date"] is None
    results = coordinator._remote_revision_results()
    results._timer.cancel()
    results._expire()
    assert sensor.native_value is None and sensor.extra_state_attributes["observation_state"] == "stale"
    assert len(calls) == 2


@pytest.mark.parametrize("changed", ["role", "service", "session", "ibs", "unload"])
async def test_late_read_cannot_publish_after_scope_changes(hass, remote_revision_fixture, admin, changed):
    entry, coordinator, _, stored, calls, behavior = remote_revision_fixture

    def revoke():
        if changed == "role": stored["role"] = "MEMBER"
        if changed == "service": stored["services"].pop()
        if changed == "session": coordinator.get_session_hash.return_value = "other"
        if changed == "ibs": stored["instIbs"] = "different-ibs"
        if changed == "unload": coordinator._closing = True

    behavior["before_reply"] = revoke
    with pytest.raises(HomeAssistantError):
        await _call(hass, A, {"config_entry_id": entry.entry_id}, admin, response=True)
    assert coordinator.management_remote_revision().get("date") is None
    assert len(calls) == 1


async def test_invalid_entitlement_and_untrusted_arguments_do_not_reach_provider(hass, remote_revision_fixture, admin):
    entry, coordinator, client, stored, calls, _ = remote_revision_fixture
    selected = management_catalog(hass, entry.entry_id)["selected"]
    assert A.value in selected["actions"]
    row = stored["services"].pop()
    with pytest.raises(HomeAssistantError):
        await _call(hass, A, {"config_entry_id": entry.entry_id}, admin, response=True)
    assert not _discover(hass, entry, RemoteRevisionButton)
    stored["services"].append(row)
    context = coordinator._private_owner_context("fixture")
    scope = coordinator._remote_revision_scope()
    assert scope is not None
    intent = RemoteRevisionRead(scope, coordinator._remote_revision_scope)
    for values in ({}, {"revision_read": {}}, {"revision_read": intent, "instIBS": "foreign"}):
        with pytest.raises(ManagementError):
            await client.execute(A, context, None, values)
    with pytest.raises(ManagementError):
        await coordinator.async_manage_installation(A, frozenset(), {"uploadDate": "2026-09-10"})
    assert not calls


async def test_challenge_reports_intervention_and_clears_the_current_date(hass, remote_revision_fixture, admin):
    entry, coordinator, _, _, calls, behavior = remote_revision_fixture
    await _call(hass, A, {"config_entry_id": entry.entry_id}, admin, response=True)
    behavior["challenge"] = True
    result = await _call(hass, A, {"config_entry_id": entry.entry_id}, response=True)
    assert result["outcome"] == "intervention_required"
    assert coordinator.management_remote_revision() == {"state": "unconfirmed", "date": None, "observed_at": None}
    [button] = _discover(hass, entry, RemoteRevisionButton)
    button.async_set_context(admin)
    with pytest.raises(HomeAssistantError, match="requires owner verification"):
        await button.async_press()
    button.async_set_context(Context())
    with pytest.raises(HomeAssistantError, match="Manual verification"):
        await button.async_press()
    assert len(calls) == 4


async def test_scope_revocation_during_pacing_prevents_the_wire_read(hass, remote_revision_fixture, admin, monkeypatch):
    entry, coordinator, client, stored, calls, _ = remote_revision_fixture
    client._next_management_request = hass.loop.time() + 1

    async def lose_authority(_delay):
        stored["role"] = "MEMBER"

    with monkeypatch.context() as local:
        local.setattr(management_client.asyncio, "sleep", lose_authority)
        with pytest.raises(HomeAssistantError):
            await _call(hass, A, {"config_entry_id": entry.entry_id}, admin, response=True)
    assert coordinator.management_remote_revision() == {} and not calls


async def test_native_registry_recovery_does_not_duplicate_controls(hass, remote_revision_fixture):
    entry, coordinator, _, _, calls, _ = remote_revision_fixture
    registry = dr.async_get(hass)
    installation = registry.async_get_device_by_identifier((DOMAIN, entry.entry_id), entry.entry_id)
    registry.async_update_device(installation.id, disabled_by=DeviceEntryDisabler.USER)
    buttons = _discover(hass, entry, RemoteRevisionButton)
    assert not buttons
    registry.async_update_device(installation.id, disabled_by=None)
    coordinator.async_update_listeners()
    coordinator.async_update_listeners()
    assert len(buttons) == 1 and buttons[0].available
    registry.async_update_device(installation.id, disabled_by=DeviceEntryDisabler.USER)
    with pytest.raises(HomeAssistantError, match="unavailable"):
        await buttons[0].async_press()
    assert not calls


async def test_listener_failure_and_an_old_pending_request_do_not_change_receipt(hass, remote_revision_fixture, caplog):
    _, coordinator, _, stored, _, _ = remote_revision_fixture
    results = coordinator._remote_revision_results()
    results._notify = Mock(side_effect=RuntimeError("invented-private-detail"))
    first = results.begin()
    with pytest.raises(ManagementError):
        results.begin()
    stored["instIbs"] = "other"
    assert results.view()["state"] == "unknown"
    stored["instIbs"] = "invented-installation-reference"
    second = results.begin()
    assert second == first and second is not first
    results.fail(first)
    with pytest.raises(ManagementError):
        results.confirm(first, {"date": "2026-09-10"})
    results.confirm(second, {"date": "2026-09-11"})
    assert results.view()["date"] == "2026-09-11"
    results.close()
    assert results.view() == {}
    assert "Could not publish the remote inspection observation" in caplog.text and "invented-private-detail" not in caplog.text
