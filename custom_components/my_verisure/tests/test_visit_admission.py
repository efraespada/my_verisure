"""Private visit HA owner admission and local review, using invented cases only."""

# flake8: noqa: F811
from copy import deepcopy
from unittest.mock import AsyncMock

import pytest

from custom_components.my_verisure.core.application.exceptions import MyVerisureError
from custom_components.my_verisure.core.application.management import ManagementError
from custom_components.my_verisure.core.application.protected_visits import (
    VisitCapacity, VisitRoster, VisitVerification, VisitVerificationRequired, VisitWriteAccepted,
)
from custom_components.my_verisure.core.application.visit_dialogue import VisitDialogue
from custom_components.my_verisure.core.tests.unit.test_private_visits import raw
from custom_components.my_verisure.management_websocket import management_catalog
from custom_components.my_verisure.tests.test_management_services import installation  # noqa:F401


def prepare(coordinator, client):
    coordinator.data["detailed_installation"]["installation"]["services"].append({"id_service": "67", "active": True, "visible": True})
    current = raw()
    async def reply(context, packet, guard):
        assert coordinator._get_operation_state().lock.locked()
        guard()
        if packet.phase == "write":
            if packet.root == "xSCancelAppointment":
                current.update(date=None, slot=None)
            else:
                current.update(date="2027-01-09", slot="09:00 - 13:00")
            return VisitWriteAccepted(packet.scope)
        if packet.phase in ("capacity", "preflight_slots"):
            return VisitCapacity.parse(packet.scope, packet.original, packet.variables["dateFrom"], {"res": "OK", "maintenance": {"highPrio": [{"date": "2027-01-09", "slot": "9-13"}], "lowPrio": []}})
        return VisitRoster.parse(packet.scope, {"res": "OK", "maintenances": [deepcopy(current)]})
    client.visit_request = AsyncMock(side_effect=reply)
    client.visit_send_sms = AsyncMock()
    client.visit_verify = AsyncMock(side_effect=reply)
    return VisitDialogue(coordinator.open_visit_scope(), clock=coordinator.hass.loop.time)


async def test_scope_and_review_are_local_then_one_login_and_lock_per_remote_chain(hass, installation):
    entry, _, c, client = installation
    d = prepare(c, client)
    before = deepcopy(c.data), dict(entry.options)
    client.visit_request.assert_not_awaited()
    await c.async_visit_dialogue(d, "read")
    await c.async_visit_dialogue(d, "capacity", {"visit": "invented-visit", "date_from": "2027-01-09"})
    assert c.async_login.await_count == 2
    await c.async_visit_dialogue(d, "prepare_schedule", "0")
    assert c.async_login.await_count == 2
    other = c.open_visit_scope()
    await c.async_visit_dialogue(d, "confirm", True)
    assert d.confirmed and d.changed and c.async_login.await_count == 3
    assert [call.args[1].phase for call in client.visit_request.await_args_list] == ["read", "capacity", "preflight", "preflight_slots", "write", "readback"]
    assert not c._get_operation_state().lock.locked() and (c.data, dict(entry.options)) == before
    with pytest.raises(ManagementError):
        c.require_visit_scope(other)
    assert "invented-visit" not in repr(management_catalog(hass, entry.entry_id))
    c.release_visit_scope(d.scope)
    c.release_visit_scope(d.scope)


@pytest.mark.parametrize("loss", ["disabled", "stale", "service", "role", "session", "runtime", "login"])
async def test_scope_or_login_loss_clears_private_material_before_query(hass, installation, loss):
    entry, _, c, client = installation
    d = prepare(c, client)
    if loss == "disabled": hass.config_entries.async_update_entry(entry, options={})
    elif loss == "stale": c.last_update_success = False
    elif loss == "service": c.data["detailed_installation"]["installation"]["services"] = []
    elif loss == "role": c.data["detailed_installation"]["installation"]["role"] = "ADMIN"
    elif loss == "session": c.get_session_hash.return_value = "other"
    elif loss == "runtime": entry.runtime_data = None
    else: c.async_login.return_value = False
    with pytest.raises(MyVerisureError):
        await c.async_visit_dialogue(d, "read")
    assert d.state == "closed" and d.collection is None
    client.visit_request.assert_not_awaited()


async def test_busy_or_invalid_step_does_not_disrupt_an_existing_form(hass, installation):
    _, _, c, client = installation
    d = prepare(c, client)
    with pytest.raises(ManagementError):
        await c.async_visit_dialogue(None, "read")
    async with c._get_operation_state().lock:
        with pytest.raises(ManagementError):
            await c.async_visit_dialogue(d, "read")
    assert d.state == "new"
    await c.async_visit_dialogue(d, "read")
    assert d.state == "view"


async def test_sms_wait_releases_lock_then_exact_scoped_read_resumes(hass, installation):
    _, _, c, client = installation
    d = prepare(c, client)
    async def blocked(context, packet, guard):
        raise VisitVerificationRequired(VisitVerification.open(packet, {"auth-type": "otp", "auth-code": "10001", "auth-otp-hash": "invented-hash", "auth-phones": [{"id": 7, "phone": "******01"}]}, now=hass.loop.time()))
    client.visit_request.side_effect = blocked
    await c.async_visit_dialogue(d, "read")
    original = d.pending
    assert d.state == "phone" and not c._get_operation_state().lock.locked()
    async def send(context, packet, proof, choice, guard):
        guard()
        proof.start_send(packet, choice, now=hass.loop.time())
        proof.mark_sent(packet, now=hass.loop.time())
    async def verify(context, packet, proof, code, guard):
        guard()
        assert packet is original
        proof.start_confirmation(packet, code, now=hass.loop.time())
        return VisitRoster.parse(packet.scope, {"res": "OK", "maintenances": [raw()]})
    client.visit_send_sms.side_effect = send
    client.visit_verify.side_effect = verify
    await c.async_visit_dialogue(d, "send", "0")
    await c.async_visit_dialogue(d, "verify", "012345")
    assert d.state == "view" and c.async_login.await_count == 3
    assert not c._get_operation_state().lock.locked()
