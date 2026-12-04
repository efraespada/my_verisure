"""Verify native discovery, private request parsing and actual provider transport."""

# flake8: noqa: F811

import asyncio
from dataclasses import replace
from unittest.mock import Mock

import pytest
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr
from homeassistant.setup import async_setup_component

from custom_components.my_verisure import coordinator as coordinator_module
from custom_components.my_verisure.core.api import management_client
from custom_components.my_verisure.core.api.management_client import ManagementClient
from custom_components.my_verisure.core.application.exceptions import MyVerisureServiceBlockedError
from custom_components.my_verisure.core.const import DOMAIN
from custom_components.my_verisure.core.tests.unit.test_inbox_read_state_client import challenge
from custom_components.my_verisure.installation_alias_entities import InstallationAliasButton
from custom_components.my_verisure.integration import async_setup
from custom_components.my_verisure.management_websocket import management_catalog
from custom_components.my_verisure.private_installation_entities import async_discover_private_installation_link
from .test_management_services import admin, installation  # noqa:F401


READ, WRITE = "xSGetInstallationFullData", "xSUpdateInstallationAlias"
ORIGINAL, NEW = "Casa de prueba", "Ático 🏡"


@pytest.fixture
async def alias_fixture(hass, installation, monkeypatch):
    entry, _, coordinator, _ = installation
    stored = coordinator.data["detailed_installation"]["installation"]
    service = {"id_service": "90", "visible": True, "active": True}
    stored["services"].append(service)
    session = Mock(hash_token="session", get_current_session_data=Mock(return_value={"user": "synthetic-owner"}))
    client = ManagementClient(session)
    coordinator.composition_root.get.return_value = client
    calls = []
    control = {"alias": ORIGINAL}

    async def execute(query, variables, headers):
        root = WRITE if query.startswith("mutation ") else READ
        calls.append(root)
        assert headers["numinst"] == "test" and "Security" not in headers
        if root == READ:
            assert query == "query xSGetInstallationFullData($numinst: String!) { xSGetInstallationFullData(numinst: $numinst) { res fullData { installationNumber alias } } }"
            assert variables == {"numinst": "test"}
            if hook := control.get("hook"):
                await hook()
            if control.get("failure") == "readback" and WRITE in calls:
                return challenge(root)
            return {"data": {root: {"res": "OK", "fullData": {
                "installationNumber": control.get("identity", "test"), "alias": control["alias"],
                "address": "synthetic-private-excluded",
            }}}}
        assert query == "mutation xSUpdateInstallationAlias($numinst: String!, $alias: String!) { xSUpdateInstallationAlias(numinst: $numinst, alias: $alias) { res } }"
        assert variables == {"numinst": "test", "alias": control.get("desired", NEW)}
        mode = control.get("failure")
        if mode == "challenge":
            return challenge(root)
        if mode == "write-timeout":
            raise TimeoutError("synthetic-private-timeout")
        if mode != "mismatch":
            control["alias"] = variables["alias"]
        return {"data": {root: {"res": "OK"}}}

    monkeypatch.setattr(management_client, "_POLL_SECONDS", 0)
    monkeypatch.setattr(client, "_execute_query_direct", execute)
    assert await async_setup_component(hass, "http", {})
    assert await async_setup(hass, {})
    return entry, coordinator, session, stored, service, calls, control


def route(entry, coordinator):
    return f"/api/my_verisure/installation_alias/{entry.entry_id}", {"X-My-Verisure-Scope": coordinator.installation_alias_scope().binding}


def reviewed(headers, review):
    return {**headers, "X-My-Verisure-Review": review}


@pytest.mark.parametrize("language,title", [("en", "Verisure installation alias"), ("es", "Alias de la instalación en Verisure")])
async def test_device_link_catalog_and_complete_reversible_alias_cycle(hass, hass_client, admin, alias_fixture, monkeypatch, caplog, language, title):
    entry, coordinator, _, _, service, calls, control = alias_fixture
    messages = Mock()
    monkeypatch.setattr("custom_components.my_verisure.private_installation_entities.async_create", messages)
    hass.config.language = language
    buttons = []
    service["visible"] = False
    async_discover_private_installation_link(entry, buttons.extend, InstallationAliasButton)
    assert not buttons and management_catalog(hass, entry.entry_id)["selected"]["installation_alias_scope"] is None
    service["visible"] = True
    coordinator.async_update_listeners()
    [button] = buttons
    button.hass = hass
    button.async_set_context(admin)
    await button.async_press()
    path, headers = route(entry, coordinator)
    assert messages.call_args.kwargs["title"] == title and messages.call_args.args[1].endswith("#installation-alias)")
    assert headers["X-My-Verisure-Scope"] not in messages.call_args.args[1] and not calls and not button.extra_state_attributes
    registry = dr.async_get(hass)
    device = registry.async_get_device(identifiers={(DOMAIN, entry.entry_id)})
    assert device is not None
    registry.async_update_device(device.id, name_by_user="Local name")
    title_before = entry.title
    http = await hass_client()
    with caplog.at_level("DEBUG"):
        read = await http.post(path, headers=headers)
        view = await read.json()
        saved = await http.put(path, headers=reviewed(headers, view["review"]), json={"alias": NEW})
        changed = await saved.json()
        control["desired"] = ORIGINAL
        restore = await http.put(path, headers=reviewed(headers, changed["review"]), json={"alias": ORIGINAL})
        restored = await restore.json()
    assert (read.status, saved.status, restore.status) == (200, 200, 200)
    assert all(r.headers["Cache-Control"] == "no-store" for r in (read, saved, restore))
    assert (view["alias"], view["changed"], changed["alias"], changed["changed"], restored["alias"]) == (ORIGINAL, None, NEW, True, ORIGINAL)
    assert restored["changed"] is True
    assert device.id == registry.async_get_device(identifiers={(DOMAIN, entry.entry_id)}).id
    assert registry.async_get(device.id).name_by_user == "Local name" and entry.title == title_before
    assert ORIGINAL not in caplog.text and NEW not in caplog.text
    assert "synthetic-private-excluded" not in repr(view) + repr(changed) + caplog.text
    assert view["review"] not in repr(management_catalog(hass, entry.entry_id))
    assert calls == [READ, READ, WRITE, READ, READ, WRITE, READ] and not coordinator.async_login.await_count
    assert not hass.services.has_service(DOMAIN, "set_installation_alias")
    service["active"] = False
    assert not button.available
    with pytest.raises(HomeAssistantError):
        await button.async_press()


