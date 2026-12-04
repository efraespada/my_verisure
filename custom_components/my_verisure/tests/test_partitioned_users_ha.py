"""Exercise the shared native link and the authenticated user roster read."""

import asyncio
from unittest.mock import Mock

from homeassistant.core import Context
from homeassistant.setup import async_setup_component
import pytest

from custom_components.my_verisure.core.api import management_client
from custom_components.my_verisure.core.api.management_client import ManagementClient
from custom_components.my_verisure.core.application.exceptions import MyVerisureServiceBlockedError
from custom_components.my_verisure.core.tests.unit.test_inbox_read_state_client import challenge
from custom_components.my_verisure.integration import async_setup
from custom_components.my_verisure.management_websocket import management_catalog
from custom_components.my_verisure.partitioned_users_entities import PartitionedUsersButton
from custom_components.my_verisure.private_installation_entities import async_discover_private_installation_link
from .test_management_services import installation  # noqa:F401


ROOT = "xSUsers"
_PROJECTION = (
    "query xSUsers($numinst: String!, $panel: String!) { xSUsers(numinst: $numinst, panel: $panel)"
    " { alias role appAccess hasPin armModesPermissions { id armModes { id userPermissions { leaveState enterState } } } } }"
)


@pytest.fixture
async def users(hass, installation, monkeypatch):  # noqa:F811
    entry, _, coordinator, _ = installation
    stored = coordinator.data["detailed_installation"]["installation"]
    stored["panel"] = "SDVECU"
    session = Mock(hash_token="session", get_current_session_data=Mock(return_value={"user": "synthetic-owner"}))
    client = ManagementClient(session)
    coordinator.composition_root.get.return_value = client
    calls = []
    behavior = {}

    async def execute(query, variables, headers, *, response_limit=None, before_send=None):
        assert query == _PROJECTION
        assert variables == {"numinst": "test", "panel": "SDVECU"}
        assert headers["numinst"] == "test" and headers["panel"] == "SDVECU" and "Security" not in headers
        assert response_limit == 256 * 1024 and before_send is not None
        if gate := behavior.get("gate"):
            gate()
        before_send()
        calls.append(query)
        if hook := behavior.get("hook"):
            await hook()
        return behavior.get("envelope", {"data": {ROOT: [{
            "alias": "Synthetic <label>", "role": "OWNER", "appAccess": False, "hasPin": True,
            "armModesPermissions": [{"id": "P1", "armModes": [
                {"id": "M1", "userPermissions": {"enterState": True, "leaveState": False}},
            ]}], "idUser": "excluded-private-id", "email": "excluded-private-email",
        }]}})

    monkeypatch.setattr(management_client, "_POLL_SECONDS", 0)
    monkeypatch.setattr(client, "_execute_query_direct", execute)
    assert await async_setup_component(hass, "http", {})
    assert await async_setup(hass, {})
    return entry, coordinator, session, stored, calls, behavior


def route(entry, coordinator):
    return f"/api/my_verisure/partitioned_users/{entry.entry_id}", {
        "X-My-Verisure-Scope": coordinator.partitioned_users_scope().binding,
    }


