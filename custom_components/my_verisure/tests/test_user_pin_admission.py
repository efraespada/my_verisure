"""Private PIN admission never publishes a roster or exposes an ordinary action."""

# flake8: noqa: F811

import asyncio
from copy import deepcopy
from types import SimpleNamespace

from homeassistant.config_entries import ConfigEntryState
import pytest

from custom_components.my_verisure.core.application.exceptions import MyVerisureAuthenticationError, MyVerisureError
from custom_components.my_verisure.core.application.management import ManagementError
from custom_components.my_verisure.core.application.protected_user_pin import (
    PinProtocol, PinUserCollection, UserPinRequest, UserPinStatusLease, UserPinVerification, UserPinVerificationRequired,
)
from custom_components.my_verisure.core.application.protected_user_pin_port import UserPinRepository
from custom_components.my_verisure.core.application.user_pin import UserPinDispatch, PinStatus
from custom_components.my_verisure.core.application.user_pin_dialogue import UserPinDialogue
from custom_components.my_verisure.core.tests.unit.test_protected_user_pin import RAW, original, edit
from custom_components.my_verisure.diagnostics import async_get_config_entry_diagnostics
from custom_components.my_verisure.management_websocket import management_catalog
from custom_components.my_verisure.tests.test_management_services import installation  # noqa: F401


def grant(coordinator):
    coordinator.data["detailed_installation"]["installation"]["panel"] = "SDVECU"
    coordinator._async_ensure_installation_context.return_value = ("SDVECU", "permissions")


def roster():
    return PinUserCollection.parse(PinProtocol.DEFAULT, [RAW])


async def test_dialogue_serializes_entire_chain_once_without_publishing_private_data(hass, installation):
    entry, _, coordinator, client = installation
    grant(coordinator)
    d = UserPinDialogue(coordinator.open_user_pin_scope(), "change")
    client.user_pin_request.return_value = roster()
    await coordinator.async_user_pin_dialogue(d, "read")
    coordinator.async_login.reset_mock()
    before = deepcopy(coordinator.data), deepcopy(dict(entry.options))
    phases = []
    async def execute(context, packet, guard):
        assert coordinator._get_operation_state().lock.locked()
        guard(); phases.append(packet.phase)
        return UserPinDispatch(None, True) if packet.phase == "write" else roster()
    client.user_pin_request.side_effect = execute
    await coordinator.async_user_pin_dialogue(d, "change", {"user": RAW["idUser"], "pin": "0427"})
    coordinator.async_login.assert_awaited_once()
    assert phases == ["preflight", "write", "readback"] and d.state == "operation_confirmed"
    assert coordinator.user_pin_form_generation() == 1 and (coordinator.data, entry.options) == before
    assert not coordinator._get_operation_state().lock.locked()


@pytest.mark.parametrize("loss", ["login", "session", "role", "runtime"])
async def test_dialogue_closes_on_scope_or_login_loss_before_wire(hass, installation, loss):
    entry, _, coordinator, client = installation
    grant(coordinator)
    d = UserPinDialogue(coordinator.open_user_pin_scope(), "read")
    if loss == "login": coordinator.async_login.return_value = False
    elif loss == "session": coordinator.get_session_hash.return_value = "other"
    elif loss == "role": coordinator.data["detailed_installation"]["installation"]["role"] = "USER"
    else: entry.runtime_data = None
    with pytest.raises(MyVerisureError): await coordinator.async_user_pin_dialogue(d, "read")
    assert d.state == "closed"
    client.user_pin_request.assert_not_awaited()


async def test_dialogue_busy_and_invalid_call_do_not_disrupt_the_current_form(hass, installation):
    _, _, coordinator, client = installation
    grant(coordinator)
    with pytest.raises(ManagementError): await coordinator.async_user_pin_dialogue(None, "read")
    d = UserPinDialogue(coordinator.open_user_pin_scope(), "read")
    async with coordinator._get_operation_state().lock:
        with pytest.raises(ManagementError): await coordinator.async_user_pin_dialogue(d, "read")
    assert d.state == "new"
    client.user_pin_request.assert_not_awaited()


