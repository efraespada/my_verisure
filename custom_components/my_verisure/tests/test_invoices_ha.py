"""Verify invoice admission, exact requests and authorized attachment delivery."""

# flake8: noqa: F811

import asyncio
from base64 import b64encode
from unittest.mock import Mock

from aiohttp import web
import pytest
from homeassistant.components.http import KEY_HASS_USER
from homeassistant.core import Context
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.device_registry import DeviceEntryDisabler
from homeassistant.setup import async_setup_component
from multidict import CIMultiDict

from custom_components.my_verisure.core.api import management_client
from custom_components.my_verisure.core.api.management_client import ManagementClient
from custom_components.my_verisure.core.application.exceptions import MyVerisureServiceBlockedError
from custom_components.my_verisure.core.const import CONF_MANAGEMENT_ENABLED, DOMAIN
from custom_components.my_verisure.core.tests.unit.test_inbox_read_state_client import challenge
from custom_components.my_verisure.core.tests.unit.test_remote_revision import INVENTED_PDF
from custom_components.my_verisure.integration import async_setup
from custom_components.my_verisure.invoices_entities import InvoicesButton
from custom_components.my_verisure.management_websocket import management_catalog
from custom_components.my_verisure.private_installation_entities import async_discover_private_installation_link
from custom_components.my_verisure.private_installation_http import PrivateInstallationSessionView
from .test_management_services import admin, installation  # noqa:F401

ROSTER = "xSInvoiceList"
DOCUMENT = "xSInvoice"
SCOPE = "X-My-Verisure-Scope"
SELECTION = "X-My-Verisure-Invoice"
GRANT = {"id_service": "51", "active": True, "visible": True}
ROW = {"numInvoice": "synthetic-num", "contract": "synthetic-contract", "date": "2026-10-15", "owner": "synthetic-owner"}


@pytest.fixture
async def invoice_fixture(hass, installation, monkeypatch):
    entry, _, coordinator, _ = installation
    snapshot = coordinator.data["detailed_installation"]["installation"]
    snapshot["services"].append(GRANT.copy())
    session = Mock(hash_token="session", get_current_session_data=Mock(return_value={"user": "synthetic"}))
    client = ManagementClient(session)
    calls = []
    behavior = {}

    async def execute(query, variables, headers, *, response_limit):
        assert headers["numinst"] == "test" and "Security" not in headers
        is_list = query.startswith(f"query {ROSTER}(")
        root = ROSTER if is_list else DOCUMENT
        calls.append(root)
        if hook := behavior.get("hook"):
            await hook()
        if "error" in behavior:
            raise behavior["error"]
        if "challenge" in behavior:
            return challenge(root)
        if is_list:
            assert query == "query xSInvoiceList($numinst: String!) { xSInvoiceList(numinst: $numinst) { res invoices { numInvoice contract date } } }"
            assert variables == {"numinst": "test"}
            assert response_limit == 262144
            return {"data": {ROSTER: {"res": "OK", "invoices": behavior.get("rows", [ROW])}}}
        assert query == (
            "query xSInvoice($numinst: String!, $numInvoice: String!, $contract: String!) "
            "{ xSInvoice(numinst: $numinst, numInvoice: $numInvoice, contract: $contract) { data } }"
        )
        assert variables == {"numinst": "test", "numInvoice": ROW["numInvoice"], "contract": ROW["contract"]}
        assert 8 * 1024 * 1024 < response_limit < 12 * 1024 * 1024
        return {"data": {DOCUMENT: {"data": behavior.get("document", b64encode(INVENTED_PDF).decode())}}}

    coordinator.composition_root.get.return_value = client
    monkeypatch.setattr(management_client, "_POLL_SECONDS", 0)
    monkeypatch.setattr(client, "_execute_query_direct", execute)
    assert await async_setup_component(hass, "http", {})
    assert await async_setup(hass, {})
    yield entry, coordinator, session, snapshot, calls, behavior
    if timer := coordinator.__dict__.pop("_invoice_expiry_timer", None):
        timer.cancel()


