"""Exercise native discovery, private HTTP admission and minimized real adapter wire."""

# flake8: noqa: F811

import asyncio
from unittest.mock import Mock

import pytest
from homeassistant.exceptions import HomeAssistantError
from homeassistant.setup import async_setup_component

from custom_components.my_verisure.action_plan_entities import ActionPlanOverviewButton
from custom_components.my_verisure.core.api import management_client
from custom_components.my_verisure.core.api.management_client import ManagementClient
from custom_components.my_verisure.core.application.exceptions import MyVerisureServiceBlockedError
from custom_components.my_verisure.core.const import DOMAIN
from custom_components.my_verisure.core.tests.unit.test_action_plan_overview import vacation_fields
from custom_components.my_verisure.core.tests.unit.test_inbox_read_state_client import challenge
from custom_components.my_verisure.integration import async_setup
from custom_components.my_verisure.management_websocket import management_catalog
from custom_components.my_verisure.private_installation_entities import async_discover_private_installation_link
from .test_management_services import admin, installation  # noqa:F401


ROOT = "xSPlans"


@pytest.fixture
async def plans(hass, installation, monkeypatch):
    entry, _, coordinator, _ = installation
    stored = coordinator.data["detailed_installation"]["installation"]
    service = {"id_service": "45", "visible": True, "active": True}
    stored["services"].append(service)
    session = Mock(hash_token="session", get_current_session_data=Mock(return_value={"user": "synthetic-owner"}))
    client = ManagementClient(session)
    coordinator.composition_root.get.return_value = client
    calls = []
    behavior = {}

    async def execute(query, variables, headers):
        calls.append(query)
        assert query == "query xSPlans($numinst: String!) { xSPlans(numinst: $numinst) { plans { id vacationPlan { activated startDate endDate startTime endTime } } } }"
        assert variables == {"numinst": "test"}
        assert headers["numinst"] == "test" and "Security" not in headers and "insNumberMandatory" not in headers
        if hook := behavior.get("hook"):
            await hook()
        return behavior.get("packet", {"data": {ROOT: {"plans": [
            {"id": 0, "contacts": ["synthetic-private-excluded"]},
            {"id": 15, "vacationPlan": vacation_fields()}, {"id": 25},
        ]}}})

    monkeypatch.setattr(management_client, "_POLL_SECONDS", 0)
    monkeypatch.setattr(client, "_execute_query_direct", execute)
    assert await async_setup_component(hass, "http", {})
    assert await async_setup(hass, {})
    return entry, coordinator, session, stored, service, calls, behavior


def request(entry, coordinator):
    path = f"/api/my_verisure/action_plan_overview/{entry.entry_id}"
    return path, {"X-My-Verisure-Scope": coordinator.action_plan_scope().binding}


@pytest.mark.parametrize("language,title", [("en", "Action plans"), ("es", "Planes de actuación")])
async def test_device_link_and_catalog_disclose_no_overview_before_the_shared_private_read(
    hass, hass_client, admin, plans, language, title, monkeypatch, caplog,
):
    entry, coordinator, _, _, service, calls, _ = plans
    hass.config.language = language
    notices = Mock()
    monkeypatch.setattr("custom_components.my_verisure.private_installation_entities.async_create", notices)
    buttons = []
    service["visible"] = False
    async_discover_private_installation_link(entry, buttons.extend, ActionPlanOverviewButton)
    assert not buttons and management_catalog(hass, entry.entry_id)["selected"]["action_plan_scope"] is None
    service["visible"] = True
    coordinator.async_update_listeners()
    [button] = buttons
    button.hass = hass
    assert button.available and not button.extra_state_attributes
    button.async_set_context(admin)
    await button.async_press()
    msg = notices.call_args.args[1]
    path, headers = request(entry, coordinator)
    assert headers["X-My-Verisure-Scope"] not in msg and msg.endswith("#action-plans)")
    assert notices.call_args.kwargs["title"] == title and not calls
    http = await hass_client()
    with caplog.at_level("DEBUG"):
        response = await http.post(path, headers=headers)
        value = await response.json()
    assert response.status == 200 and response.headers["Cache-Control"] == "no-store"
    assert value["scope"] == headers["X-My-Verisure-Scope"] and value["entry_id"] == entry.entry_id
    assert value["overview"] == {"general_present": True, "vacation_present": True, "vacation": {
        "enabled": False, "start_date": "2027-03-27", "end_date": "2027-03-31", "start_time": "03:00:10", "end_time": None,
    }}
    assert "2027-03" not in repr(management_catalog(hass, entry.entry_id)) and "2027-03" not in caplog.text
    assert "synthetic-private-excluded" not in repr(value) and "synthetic-private-excluded" not in caplog.text
    assert len(calls) == 1 and not coordinator.async_login.await_count and not hass.services.has_service(DOMAIN, "read_action_plans")
    service["active"] = False
    assert not button.available
    with pytest.raises(HomeAssistantError):
        await button.async_press()


@pytest.mark.parametrize(("kind", "status"), [("verification", 409), ("paused", 503), ("timeout", 404), ("malformed", 404)])
async def test_one_outbound_attempt_and_no_replay_after_failure(hass_client, plans, kind, status):
    entry, coordinator, _, _, _, calls, behavior = plans
    if kind == "verification":
        behavior["packet"] = challenge(ROOT)
    elif kind == "malformed":
        behavior["packet"] = {"data": {ROOT: {"plans": None}}}
    else:
        async def fail():
            if kind == "paused":
                raise MyVerisureServiceBlockedError("synthetic-private-failure")
            raise TimeoutError("synthetic-private-failure")
        behavior["hook"] = fail
    http = await hass_client()
    path, headers = request(entry, coordinator)
    response = await http.post(path, headers=headers)
    assert response.status == status and response.headers["Cache-Control"] == "no-store" and len(calls) == 1
    assert "synthetic-private-failure" not in await response.text()


@pytest.mark.parametrize("revocation", ["role", "service", "transport", "admin"])
async def test_revocation_discards_inflight_result(hass_client, hass_admin_user, hass_read_only_access_token, plans, revocation):
    entry, coordinator, session, stored, service, calls, behavior = plans
    entered, finish = asyncio.Event(), asyncio.Event()

    async def pause():
        entered.set()
        await finish.wait()
    behavior["hook"] = pause
    http = await hass_client()
    regular = await hass_client(hass_read_only_access_token)
    path, headers = request(entry, coordinator)
    assert (await regular.post(path, headers=headers)).status == 403
    assert (await http.post(path, headers={"X-My-Verisure-Scope": "f" * 64})).status == 404
    pending = asyncio.create_task(http.post(path, headers=headers))
    try:
        await asyncio.wait_for(entered.wait(), 5)
        assert (await http.post(path, headers=headers)).status == 404
        if revocation == "role":
            stored["role"] = "MEMBER"
        elif revocation == "service":
            service["visible"] = False
        elif revocation == "transport":
            session.hash_token = "new-session"
        else:
            hass_admin_user.is_active = False
    finally:
        finish.set()
    response = await pending
    assert response.status == 404 and "2027-03" not in await response.text() and len(calls) == 1