async def test_native_link_uses_no_network_and_the_private_view_returns_only_reported_permissions(
    hass, hass_client, hass_admin_user, users, monkeypatch, caplog,
):
    entry, coordinator, _, stored, calls, _ = users
    messages = Mock()
    monkeypatch.setattr("custom_components.my_verisure.private_installation_entities.async_create", messages)
    hass.config.language = "es"
    buttons = []
    async_discover_private_installation_link(entry, buttons.extend, PartitionedUsersButton)
    [button] = buttons
    button.hass = hass
    button.async_set_context(Context(user_id=hass_admin_user.id))
    assert button.available and not button.extra_state_attributes
    await button.async_press()
    assert messages.call_args.kwargs["title"] == "Usuarios de la instalación Verisure"
    assert messages.call_args.args[1].endswith("#installation-users)")
    path, headers = route(entry, coordinator)
    scope = headers["X-My-Verisure-Scope"]
    catalog = management_catalog(hass, entry.entry_id)["selected"]
    assert catalog["partitioned_users_scope"] == scope and catalog["legacy_users_scope"] is None
    assert "Synthetic" not in repr(catalog) and scope not in messages.call_args.args[1] and calls == []
    with caplog.at_level("DEBUG"):
        response = await (await hass_client()).post(path, headers=headers)
        body = await response.json()
    assert response.status == 200 and response.headers["Cache-Control"] == "no-store"
    assert body == {"entry_id": entry.entry_id, "scope": scope, "users": [{
        "alias": "Synthetic <label>", "role": "OWNER", "app_access": False, "has_pin": True,
        "partitions": [{"id": "P1", "modes": [{"id": "M1", "enter": True, "leave": False}]}],
    }]}
    assert "excluded-private" not in repr(body) + caplog.text
    assert "Synthetic <label>" not in caplog.text
    assert len(calls) == 1 and not coordinator.async_login.await_count
    stored["panel"] = "SDVFAST"
    assert not button.available and management_catalog(hass, entry.entry_id)["selected"]["partitioned_users_scope"] is None


@pytest.mark.parametrize(("scenario", "status"), [("challenge", 409), ("pause", 503), ("timeout", 404), ("unknown", 404), ("empty", 200)])
async def test_private_roster_is_explicit_and_never_retries_failures(hass_client, users, scenario, status):
    entry, coordinator, _, _, calls, behavior = users
    if scenario == "challenge":
        behavior["envelope"] = challenge(ROOT)
    elif scenario in ("empty", "unknown"):
        behavior["envelope"] = {"data": {ROOT: [] if scenario == "empty" else None}}
    else:
        async def hook():
            if scenario == "pause":
                raise MyVerisureServiceBlockedError("Synthetic private rejection")
            raise TimeoutError("Synthetic private rejection")
        behavior["hook"] = hook
    path, headers = route(entry, coordinator)
    response = await (await hass_client()).post(path, headers=headers)
    assert response.status == status and response.headers["Cache-Control"] == "no-store"
    assert len(calls) == 1 and "Synthetic private rejection" not in await response.text()
    if scenario == "empty":
        assert (await response.json())["users"] == []


@pytest.mark.parametrize("revoked", ["owner", "provider", "ha_token"])
async def test_competing_and_revoked_reads_do_not_publish(hass, hass_client, hass_read_only_access_token, users, monkeypatch, revoked):
    entry, coordinator, session, stored, calls, behavior = users
    path, headers = route(entry, coordinator)
    http = await hass_client()
    reader = await hass_client(hass_read_only_access_token)
    assert (await reader.post(path, headers=headers)).status == 403
    assert (await http.post(path, headers={**headers, "X-My-Verisure-Scope": "f" * 64})).status == 404
    assert (await http.post(path, headers=headers, json={"entry": "other"})).status == 400
    assert calls == []
    entered, finish = asyncio.Event(), asyncio.Event()

    async def hold():
        entered.set()
        await finish.wait()
    behavior["hook"] = hold
    pending = asyncio.create_task(http.post(path, headers=headers))
    try:
        await asyncio.wait_for(entered.wait(), 5)
        assert (await http.post(path, headers=headers)).status == 404
        if revoked == "owner":
            stored["role"] = "MEMBER"
        elif revoked == "provider":
            session.hash_token = coordinator.get_session_hash.return_value = "rotated-synthetic-session"
        else:
            monkeypatch.setattr(hass.auth, "async_get_refresh_token", lambda token_id: None)
    finally:
        finish.set()
    response = await pending
    assert response.status == 404 and response.headers["Cache-Control"] == "no-store"
    assert "Synthetic <label>" not in await response.text() and len(calls) == 1


async def test_revocation_at_shared_provider_admission_stops_the_unsent_packet(hass_client, users):
    entry, coordinator, _, stored, calls, behavior = users
    path, headers = route(entry, coordinator)

    def revoke():
        stored["role"] = "MEMBER"

    behavior["gate"] = revoke
    response = await (await hass_client()).post(path, headers=headers)
    assert response.status == 404 and calls == []
