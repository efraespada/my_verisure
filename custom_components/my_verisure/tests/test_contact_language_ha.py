"""Exercise the shared native link, private HA route and actual provider builder."""

# flake8: noqa: F811

import asyncio
from dataclasses import replace
from unittest.mock import Mock

import pytest
from homeassistant.exceptions import HomeAssistantError
from homeassistant.setup import async_setup_component

from custom_components.my_verisure import coordinator as coordinator_module
from custom_components.my_verisure.contact_language_entities import ContactLanguageButton
from custom_components.my_verisure.core.api import management_client
from custom_components.my_verisure.core.api.management_client import ManagementClient
from custom_components.my_verisure.core.application.exceptions import MyVerisureServiceBlockedError
from custom_components.my_verisure.core.const import DOMAIN
from custom_components.my_verisure.core.tests.unit.test_contact_language import roster
from custom_components.my_verisure.core.tests.unit.test_inbox_read_state_client import challenge
from custom_components.my_verisure.integration import async_setup
from custom_components.my_verisure.management_websocket import management_catalog
from custom_components.my_verisure.private_installation_entities import async_discover_private_installation_link
from .test_management_services import admin, installation  # noqa:F401


READ, WRITE = "xSGetSrvCommData", "xSUpdateInstallationContactLanguage"


@pytest.fixture
async def language(hass, installation, monkeypatch):
    entry, _, coordinator, _ = installation
    stored = coordinator.data["detailed_installation"]["installation"]
    session = Mock(hash_token="session", get_current_session_data=Mock(return_value={"user": "synthetic-owner"}))
    client = ManagementClient(session)
    coordinator.composition_root.get.return_value = client
    calls = []
    control = {"current": "es"}

    async def execute(query, variables, headers):
        root = WRITE if query.startswith("mutation ") else READ
        calls.append(root)
        assert headers["numinst"] == "test" and "Security" not in headers and "insNumberMandatory" not in headers
        if root == READ:
            assert query == "query xSGetSrvCommData($numinst: String!) { xSGetSrvCommData(numinst: $numinst) { res data { lang emailProcessStatus phoneProcessStatus } languages { id desc } } }"
            assert variables == {"numinst": "test"}
            if hook := control.get("hook"):
                await hook()
            if control.get("failure") == "readback" and WRITE in calls:
                return challenge(root)
            data = roster(control["current"])
            data["data"].update({"emailProcessStatus": control.get("email", "IN_PROGRESS"), "phoneProcessStatus": "SOFT_VALIDATED",
                                  "unverifiedEmail": "synthetic-private-email", "unverifiedPhone": "synthetic-private-phone"})
            if control.get("invalid_language"):
                data["languages"] = None
            if control.get("failure") == "unreadable" and WRITE in calls:
                data["languages"] = None
            return {"data": {root: data}}
        assert query == "mutation xSUpdateInstallationContactLanguage($numinst: String!, $language: String!) { xSUpdateInstallationContactLanguage(numinst: $numinst, language: $language) { res } }"
        assert variables == {"numinst": "test", "language": "ca"}
        mode = control.get("failure")
        if mode == "challenge":
            return challenge(root)
        if mode != "mismatch":
            control["current"] = variables["language"]
        return {"data": {root: {"res": "OK"}}}

    monkeypatch.setattr(management_client, "_POLL_SECONDS", 0)
    monkeypatch.setattr(client, "_execute_query_direct", execute)
    assert await async_setup_component(hass, "http", {})
    assert await async_setup(hass, {})
    return entry, coordinator, session, stored, calls, control


def route(entry, coordinator):
    return f"/api/my_verisure/contact_language/{entry.entry_id}", {"X-My-Verisure-Scope": coordinator.contact_language_scope().binding}


def selection(headers, review, choice="ca"):
    return {**headers, "X-My-Verisure-Review": review, "X-My-Verisure-Language": choice}