def path(entry, document=False):
    operation = "invoice_document" if document else "invoices"
    return f"/api/my_verisure/{operation}/{entry.entry_id}"


def scope_for(hass, entry):
    return management_catalog(hass, entry.entry_id)["selected"]["invoice_scope"]


async def select(http, hass, entry):
    scope = scope_for(hass, entry)
    response = await http.post(path(entry), headers={SCOPE: scope})
    assert response.status == 200 and response.headers["Cache-Control"] == "no-store"
    result = await response.json()
    assert result == {"entry_id": entry.entry_id, "scope": scope, "omitted": 0, "invoices": result["invoices"]}
    row, = result["invoices"]
    assert row == {"date": "2026-10-15", "reference": row["reference"]}
    assert len(row["reference"]) == 32
    return {SCOPE: scope, SELECTION: row["reference"]}


@pytest.mark.parametrize("language, title", [("en", "Verisure invoices"), ("es", "Facturas de Verisure")])
async def test_native_link_uses_same_private_list_and_document(hass, hass_client, admin, invoice_fixture, monkeypatch,
                                                          caplog, language, title):
    entry, coordinator, _, _, calls, _ = invoice_fixture
    buttons = []
    async_discover_private_installation_link(entry, buttons.extend, InvoicesButton)
    button, = buttons
    button.hass = hass
    hass.config.language = language
    notify = Mock()
    monkeypatch.setattr("custom_components.my_verisure.private_installation_entities.async_create", notify)
    button.async_set_context(admin)
    await button.async_press()
    assert button.available and not button.extra_state_attributes
    assert not calls and not hass.services.has_service(DOMAIN, "list_invoices")
    assert f"/my-verisure?config_entry_id={entry.entry_id}#installation-invoices" in notify.call_args.args[1]
    assert notify.call_args.kwargs["title"] == title
    http = await hass_client()
    headers = await select(http, hass, entry)
    response = await http.post(path(entry, True), headers=headers)
    assert response.status == 200 and await response.read() == INVENTED_PDF
    assert response.headers["Cache-Control"] == "no-store" and response.content_type == "application/pdf"
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["Content-Disposition"] == 'attachment; filename="my-verisure-invoice.pdf"'
    assert calls == [ROSTER, DOCUMENT]
    coordinator.async_login.assert_not_awaited()
    catalog = repr(management_catalog(hass, entry.entry_id))
    for private in (*ROW.values(), headers[SELECTION], "%%EOF"):
        assert private not in catalog and private not in caplog.text


async def test_reads_require_explicit_current_admin_and_session(hass, hass_client, hass_client_no_auth,
                                                                hass_read_only_access_token, hass_admin_user,
                                                                admin, invoice_fixture):
    entry, coordinator, _, _, calls, _ = invoice_fixture
    http = await hass_client()
    readonly = await hass_client(hass_read_only_access_token)
    no_auth = await hass_client_no_auth()
    scope = scope_for(hass, entry)
    assert (await readonly.post(path(entry), headers={SCOPE: scope})).status == 403
    assert (await no_auth.post(path(entry), headers={SCOPE: scope})).status == 401
    assert (await http.get(path(entry), headers={SCOPE: scope})).status == 405
    assert (await http.post(path(entry), headers={SCOPE: "0" * 64})).status == 404
    assert (await http.post(path(entry), headers={SCOPE: scope}, json={"numinst": "other"})).status == 400
    assert (await http.post(path(entry, True), headers={SCOPE: scope, SELECTION: "0" * 32})).status == 404
    button = InvoicesButton(coordinator, entry)
    button.hass = hass
    button.async_set_context(Context(user_id=admin.user_id, parent_id="automated"))
    with pytest.raises(HomeAssistantError):
        await button.async_press()
    assert not calls
    headers = await select(http, hass, entry)
    other_token = await hass.auth.async_create_refresh_token(hass_admin_user, client_id="http://fixture.local")
    other_http = await hass_client(hass.auth.async_create_access_token(other_token))
    assert (await other_http.post(path(entry, True), headers=headers)).status == 404
    assert (await http.post(path(entry, True) + "?numInvoice=0", headers=headers)).status == 400
    duplicate = CIMultiDict([*headers.items(), (SELECTION, headers[SELECTION])])
    assert (await http.post(path(entry, True), headers=duplicate)).status == 400
    assert (await http.post(path(entry, True), headers={SCOPE: scope})).status == 400
    replacement = await select(http, hass, entry)
    assert replacement[SELECTION] != headers[SELECTION]
    assert (await http.post(path(entry, True), headers=headers)).status == 404
    coordinator._invoice_selections.expire(hass.loop.time() + 301)
    assert (await http.post(path(entry, True), headers=replacement)).status == 404
    assert calls == [ROSTER, ROSTER]


