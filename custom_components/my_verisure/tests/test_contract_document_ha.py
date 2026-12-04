"""Verify the official VDoc packet, actor, PDF and SMS through HA HTTP."""

# flake8: noqa: F811

import asyncio
from base64 import b64encode
import copy
import json
from unittest.mock import Mock

import pytest
from homeassistant.core import Context
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr
from homeassistant.setup import async_setup_component

from custom_components.my_verisure.contract_document_entities import ContractDocumentButton
from custom_components.my_verisure.contract_document_view import _Command
from custom_components.my_verisure.core.api import management_client
from custom_components.my_verisure.core.api.management_client import ManagementClient
from custom_components.my_verisure.core.application.exceptions import MyVerisureServiceBlockedError
from custom_components.my_verisure.core.const import CONF_MANAGEMENT_ENABLED, DOMAIN
from custom_components.my_verisure.core.tests.unit.test_inbox_read_state_client import challenge
from custom_components.my_verisure.core.tests.unit.test_remote_revision import INVENTED_PDF
from custom_components.my_verisure.integration import async_setup
from custom_components.my_verisure.management_websocket import management_catalog
from custom_components.my_verisure.private_installation_entities import async_discover_private_installation_link
from .test_management_services import admin, installation  # noqa:F401

DOCUMENT = "xSGetVDocContract"
SMS = "xSSendOtp"
SCOPE = "X-My-Verisure-Scope"
GRANT = {"id_service": "512", "active": True, "visible": True, "generic_config": {"attributes": [
    {"key": "contractProvider", "value": "vDoc"},
]}}
MASKED = {"0": "••••18", "1": "••••21"}
DOCUMENT_PACKET = {"data": {DOCUMENT: {"data": b64encode(INVENTED_PDF).decode()}}}
CHALLENGE = challenge(DOCUMENT, **{"auth-phones": [{"id": 9, "phone": "+34 000 000 018"}, {"id": 17, "phone": "+34 000 000 021"}]})


def test_private_command_representation_omits_reference_and_code():
    command = _Command("verify", "a" * 32, "123456")
    assert command.reference not in repr(command) and command.value not in repr(command)


@pytest.fixture
async def contract_fixture(hass, installation, monkeypatch):
    entry, _, coordinator, _ = installation
    snapshot = coordinator.data["detailed_installation"]["installation"]
    snapshot["services"].append(copy.deepcopy(GRANT))
    session = Mock(hash_token="session", get_current_session_data=Mock(return_value={"user": "synthetic"}))
    client = ManagementClient(session)
    calls = []
    behavior = {}

    async def execute(query, variables, headers, *, response_limit):
        assert headers["numinst"] == "test"
        replay = "Security" in headers
        is_sms = query.startswith("mutation ")
        calls.append("sms" if is_sms else "verify" if replay else "read")
        if hook := behavior.get("hook"):
            await hook()
        if "error" in behavior:
            raise behavior["error"]
        if is_sms:
            assert query == "mutation mkSendOTP($recordId: Int!, $otpHash: String!) { xSSendOtp(recordId: $recordId, otpHash: $otpHash) { res msg } }"
            assert variables == {"recordId": 17, "otpHash": "test-proof"} and not replay
            assert response_limit == 65536
            return behavior.get("sms", {"data": {SMS: {"res": "OK"}}})
        assert query == "query GetVDocContract($numinst: String!) { xSGetVDocContract(numinst: $numinst) { data } }"
        assert variables == {"numinst": "test"}
        assert 8 * 1024 * 1024 < response_limit < 12 * 1024 * 1024
        if replay:
            assert json.loads(headers["Security"]) == {"type": "OTP", "token": "123456", "otpHash": "test-proof"}
            return behavior.get("verify", DOCUMENT_PACKET)
        return behavior.get("document", DOCUMENT_PACKET)

    coordinator.composition_root.get.return_value = client
    monkeypatch.setattr(management_client, "_POLL_SECONDS", 0)
    monkeypatch.setattr(client, "_execute_query_direct", execute)
    assert await async_setup_component(hass, "http", {})
    assert await async_setup(hass, {})
    yield entry, coordinator, session, snapshot, calls, behavior
    coordinator._end_contract_dialogue()