@pytest.mark.parametrize("language_code,title", [("en", "Installation contact details"), ("es", "Datos de contacto de la instalación")])
async def test_native_link_uses_the_same_private_endpoint_and_requires_current_owner(
    hass, hass_client, admin, language, monkeypatch, caplog, language_code, title,
):
    entry, coordinator, _, stored, calls, _ = language
    hass.config.language = language_code
    messages = Mock()
    monkeypatch.setattr("custom_components.my_verisure.private_installation_entities.async_create", messages)
    stored["role"] = "MEMBER"
    cards = []
    async_discover_private_installation_link(entry, cards.extend, ContactLanguageButton)
    assert not cards and management_catalog(hass, entry.entry_id)["selected"]["contact_language_scope"] is None
    stored["role"] = "OWNER"
    coordinator.async_update_listeners()
    [button] = cards
    button.hass = hass
    button.async_set_context(admin)
    await button.async_press()
    path, headers = route(entry, coordinator)
    assert messages.call_args.kwargs["title"] == title and messages.call_args.args[1].endswith("#contact-language)")
    assert headers["X-My-Verisure-Scope"] not in messages.call_args.args[1] and not calls
    assert not button.extra_state_attributes
    http = await hass_client()
    with caplog.at_level("DEBUG"):
        response = await http.post(path, headers=headers)
        view = await response.json()
        update = await http.put(path, headers=selection(headers, view["review"]))
        result = await update.json()
    assert (response.status, update.status) == (200, 200)
    assert response.headers["Cache-Control"] == update.headers["Cache-Control"] == "no-store"
    assert (view["current"], view["changed"], result["current"], result["changed"]) == ("es", None, "ca", True)
    assert result["options"] == [{"id": "ca", "label": "Català"}, {"id": "es", "label": "Español"}]
    assert result["channels"] == view["channels"] == {"email": "IN_PROGRESS", "phone": "SOFT_VALIDATED"}
    assert result["review"] != view["review"]
    assert (await http.put(path, headers=selection(headers, view["review"]))).status == 404
    assert calls == [READ, READ, WRITE, READ] and not coordinator.async_login.await_count
    assert "synthetic-private-" not in repr(view) + repr(result) + caplog.text
    assert view["review"] not in repr(management_catalog(hass, entry.entry_id))
    assert not hass.services.has_service(DOMAIN, "set_contact_language")
    stored["role"] = "MEMBER"
    assert not button.available
    with pytest.raises(HomeAssistantError):
        await button.async_press()


@pytest.mark.parametrize(("kind", "status", "sequence"), [
    ("no-op", 200, [READ, READ]), ("conflict", 404, [READ, READ]), ("ineligible", 404, [READ, READ]),
    ("mismatch", 412, [READ, READ, WRITE, READ]), ("challenge", 409, [READ, READ, WRITE]),
    ("readback", 428, [READ, READ, WRITE, READ]), ("expired", 404, [READ]),
    ("blocked", 503, [READ, READ]), ("timeout", 412, [READ, READ]), ("expired-during", 404, [READ, READ]),
    ("unreadable", 412, [READ, READ, WRITE, READ]),
])
async def test_one_write_and_no_replay_after_no_op_conflict_or_uncertainty(hass_client, language, kind, status, sequence, monkeypatch):
    entry, coordinator, _, _, calls, control = language
    path, headers = route(entry, coordinator)
    http = await hass_client()
    response = await http.post(path, headers=headers)
    view = await response.json()
    control["failure"] = kind
    if kind == "conflict":
        control["current"] = "ca"
    if kind == "expired":
        coordinator._contact_language_review = replace(coordinator._contact_language_review, deadline=-1)
    clock = coordinator_module.monotonic
    if kind in ("blocked", "timeout", "expired-during"):
        async def hook():
            if kind == "blocked":
                raise MyVerisureServiceBlockedError("synthetic-private-failure")
            if kind == "timeout":
                raise TimeoutError("synthetic-private-failure")
            monkeypatch.setattr(coordinator_module, "monotonic", lambda: clock() + 301)
        control["hook"] = hook
    choice = {"no-op": "es", "ineligible": "fr"}.get(kind, "ca")
    update = await http.put(path, headers=selection(headers, view["review"], choice))
    assert update.status == status and update.headers["Cache-Control"] == "no-store"
    if kind == "no-op":
        assert (await update.json())["changed"] is False
    else:
        assert "synthetic-private-failure" not in await update.text()
    assert (await http.put(path, headers=selection(headers, view["review"], choice))).status == 404
    assert calls == sequence