@pytest.mark.parametrize(("kind", "status", "sequence"), [
    ("no-op", 200, [READ, READ]), ("conflict", 404, [READ, READ]), ("identity", 404, [READ, READ]),
    ("mismatch", 412, [READ, READ, WRITE, READ]), ("challenge", 409, [READ, READ, WRITE]),
    ("readback", 428, [READ, READ, WRITE, READ]), ("expired", 404, [READ]),
    ("blocked", 503, [READ, READ]), ("timeout", 404, [READ, READ]), ("expired-during", 404, [READ, READ]),
    ("write-timeout", 412, [READ, READ, WRITE]),
])
async def test_no_retry_after_no_op_conflict_or_uncertainty(hass_client, alias_fixture, kind, status, sequence, monkeypatch):
    entry, coordinator, _, _, _, calls, control = alias_fixture
    path, headers = route(entry, coordinator)
    http = await hass_client()
    view = await (await http.post(path, headers=headers)).json()
    control["failure"] = kind
    if kind == "conflict":
        control["alias"] = "External change"
    if kind == "identity":
        control["identity"] = "foreign"
    if kind == "expired":
        coordinator._installation_alias_review = replace(coordinator._installation_alias_review, deadline=-1)
    clock = coordinator_module.monotonic
    if kind in ("blocked", "timeout", "expired-during"):
        async def hook():
            if kind == "blocked":
                raise MyVerisureServiceBlockedError("synthetic-private-failure")
            if kind == "timeout":
                raise TimeoutError("synthetic-private-failure")
            monkeypatch.setattr(coordinator_module, "monotonic", lambda: clock() + 301)
        control["hook"] = hook
    desired = ORIGINAL if kind == "no-op" else NEW
    update = await http.put(path, headers=reviewed(headers, view["review"]), json={"alias": desired})
    assert update.status == status and update.headers["Cache-Control"] == "no-store"
    if kind == "no-op":
        assert (await update.json())["changed"] is False
    else:
        assert "synthetic-private-" not in await update.text()
    assert (await http.put(path, headers=reviewed(headers, view["review"]), json={"alias": desired})).status == 404
    assert calls == sequence


async def test_invalid_requests_do_not_consume_authority_or_echo_aliases(hass_client, hass_read_only_access_token, alias_fixture):
    entry, coordinator, _, _, _, calls, _ = alias_fixture
    path, headers = route(entry, coordinator)
    http = await hass_client()
    other = await hass_client(hass_read_only_access_token)
    assert (await other.post(path, headers=headers)).status == 403
    assert (await http.put(path, headers=headers, json={"alias": NEW})).status == 400
    view = await (await http.post(path, headers=headers)).json()
    write = reviewed(headers, view["review"])
    assert (await http.put(path, headers=write, data="synthetic-private-text")).status == 400
    for data in [b"\xff", b"{x", b"{" * 513, b"null", b"{}", b"[1]", b'{"x":"excluded"}',
                 b'{"alias":"first","alias":"second"}', b'{"alias":"  "}']:
        bad = await http.put(path, headers={**write, "Content-Type": "application/json"}, data=data)
        assert bad.status == 400 and "excluded" not in await bad.text()
    assert calls == [READ]


async def test_concurrent_update_loses_provider_authority_before_mutation(hass_client, alias_fixture):
    entry, coordinator, session, _, _, calls, control = alias_fixture
    path, headers = route(entry, coordinator)
    http = await hass_client()
    view = await (await http.post(path, headers=headers)).json()
    write = reviewed(headers, view["review"])
    entered, finish = asyncio.Event(), asyncio.Event()

    async def hook():
        entered.set()
        await finish.wait()
    control["hook"] = hook
    pending = asyncio.create_task(http.put(path, headers=write, json={"alias": NEW}))
    try:
        await asyncio.wait_for(entered.wait(), 5)
        assert (await http.put(path, headers=write, json={"alias": NEW})).status == 404
        session.hash_token = "new-session"
    finally:
        finish.set()
    assert (await pending).status == 404 and calls == [READ, READ]


async def test_read_timeout_does_not_create_a_review(hass_client, alias_fixture):
    entry, coordinator, _, _, _, calls, control = alias_fixture
    path, headers = route(entry, coordinator)

    async def timeout():
        raise TimeoutError("synthetic-private-timeout")
    control["hook"] = timeout
    http = await hass_client()
    response = await http.post(path, headers=headers)
    assert response.status == 404 and "synthetic-private-timeout" not in await response.text()
    assert (await http.put(path, headers=reviewed(headers, "a" * 32), json={"alias": NEW})).status == 404 and calls == [READ]