def path(entry):
    return f"/api/my_verisure/contract_document/{entry.entry_id}"


def headers(hass, entry):
    return {SCOPE: management_catalog(hass, entry.entry_id)["selected"]["contract_scope"]}


def action(command, reference, value=None):
    packet = {"action": command, "reference": reference}
    if value is not None:
        packet["value"] = value
    return packet


async def read_challenge(http, hass, entry, behavior):
    behavior["document"] = CHALLENGE
    current = headers(hass, entry)
    response = await http.post(path(entry), headers=current)
    assert response.status == 202 and response.headers["Cache-Control"] == "no-store"
    result = await response.json()
    assert result == {"entry_id": entry.entry_id, "scope": current[SCOPE], "reference": result["reference"],
                      "step": "phone", "phones": MASKED}
    return current, result["reference"]


@pytest.mark.parametrize("language, title", [("en", "Verisure installation contract"), ("es", "Contrato de instalación de Verisure")])
async def test_native_link_uses_one_on_demand_authenticated_pdf(
    hass, hass_client, admin, contract_fixture, language, title, monkeypatch, caplog,
):
    entry, coordinator, _, _, calls, _ = contract_fixture
    buttons = []
    async_discover_private_installation_link(entry, buttons.extend, ContractDocumentButton)
    button, = buttons
    button.hass = hass
    hass.config.language = language
    notify = Mock()
    monkeypatch.setattr("custom_components.my_verisure.private_installation_entities.async_create", notify)
    button.async_set_context(admin)
    await button.async_press()
    assert button.available and not button.extra_state_attributes
    assert not calls and not hass.services.has_service(DOMAIN, "read_contract")
    assert f"/my-verisure?config_entry_id={entry.entry_id}#installation-contract" in notify.call_args.args[1]
    assert notify.call_args.kwargs["title"] == title
    http = await hass_client()
    response = await http.post(path(entry), headers=headers(hass, entry))
    assert response.status == 200 and await response.read() == INVENTED_PDF
    assert response.headers["Cache-Control"] == "no-store" and response.content_type == "application/pdf"
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["Content-Disposition"] == 'attachment; filename="my-verisure-contract.pdf"'
    assert calls == ["read"] and coordinator.__dict__.get("_contract_dialogue") is None
    assert "%%EOF" not in repr(management_catalog(hass, entry.entry_id)) and "%%EOF" not in caplog.text


async def test_sms_belongs_to_the_same_actor_and_unchanged_document_request(
    hass, hass_client, hass_admin_user, contract_fixture, caplog,
):
    entry, _, _, _, calls, behavior = contract_fixture
    http = await hass_client()
    current, reference = await read_challenge(http, hass, entry, behavior)
    token = await hass.auth.async_create_refresh_token(hass_admin_user, client_id="http://fixture.local")
    other = await hass_client(hass.auth.async_create_access_token(token))
    send = action("send", reference, "1")
    assert (await other.post(path(entry), headers=current, json=send)).status == 404
    assert (await other.post(path(entry), headers=current)).status == 404
    assert (await http.post(path(entry), headers=current, json=action("send", "0" * 32, "1"))).status == 404
    assert calls == ["read"]
    sent = await http.post(path(entry), headers=current, json=send)
    assert sent.status == 202 and await sent.json() == {
        "entry_id": entry.entry_id, "scope": current[SCOPE], "reference": reference, "step": "code", "phones": {},
    }
    assert calls == ["read", "sms"]
    assert (await other.post(path(entry), headers=current, json=action("verify", reference, "123456"))).status == 404
    verify = await http.post(path(entry), headers=current, json=action("verify", reference, "123456"))
    assert verify.status == 200 and await verify.read() == INVENTED_PDF
    assert (await http.post(path(entry), headers=current, json=action("verify", reference, "123456"))).status == 404
    assert calls == ["read", "sms", "verify"]
    catalog = repr(management_catalog(hass, entry.entry_id))
    for private in (reference, "••••18", "test-proof", "+34 000 000 018", "123456", "%%EOF"):
        assert private not in catalog and private not in caplog.text


