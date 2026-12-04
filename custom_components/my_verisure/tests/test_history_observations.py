"""Actual HA dispatch keeps private historical pages out of states/live events.

Generated with ha-integration@aurora-smart-home v1.1.0
https://github.com/tonylofgren/aurora-smart-home
"""

# Imported shared pytest fixtures are intentionally shadowed by test arguments.
# flake8: noqa: F811

from copy import deepcopy
import asyncio

import pytest
from homeassistant.exceptions import HomeAssistantError

from custom_components.my_verisure.core.application.management import ManagementAction as A
from custom_components.my_verisure.core.application.private_history import ActivityPage, activity_page
from custom_components.my_verisure.management_websocket import management_catalog
from custom_components.my_verisure.coordinator import MyVerisureDataUpdateCoordinator
from custom_components.my_verisure.diagnostics import async_get_config_entry_diagnostics
from custom_components.my_verisure import event as event_platform
from custom_components.my_verisure.core.api.notification_mapper import NotificationMapper
from custom_components.my_verisure.core.application.notifications import NotificationHub
from custom_components.my_verisure.core.application.management import ManagementError
from custom_components.my_verisure.tests.test_management_services import installation, admin, _call  # noqa: F401


def grant(coordinator):
    coordinator.data["detailed_installation"]["installation"]["services"].extend([
        {"id_service": code, "active": True, "visible": True} for code in ("506", "89")
    ])


def page(offset=0, identity=1, limit=1):
    return activity_page({"reg": [{"idSignal": identity, "alias": "PRIVATE synthetic title"}]}, ActivityPage.parse({"limit": limit, "offset": offset}), "test")


async def test_history_catalog_is_local_and_pages_keep_private_provenance(hass, installation, admin):
    entry, _, coordinator, client = installation; grant(coordinator)
    before = deepcopy(dict(entry.data)), deepcopy(dict(entry.options)), deepcopy(coordinator.data)
    assert coordinator.management_history() == {}
    assert management_catalog(hass, entry.entry_id)["selected"]["history"] == {}
    client.execute.assert_not_awaited()
    client.execute.return_value = page()
    await _call(hass, A.LIST_ACTIVITY, {"config_entry_id": entry.entry_id, "limit": 1}, admin, response=True)
    first = coordinator.management_history()["sources"]["activity"]
    assert first["value"]["items"][0]["title"] == "PRIVATE synthetic title"
    assert client.execute.await_args.args[3] == {"offset": 0, "limit": 1, "signal_types": [0]}
    client.execute.return_value = page(1, 2)
    await _call(hass, A.LIST_ACTIVITY, {"config_entry_id": entry.entry_id, "cursor": first["next_cursor"]}, admin, response=True)
    combined = coordinator.management_history()["sources"]["activity"]
    assert len(combined["value"]["items"]) == 2
    assert client.execute.await_args.args[3]["offset"] == 1
    client.execute.return_value = {"categories": [{"category": "ALARM", "unread": 0}], "reported_unread": 0}
    await _call(hass, A.GET_INBOX_COUNTS, {"config_entry_id": entry.entry_id}, admin, response=True)
    assert coordinator.management_history()["sources"]["activity"] == combined
    assert "PRIVATE synthetic title" not in repr(hass.states.async_all())
    assert "PRIVATE synthetic title" not in repr(await async_get_config_entry_diagnostics(hass, entry))
    assert (entry.data, entry.options, coordinator.data) == before
    count = client.execute.await_count
    for action, values in [(A.LIST_ACTIVITY, {"cursor": first["next_cursor"]}), (A.LIST_INBOX, {"cursor": combined["next_cursor"]}), (A.LIST_ACTIVITY, {"date_from": "2027-02-29"})]:
        with pytest.raises(HomeAssistantError):
            await _call(hass, action, {"config_entry_id": entry.entry_id, **values}, admin, response=True)
    assert client.execute.await_count == count


@pytest.mark.parametrize("failure", ["session", "role", "permission", "stale", "closing"])
async def test_private_result_losing_authority_is_not_returned_or_published(hass, installation, admin, failure):
    entry, _, coordinator, client = installation; grant(coordinator)

    async def execute(*args):
        current = coordinator.data["detailed_installation"]["installation"]
        if failure == "session": coordinator.get_session_hash.return_value = "other"
        elif failure == "role": current["role"] = "USER"
        elif failure == "permission": current["services"] = []
        elif failure == "stale": coordinator.last_update_success = False
        else: coordinator._closing = True
        return page()

    client.execute.side_effect = execute
    with pytest.raises(HomeAssistantError) as error:
        await _call(hass, A.LIST_ACTIVITY, {"config_entry_id": entry.entry_id, "limit": 1}, admin, response=True)
    assert "PRIVATE" not in str(error.value)
    assert "PRIVATE synthetic title" not in repr(coordinator.management_history())