def test_missing_authenticated_refresh_token_is_forbidden(hass, hass_admin_user):
    with pytest.raises(web.HTTPForbidden) as failure:
        PrivateInstallationSessionView(hass).actor({KEY_HASS_USER: hass_admin_user}, lambda: True)
    assert failure.value.headers["Cache-Control"] == "no-store"


@pytest.mark.parametrize("revoked", ["owner", "session", "service", "device", "management", "freshness", "actor", "expiry"])
async def test_concurrent_requests_and_revocation_discard_pending_pdf(
    hass, hass_client, hass_admin_user, invoice_fixture, revoked,
):
    entry, coordinator, session, snapshot, calls, behavior = invoice_fixture
    http = await hass_client()
    headers = await select(http, hass, entry)
    started, release = asyncio.Event(), asyncio.Event()

    async def hook():
        started.set()
        await release.wait()

    behavior["hook"] = hook
    async with asyncio.timeout(5):
        operation = asyncio.create_task(http.post(path(entry, True), headers=headers))
        try:
            await started.wait()
            assert (await http.post(path(entry), headers=headers)).status == 404
            if revoked == "owner":
                snapshot["role"] = "USER"
            elif revoked == "session":
                coordinator.get_session_hash.return_value = "another-session"
                session.hash_token = "another-session"
            elif revoked == "service":
                snapshot["services"][-1]["visible"] = False
            elif revoked == "device":
                registry = dr.async_get(hass)
                device = registry.async_get_device(identifiers={(DOMAIN, entry.entry_id)})
                assert device is not None
                registry.async_update_device(device.id, disabled_by=DeviceEntryDisabler.USER)
            elif revoked == "management":
                hass.config_entries.async_update_entry(entry, options={CONF_MANAGEMENT_ENABLED: False})
            elif revoked == "freshness":
                coordinator.last_update_success = False
            elif revoked == "actor":
                hass_admin_user.is_active = False
            else:
                coordinator._invoice_selections.expire(hass.loop.time() + 301)
        finally:
            release.set()
        response = await operation
    assert response.status == 404 and response.headers["Cache-Control"] == "no-store"
    assert INVENTED_PDF not in await response.read() and calls == [ROSTER, DOCUMENT]


async def test_provider_challenges_pauses_timeouts_and_bad_documents_end_the_read(hass, hass_client, invoice_fixture):
    entry, _, _, _, calls, behavior = invoice_fixture
    http = await hass_client()
    headers = await select(http, hass, entry)
    for operation in (False, True):
        for key, value, status in (
            ("challenge", True, 409), ("error", MyVerisureServiceBlockedError("paused"), 503),
            ("error", TimeoutError("synthetic-private-timeout"), 404),
            ("document" if operation else "rows", "https://example.test/receipt", 404),
        ):
            behavior[key] = value
            response = await http.post(path(entry, operation), headers=headers)
            assert response.status == status and response.headers["Cache-Control"] == "no-store"
            assert str(value) not in await response.text()
            behavior.clear()
    assert calls == [ROSTER] * 5 + [DOCUMENT] * 4