async def test_missing_permissions_and_malformed_requests_fail_before_provider(
    hass, hass_client, hass_read_only_access_token, hass_client_no_auth, admin, contract_fixture,
):
    entry, coordinator, _, snapshot, calls, _ = contract_fixture
    current = headers(hass, entry)
    http = await hass_client()
    readonly = await hass_client(hass_read_only_access_token)
    no_auth = await hass_client_no_auth()
    assert (await readonly.post(path(entry), headers=current)).status == 403
    assert (await no_auth.post(path(entry), headers=current)).status == 401
    assert (await http.get(path(entry), headers=current)).status == 405
    assert (await http.post(path(entry), headers={SCOPE: "0" * 64})).status == 404
    assert (await http.post(path(entry) + "?token=0", headers=current)).status == 400
    target = "a" * 32
    for body in ({}, {"reference": []}, action("bogus", target), action("send", target, 1),
                 action("send", target, "17x"), action("verify", target, "123"), action("cancel", target, "extra")):
        assert (await http.post(path(entry), headers=current, json=body)).status == 400
    hass.config_entries.async_update_entry(entry, options={CONF_MANAGEMENT_ENABLED: False})
    assert (await http.post(path(entry), headers=current)).status == 404
    hass.config_entries.async_update_entry(entry, options={CONF_MANAGEMENT_ENABLED: True})
    snapshot["services"][-1]["generic_config"]["attributes"][0]["value"] = "ironMountain"
    assert (await http.post(path(entry), headers=current)).status == 404
    button = ContractDocumentButton(coordinator, entry)
    button.hass = hass
    button.async_set_context(Context(user_id=admin.user_id))
    with pytest.raises(HomeAssistantError):
        await button.async_press()
    assert not calls


@pytest.mark.parametrize("stage", ["read", "sms", "verify"])
async def test_timeouts_release_the_private_request(hass, hass_client, contract_fixture, stage):
    entry, coordinator, _, _, calls, behavior = contract_fixture
    http = await hass_client()
    current = headers(hass, entry)
    request = None
    if stage != "read":
        current, reference = await read_challenge(http, hass, entry, behavior)
        request = action("send", reference, "1")
        if stage == "verify":
            assert (await http.post(path(entry), headers=current, json=request)).status == 202
            request = action("verify", reference, "123456")
    behavior["error"] = TimeoutError("synthetic private timeout")
    response = await http.post(path(entry), headers=current, json=request)
    assert response.status == 404 and response.headers["Cache-Control"] == "no-store"
    assert "synthetic private timeout" not in await response.text()
    assert calls[-1] == stage and coordinator.__dict__.get("_contract_dialogue") is None


@pytest.mark.parametrize("packet, status", [
    ({"data": {DOCUMENT: {"data": None}}}, 204), ({"data": {DOCUMENT: {"data": ""}}}, 204),
    ({"data": {DOCUMENT: {"data": "https://example.test/contract"}}}, 404),
    ({"data": {DOCUMENT: None}}, 404), (challenge(DOCUMENT, auth_type="OTP-DEVICE"), 409),
    (challenge(DOCUMENT, auth_type="OTP-BIOMET"), 409), (challenge("xSOther"), 404),
    (challenge(DOCUMENT, code="10003"), 404), (challenge(DOCUMENT, **{"auth-otp-hash": None}), 409), ([], 404),
])
async def test_empty_unsupported_or_malformed_reads_have_terminal_results(hass, hass_client, contract_fixture, packet, status):
    entry, coordinator, _, _, calls, behavior = contract_fixture
    behavior["document"] = packet
    http = await hass_client()
    response = await http.post(path(entry), headers=headers(hass, entry))
    assert response.status == status and response.headers["Cache-Control"] == "no-store"
    assert coordinator.__dict__.get("_contract_dialogue") is None and calls == ["read"]