async def test_dialogue_releases_lock_for_acknowledged_sms_then_resumes_same_packet(hass, installation):
    _, _, coordinator, client = installation
    grant(coordinator)
    d = UserPinDialogue(coordinator.open_user_pin_scope(), "read")
    async def blocked(context, packet, guard):
        assert coordinator._get_operation_state().lock.locked()
        raise UserPinVerificationRequired(UserPinVerification.open(packet, {
            "auth-type": "otp", "auth-code": "10001", "auth-otp-hash": "synthetic-hash",
            "auth-phones": [{"id": 7, "phone": "******01"}]}, now=hass.loop.time()))
    client.user_pin_request.side_effect = blocked
    await coordinator.async_user_pin_dialogue(d, "read")
    packet = d.pending
    assert d.state == "phone" and not coordinator._get_operation_state().lock.locked()
    async def send(context, request, proof, choice, guard):
        guard(); assert request is packet
        proof.start_send(request, choice, now=hass.loop.time()); proof.mark_sent(request, now=hass.loop.time())
    client.user_pin_send_sms.side_effect = send
    await coordinator.async_user_pin_dialogue(d, "send", "0")
    assert d.state == "code" and not coordinator._get_operation_state().lock.locked()
    client.user_pin_verify.return_value = roster()
    await coordinator.async_user_pin_dialogue(d, "verify", "012345")
    assert d.state == "view" and client.user_pin_verify.await_args.args[1] is packet


async def test_opening_scope_and_private_read_are_local_until_explicit_request(hass, installation):
    entry, _, coordinator, client = installation
    grant(coordinator)
    before = deepcopy(dict(entry.data)), deepcopy(dict(entry.options)), deepcopy(coordinator.data)
    scope = coordinator.open_user_pin_scope()
    client.user_pin_request.assert_not_awaited()
    client.user_pin_request.return_value = roster()
    result = await coordinator.async_user_pin_call(UserPinRequest(scope, "read"))
    assert isinstance(result, PinUserCollection)
    assert coordinator.composition_root.get.call_args.args == (UserPinRepository,)
    public = repr(management_catalog(hass, entry.entry_id)) + repr(hass.states.async_all())
    public += repr(await async_get_config_entry_diagnostics(hass, entry))
    assert "synthetic-login" not in public and "example.invalid" not in public
    assert "user_pin" not in management_catalog(hass, entry.entry_id)["selected"]["private_actions"]
    assert not hass.services.has_service("my_verisure", "user_pin_request")
    assert (entry.data, entry.options, coordinator.data) == before
    coordinator.release_user_pin_scope(scope)
    coordinator.release_user_pin_scope(scope)
    with pytest.raises(ManagementError):
        coordinator.require_user_pin_scope(scope)


@pytest.mark.parametrize("loss", ["management", "role", "stale", "panel", "caps", "installation",
    "runtime", "state", "domain", "closing"])
async def test_every_current_entry_authority_boundary_denies_before_provider_access(hass, installation, loss):
    entry, _, coordinator, client = installation
    grant(coordinator)
    scope = coordinator.open_user_pin_scope()
    request = UserPinRequest(scope, "read")
    detail = coordinator.data["detailed_installation"]["installation"]
    if loss == "management":
        hass.config_entries.async_update_entry(entry, options={"management_enabled": False})
    elif loss == "role":
        detail["role"] = "USER"
    elif loss == "stale":
        coordinator.last_update_success = False
    elif loss == "panel":
        detail["panel"] = "SDVFAST"
    elif loss == "caps":
        detail["capabilities"] = ""
    elif loss == "installation":
        coordinator.installation_id = "other"
    elif loss == "runtime":
        entry.runtime_data = None
    elif loss == "state":
        entry._async_set_state(hass, ConfigEntryState.NOT_LOADED, None)
    elif loss == "domain":
        coordinator.config_entry = SimpleNamespace(domain="foreign", entry_id=entry.entry_id)
    else:
        coordinator._closing = True
    with pytest.raises(MyVerisureError):
        await coordinator.async_user_pin_call(request)
    client.user_pin_request.assert_not_awaited()