async def test_read_timeout_never_creates_a_review(hass_client, language):
    entry, coordinator, _, _, calls, control = language
    path, headers = route(entry, coordinator)

    async def timeout():
        raise TimeoutError("synthetic-private-timeout")
    control["hook"] = timeout
    http = await hass_client()
    response = await http.post(path, headers=headers)
    assert response.status == 404 and "synthetic-private-timeout" not in await response.text()
    assert (await http.put(path, headers=selection(headers, "a" * 32))).status == 404 and calls == [READ]


@pytest.mark.parametrize("invalid_language", [True, False])
async def test_contact_status_read_and_language_review_are_independent(hass_client, language, invalid_language):
    entry, coordinator, _, _, calls, control = language
    control["invalid_language"] = invalid_language
    path, headers = route(entry, coordinator)
    http = await hass_client()
    response = await http.post(path, headers=headers)
    read = await response.json()
    assert response.status == 200 and calls == [READ]
    assert read["channels"] == {"email": "IN_PROGRESS", "phone": "SOFT_VALIDATED"}
    if invalid_language:
        assert read["current"] is None and read["options"] == [] and read["review"] is None
        assert (await http.put(path, headers=selection(headers, "a" * 32))).status == 404 and calls == [READ]
    else:
        control["email"] = "FAILED"
        change = await http.put(path, headers=selection(headers, read["review"]))
        assert change.status == 200 and calls == [READ, READ, WRITE, READ]
        result = await change.json()
        assert result["current"] == "ca" and result["channels"]["email"] == "FAILED"


async def test_unlisted_current_language_keeps_channel_status_but_offers_no_review(hass_client, language):
    entry, coordinator, _, _, calls, control = language
    control["current"] = "unlisted"
    path, headers = route(entry, coordinator)
    response = await (await hass_client()).post(path, headers=headers)
    info = await response.json()
    assert info["current"] is None and info["review"] is None
    assert info["options"] and info["channels"]["email"] == "IN_PROGRESS" and calls == [READ]


async def test_invalid_requests_and_concurrent_revocation_never_reach_the_mutation(
    hass_client, hass_read_only_access_token, hass_admin_user, language,
):
    entry, coordinator, _, _, calls, control = language
    path, headers = route(entry, coordinator)
    http = await hass_client()
    non_admin = await hass_client(hass_read_only_access_token)
    assert (await non_admin.post(path, headers=headers)).status == 403
    assert (await http.put(path, headers=headers)).status == 400
    view = await (await http.post(path, headers=headers)).json()
    assert (await http.put(path, headers={**headers, "X-My-Verisure-Review": view["review"]})).status == 400
    assert (await http.put(path, headers=selection(headers, view["review"], "es:ES"))).status == 400
    assert (await http.put(path, headers={**selection(headers, view["review"]), "X-My-Verisure-Scope": "f" * 64})).status == 404
    entered, finish = asyncio.Event(), asyncio.Event()

    async def hook():
        entered.set()
        await finish.wait()
    control["hook"] = hook
    pending = asyncio.create_task(http.put(path, headers=selection(headers, view["review"])))
    try:
        await asyncio.wait_for(entered.wait(), 5)
        assert (await http.put(path, headers=selection(headers, view["review"]))).status == 404
        hass_admin_user.is_active = False
    finally:
        finish.set()
    assert (await pending).status == 404 and calls == [READ, READ]