@pytest.mark.parametrize("mode", ["rejected_sms", "paused_sms", "invalid_ack", "rechallenged", "cancel", "expiry"])
async def test_ambiguous_or_abandoned_sms_never_downloads(hass, hass_client, contract_fixture, mode):
    entry, coordinator, _, _, calls, behavior = contract_fixture
    http = await hass_client()
    current, reference = await read_challenge(http, hass, entry, behavior)
    dialogue = coordinator._contract_dialogue
    send = action("send", reference, "1")
    if mode == "cancel":
        assert (await http.post(path(entry), headers=current, json=action("cancel", reference))).status == 204
        result = await http.post(path(entry), headers=current, json=send)
        assert result.status == 404 and calls == ["read"]
    elif mode == "expiry":
        dialogue._clock = lambda: dialogue.request.scope.deadline
        assert (await http.post(path(entry), headers=current, json=send)).status == 404
        assert calls == ["read"]
    elif mode == "rechallenged":
        assert (await http.post(path(entry), headers=current, json=send)).status == 202
        behavior["verify"] = CHALLENGE
        result = await http.post(path(entry), headers=current, json=action("verify", reference, "123456"))
        assert result.status == 404 and calls == ["read", "sms", "verify"]
    else:
        if mode == "paused_sms":
            behavior["error"] = MyVerisureServiceBlockedError("paused")
        else:
            behavior["sms"] = {"data": {SMS: {"res": "KO"} if mode == "rejected_sms" else None}}
        result = await http.post(path(entry), headers=current, json=send)
        assert result.status == (503 if mode == "paused_sms" else 404) and calls == ["read", "sms"]
    assert dialogue.verification is None and coordinator.__dict__.get("_contract_dialogue") is None


@pytest.mark.parametrize("revoked", ["owner", "session", "device", "actor", "cancel"])
async def test_late_revocation_or_cancellation_prevents_pdf_release(
    hass, hass_client, hass_admin_user, contract_fixture, revoked,
):
    entry, coordinator, session, snapshot, calls, behavior = contract_fixture
    http = await hass_client()
    current, reference = await read_challenge(http, hass, entry, behavior)
    assert (await http.post(path(entry), headers=current, json=action("send", reference, "1"))).status == 202
    started, release = asyncio.Event(), asyncio.Event()

    async def hook():
        started.set()
        await release.wait()

    behavior["hook"] = hook
    verify = action("verify", reference, "123456")
    pending = asyncio.create_task(http.post(path(entry), headers=current, json=verify))
    try:
        await asyncio.wait_for(started.wait(), timeout=5)
        assert (await http.post(path(entry), headers=current, json=verify)).status == 404
        if revoked == "owner":
            snapshot["role"] = "MEMBER"
        elif revoked == "session":
            coordinator.get_session_hash.return_value = session.hash_token = "another-session"
        elif revoked == "device":
            registry = dr.async_get(hass)
            device = registry.async_get_device(identifiers={(DOMAIN, entry.entry_id)})
            assert device is not None
            registry.async_update_device(device.id, disabled_by=dr.DeviceEntryDisabler.USER)
        elif revoked == "actor":
            hass_admin_user.is_active = False
        else:
            assert (await http.post(path(entry), headers=current, json=action("cancel", reference))).status == 204
    finally:
        release.set()
    answer = await pending
    assert answer.status == 404 and INVENTED_PDF not in await answer.read()
    assert calls == ["read", "sms", "verify"]