@pytest.mark.parametrize("loss", ["session", "role", "runtime", "closing"])
async def test_late_provider_result_is_not_delivered_after_authority_loss(hass, installation, loss):
    entry, _, coordinator, client = installation
    grant(coordinator)
    request = UserPinRequest(coordinator.open_user_pin_scope(), "read")
    async def execute(*args):
        if loss == "session":
            coordinator.get_session_hash.return_value = "other"
        elif loss == "role":
            coordinator.data["detailed_installation"]["installation"]["role"] = "USER"
        elif loss == "runtime":
            entry.runtime_data = None
        else:
            coordinator._closing = True
        return roster()
    client.user_pin_request.side_effect = execute
    with pytest.raises(ManagementError):
        await coordinator.async_user_pin_call(request)


async def test_dispatch_reserves_its_scope_and_revokes_a_competing_old_form(hass, installation):
    _, _, coordinator, client = installation
    grant(coordinator)
    own = coordinator.open_user_pin_scope()
    other = coordinator.open_user_pin_scope()
    request = UserPinRequest(own, "write", edit(PinProtocol.DEFAULT), original(PinProtocol.DEFAULT))
    client.user_pin_request.return_value = UserPinDispatch("synthetic-status", False)
    await coordinator.async_user_pin_call(request)
    assert coordinator.user_pin_form_generation() == 1
    coordinator.require_user_pin_scope(own)
    with pytest.raises(ManagementError):
        coordinator.require_user_pin_scope(other)
    poll = UserPinRequest(own, "status", request.edit,
                          status=UserPinStatusLease(request, client.user_pin_request.return_value), counter=1)
    client.user_pin_request.return_value = PinStatus.COMPLETED
    assert await coordinator.async_user_pin_call(poll) is PinStatus.COMPLETED
    assert coordinator.user_pin_form_generation() == 1


async def test_sms_steps_use_only_the_original_private_port_and_packet(hass, installation):
    _, _, coordinator, client = installation
    grant(coordinator)
    request = UserPinRequest(coordinator.open_user_pin_scope(), "read")
    verification = UserPinVerification.open(request, {"auth-type": "otp", "auth-code": "10001",
        "auth-otp-hash": "synthetic-hash", "auth-phones": [{"id": 7, "phone": "******01"}]}, now=hass.loop.time())
    client.user_pin_verify.return_value = roster()
    await coordinator.async_user_pin_call(request, step="send", verification=verification, value="0")
    await coordinator.async_user_pin_call(request, step="verify", verification=verification, value="012345")
    assert client.user_pin_send_sms.await_args.args[1:4] == (request, verification, "0")
    assert client.user_pin_verify.await_args.args[1:4] == (request, verification, "012345")


@pytest.mark.parametrize("reply", [None, {}, True, PinStatus.COMPLETED, UserPinDispatch(None, True),
    PinUserCollection(PinProtocol.DEVICES, ())])
async def test_wrong_reply_type_or_protocol_never_becomes_a_private_roster(hass, installation, reply):
    _, _, coordinator, client = installation
    grant(coordinator)
    request = UserPinRequest(coordinator.open_user_pin_scope(), "read")
    client.user_pin_request.return_value = reply
    with pytest.raises(ManagementError):
        await coordinator.async_user_pin_call(request)


async def test_invalid_steps_login_denial_and_a_busy_duplicate_make_no_extra_call(hass, installation):
    _, _, coordinator, client = installation
    grant(coordinator)
    request = UserPinRequest(coordinator.open_user_pin_scope(), "read")
    for candidate, kwargs in [(None, {}), (request, {"step": "other"}), (request, {"step": "send"})]:
        with pytest.raises(ManagementError):
            await coordinator.async_user_pin_call(candidate, **kwargs)
    coordinator.async_login.return_value = False
    with pytest.raises(MyVerisureAuthenticationError):
        await coordinator.async_user_pin_call(request)
    coordinator.async_login.return_value = True
    entered, resume = asyncio.Event(), asyncio.Event()
    async def wait(*args):
        entered.set()
        await resume.wait()
        return roster()
    client.user_pin_request.side_effect = wait
    task = asyncio.create_task(coordinator.async_user_pin_call(request))
    try:
        await asyncio.wait_for(entered.wait(), 5)
        with pytest.raises(ManagementError):
            await coordinator.async_user_pin_call(request)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        assert not coordinator._get_operation_state().lock.locked()
    finally:
        resume.set()
        if not task.done():
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
    assert client.user_pin_request.await_count == 1