@pytest.mark.parametrize("action,values", [(A.LIST_ACTIVITY, {}), (A.LIST_INBOX, {"category": "EVENT"}), (A.GET_INBOX_COUNTS, {})])
async def test_history_read_services_deny_missing_owner_entitlements(hass, installation, admin, action, values):
    entry, _, _, client = installation
    with pytest.raises(HomeAssistantError):
        await _call(hass, action, {"config_entry_id": entry.entry_id, **values}, admin, response=True)
    client.execute.assert_not_awaited()


async def test_pending_duplicate_cancellation_and_real_cleanup_release_private_state(hass, installation):
    _, _, coordinator, client = installation; grant(coordinator)
    entered, release = asyncio.Event(), asyncio.Event()

    async def execute(*args):
        entered.set(); await release.wait(); return page(limit=30)

    client.execute.side_effect = execute
    task = asyncio.create_task(coordinator.async_manage_installation(A.LIST_ACTIVITY, frozenset(), {}))
    try:
        await asyncio.wait_for(entered.wait(), 5)
        assert coordinator.management_history()["sources"]["activity"]["state"] == "pending"
        with pytest.raises(ManagementError):
            await coordinator.async_manage_installation(A.GET_INBOX_COUNTS, frozenset(), {})
        task.cancel(); await asyncio.gather(task, return_exceptions=True)
        assert coordinator.management_history()["sources"]["activity"]["state"] == "unconfirmed"
        client.execute.assert_awaited_once()
    finally:
        release.set(); task.cancel(); await asyncio.gather(task, return_exceptions=True)
    client.execute.side_effect = None; client.execute.return_value = page(limit=30)
    await coordinator.async_manage_installation(A.LIST_ACTIVITY, frozenset(), {})
    runtime = coordinator._private_history_results; timer = runtime._timer
    await MyVerisureDataUpdateCoordinator.async_cleanup(coordinator)
    assert timer.cancelled() and runtime._timer is None and runtime.view()["sources"] == {}


@pytest.mark.parametrize("failure", ["disabled", "stale", "runtime", "installation", "capabilities", "panel"])
async def test_unavailable_cached_history_scope_denies_before_provider_query(hass, installation, admin, failure):
    entry, _, coordinator, client = installation; grant(coordinator)
    if failure == "disabled": hass.config_entries.async_update_entry(entry, options={"management_enabled": False})
    elif failure == "stale": coordinator.last_update_success = False
    elif failure == "runtime": entry.runtime_data = None
    elif failure == "installation": coordinator.installation_id = "other"
    elif failure == "capabilities": coordinator.data["detailed_installation"]["installation"]["capabilities"] = ""
    else: coordinator.data["detailed_installation"]["installation"]["panel"] = "unknown"
    with pytest.raises(HomeAssistantError):
        await _call(hass, A.LIST_ACTIVITY, {"config_entry_id": entry.entry_id}, admin, response=True)
    client.execute.assert_not_awaited()


async def test_history_pages_continuation_and_expiry_never_enter_the_live_notification_hub(hass, installation, admin):
    entry, _, coordinator, client = installation; grant(coordinator)
    hass.config_entries.async_update_entry(entry, options={**entry.options, "advanced_event_bus": True})
    hub = NotificationHub(entry.entry_id, NotificationMapper("test", entry.entry_id), clock=lambda: 1000)
    coordinator.notification_hub = hub
    reported, hints, bus_events, entities = [], [], [], []
    hub.subscribe(reported.append); hub.subscribe_hints(hints.append); hub.activate()
    await event_platform.async_setup_entry(hass, entry, entities.extend)
    unsubscribe = hass.bus.async_listen(event_platform.EVENT_NOTIFICATION, bus_events.append)
    before = deepcopy(hub.diagnostics())
    try:
        client.execute.return_value = page()
        client.execute.return_value["items"][0].update(kind=31, signal_type=31)
        await _call(hass, A.LIST_ACTIVITY, {"config_entry_id": entry.entry_id, "limit": 1}, admin, response=True)
        cursor = coordinator.management_history()["sources"]["activity"]["next_cursor"]
        client.execute.return_value = page(offset=1, identity=2)
        await _call(hass, A.LIST_ACTIVITY, {"config_entry_id": entry.entry_id, "cursor": cursor}, admin, response=True)
        coordinator._private_history_results._state.expire(now=hass.loop.time() + 301)
        coordinator.management_history()
        await hass.async_block_till_done()
        assert reported == hints == bus_events == []
        assert hub.diagnostics() == before and client.execute.await_count == 2
    finally:
        unsubscribe(); hub.close()
