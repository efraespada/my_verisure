"""Private visit lifetime and read/write SMS use independent invented provider state."""

import asyncio
from copy import deepcopy
from unittest.mock import AsyncMock

import pytest

from custom_components.my_verisure.core.api.protected_visits_client import ProtectedVisitsClient
from custom_components.my_verisure.core.application.management import ManagementError
from custom_components.my_verisure.core.application.exceptions import (
    MyVerisureAuthenticationError, MyVerisureServiceBlockedError,
)
from custom_components.my_verisure.core.application.protected_visits import (
    VisitAuthority, VisitInterventionRequired, VisitRoster,
    VisitRequest, VisitVerification, VisitVerificationRequired, VisitWriteAccepted,
)
from custom_components.my_verisure.core.application.visit_dialogue import VisitDialogue
from .test_private_visits import capacity, change, context, packet, raw, scope, snapshot
from .test_protected_visits_client import challenge


class InventedVisits:
    """The provider owns current state; dialogue builders do not produce the oracle."""

    def __init__(self):
        self.ctx, self.now = context(), [20.0]
        self.owner = VisitAuthority()
        self.scope = self.owner.open(self.ctx, "invented-session", now=20)
        self.dialogue = VisitDialogue(self.scope, clock=lambda: self.now[0])
        self.current = raw()
        self.slots = [{"date": "2027-01-09", "slot": "9-13"}]
        self.calls, self.verify_packets = [], []
        self.blocks = {}
        self.native = set()
        self.accepted = 0
        self.packet = None
        self.overrides = {}
        self.client = ProtectedVisitsClient(self.wire, lambda: self.now[0])
        self.before_write = AsyncMock(side_effect=self.claim)

    def guard(self):
        self.owner.require(self.scope, self.ctx, "invented-session", now=self.now[0])
        self.dialogue.require_live()

    async def claim(self, request):
        self.guard()
        self.owner.claim(request.scope, self.ctx, "invented-session", now=self.now[0])

    async def wire(self, query, values, *, security, deadline, guard):
        guard()
        packet = self.packet
        phase = packet.phase
        self.calls.append((phase, query.root, deepcopy(values), security))
        if query.root == "xSSendOtp":
            return {"data": {query.root: {"res": "OK"}}}
        if security is None and (self.blocks.get(phase, 0) > 0 or phase in self.native):
            self.blocks[phase] = max(0, self.blocks.get(phase, 0) - 1)
            return challenge(packet, **({"auth-type": "OTP-DEVICE"} if phase in self.native else {}))
        if phase in self.overrides:
            result = self.overrides[phase]
            result = await result() if callable(result) else result
            if isinstance(result, BaseException):
                raise result
            return result
        if query.root == "xSListAppointment":
            body = {"res": "OK", "maintenances": [] if self.current is None else [deepcopy(self.current)]}
        elif query.root == "xSAppointmentCapacity":
            body = {"res": "OK", "maintenance": {"highPrio": deepcopy(self.slots), "lowPrio": []}}
        else:
            assert query.root in ("xSScheduleAppointment", "xSCancelAppointment")
            assert values["maintenanceId"] == "invented-visit"
            if query.root == "xSScheduleAppointment":
                assert values["date"] == "2027-01-09" and values["slot"] == "9-13"
                self.current.update(date="2027-01-09", slot="09:00 - 13:00")
            else:
                assert values["reason"] == "dontWant"
                self.current.update(date=None, slot=None)
            self.accepted += 1
            body = {"res": "OK"}
        return {"data": {query.root: body}}

    async def visit_request(self, context, packet, guard):
        assert context is self.ctx
        self.packet = packet
        return await self.client.request(packet, guard)

    async def visit_send_sms(self, context, packet, proof, choice, guard):
        self.packet = packet
        await self.client.send_sms(packet, proof, choice, guard)

    async def visit_verify(self, context, packet, proof, code, guard):
        self.packet = packet
        self.verify_packets.append(packet)
        return await self.client.verify(packet, proof, code, guard)

    async def step(self, command, value=None):
        await self.dialogue.execute(command, self.ctx, self, self.guard, self.before_write, value)

    async def review(self, *, cancel=False):
        await self.step("read")
        if cancel:
            await self.step("prepare_cancel", {"visit": "invented-visit", "reason": "dontWant"})
        else:
            await self.step("capacity", {"visit": "invented-visit", "date_from": "2027-01-09"})
            await self.step("prepare_schedule", "0")
        assert self.dialogue.state == "review" and self.accepted == 0

    async def resume(self, value="012345"):
        assert self.dialogue.state == "phone"
        await self.step("send", "0")
        assert self.dialogue.state == "code"
        await self.step("verify", value)


@pytest.mark.parametrize("cancel", [False, True])
async def test_review_is_local_then_fresh_queries_one_write_and_readback(cancel):
    p = InventedVisits()
    await p.review(cancel=cancel)
    before = len(p.calls)
    await p.step("confirm", True)
    assert p.dialogue.confirmed and p.dialogue.changed and p.dialogue.accepted
    assert p.accepted == 1 and p.dialogue.state == "confirmed"
    assert [c[0] for c in p.calls[before:]] == (["preflight", "write", "readback"] if cancel else ["preflight", "preflight_slots", "write", "readback"])
    assert p.dialogue.collection is p.dialogue.edit is p.dialogue.pending is None
    p.before_write.assert_awaited_once()


@pytest.mark.parametrize("phase", ["read", "capacity", "preflight", "preflight_slots", "write", "readback"])
async def test_each_phase_can_pause_for_its_own_sms_without_automatic_send(phase):
    p = InventedVisits()
    p.blocks[phase] = 1
    await p.step("read")
    if p.dialogue.state == "phone":
        await p.resume()
    await p.step("capacity", {"visit": "invented-visit", "date_from": "2027-01-09"})
    if p.dialogue.state == "phone":
        await p.resume()
    await p.step("prepare_schedule", "0")
    await p.step("confirm", True)
    if p.dialogue.state == "phone":
        original = p.dialogue.pending
        assert original.phase == phase
        assert not any(c[1] == "xSSendOtp" for c in p.calls)
        await p.resume()
        assert p.verify_packets[-1] is original
    assert p.dialogue.confirmed and p.accepted == 1
    assert len([c for c in p.calls if c[1] == "xSSendOtp"]) == 1


async def test_nested_read_uses_two_private_codes_in_one_uninterrupted_fresh_chain():
    p = InventedVisits()
    await p.review()
    p.blocks["write"] = 1
    await p.step("confirm", True)
    original = p.dialogue.pending
    await p.step("send", "0")
    p.blocks["preflight"] = 1
    p.blocks["preflight_slots"] = 1
    await p.step("verify", "012345")
    assert p.dialogue.state == "phone" and p.dialogue.pending.phase == "preflight"
    assert p.accepted == 0 and not p.verify_packets
    # Both proof requests have acknowledged SMS. Only private current-call inputs
    # may bridge the fresh read and the original write; no original code is kept.
    await p.resume({"code": "112233", "write_code": "012345"})
    assert p.dialogue.state == "phone" and p.dialogue.pending.phase == "preflight_slots"
    assert p.accepted == 0 and original not in p.verify_packets
    await p.resume({"code": "445566", "write_code": "012345"})
    assert p.dialogue.confirmed and p.accepted == 1
    assert p.verify_packets[-1] is original
    assert "012345" not in repr(p.dialogue.__dict__)


async def test_nested_read_cannot_publish_a_second_human_wait_without_fresh_admission():
    p = InventedVisits()
    await p.review()
    p.blocks["write"] = 1
    await p.step("confirm", True)
    await p.step("send", "0")
    p.blocks["preflight"] = 1
    await p.step("verify", "012345")
    with pytest.raises(ManagementError):
        # A scalar read code cannot authorize a later, separate original-code
        # screen. The exact two-code continuation is tested independently above.
        await p.resume("112233")
        p.current["date"] = "2027-01-08"
        await p.step("verify", "012345")
    assert p.accepted == 0


@pytest.mark.parametrize("phase", ["preflight", "preflight_slots", "readback"])
async def test_native_proof_closes_private_material_without_fallback(phase):
    p = InventedVisits()
    await p.review()
    p.native.add(phase)
    with pytest.raises(VisitInterventionRequired):
        await p.step("confirm", True)
    assert p.dialogue.state == "intervention_required"
    assert p.dialogue.collection is p.dialogue.selected is p.dialogue.verification is None
    assert p.accepted == (1 if phase == "readback" else 0)
    assert not any(c[1] == "xSSendOtp" for c in p.calls)


@pytest.mark.parametrize("when", ["before", "during-write-sms", "slot-disappeared"])
async def test_changed_visit_or_offer_stops_without_an_accepted_write(when):
    p = InventedVisits()
    await p.review()
    if when == "before":
        p.current["duration"] = 0
    else:
        p.blocks["write"] = 1
        await p.step("confirm", True)
        await p.step("send", "0")
        if when == "during-write-sms":
            p.current["date"] = "2027-01-08"
        else:
            p.slots = []
    with pytest.raises(ManagementError):
        await p.step("confirm", True) if when == "before" else await p.step("verify", "012345")
    assert p.accepted == 0 and p.dialogue.reason == "conflict"
    assert p.dialogue.state == "unconfirmed" and p.dialogue._held_write is None


async def test_readback_failure_retains_acceptance_and_never_resubmits():
    p = InventedVisits()
    await p.review()
    p.overrides["readback"] = TimeoutError("PRIVATE")
    with pytest.raises(ManagementError):
        await p.step("confirm", True)
    assert p.accepted == 1 and p.dialogue.accepted and not p.dialogue.confirmed
    assert p.dialogue.reason == "readback_unconfirmed"
    with pytest.raises(ManagementError):
        await p.step("confirm", True)
    assert p.accepted == 1


async def test_closing_while_provider_is_running_cannot_republish_private_results():
    p = InventedVisits()
    started, release = asyncio.Event(), asyncio.Event()
    async def later():
        started.set()
        await release.wait()
        return {"data": {"xSListAppointment": {"res": "OK", "maintenances": [raw()]}}}
    p.overrides["read"] = later
    task = asyncio.create_task(p.step("read"))
    await started.wait()
    with pytest.raises(ManagementError):
        await p.step("read")
    assert p.dialogue.busy
    p.dialogue.close()
    release.set()
    with pytest.raises(ManagementError):
        await task
    assert p.dialogue.state == "closed" and p.dialogue.collection is None


def test_scope_and_empty_offer_projection_are_explicit():
    with pytest.raises(ManagementError):
        VisitDialogue(None)
    assert InventedVisits().dialogue.offers() == ()


@pytest.mark.parametrize("command,value", [
    ("other", None), ("capacity", None), ("capacity", {}), ("capacity", {"visit": 1, "date_from": "2027-01-09"}),
    ("capacity", {"visit": "other", "date_from": "2027-01-09"}),
    ("prepare_cancel", {"visit": "invented-visit", "reason": None}),
    ("prepare_cancel", {"visit": "invented-visit", "reason": "other"}),
])
async def test_invalid_selection_or_reason_stays_local_and_preserves_current_view(command, value):
    p = InventedVisits()
    await p.step("read")
    before = len(p.calls)
    with pytest.raises(ManagementError):
        await p.step(command, value)
    assert len(p.calls) == before and p.dialogue.state == "view"


@pytest.mark.parametrize("case", ["unknown", "suspended"])
async def test_unavailable_or_uneditable_visit_is_not_an_empty_or_manageable_case(case):
    p = InventedVisits()
    if case == "unknown":
        p.overrides["read"] = {"data": {"xSListAppointment": {"res": "OK", "maintenances": None}}}
    else:
        p.current["suspended"] = None
    await p.step("read")
    with pytest.raises(ManagementError):
        await p.step("capacity", {"visit": "invented-visit", "date_from": "2027-01-09"})
    assert len(p.calls) == 1


@pytest.mark.parametrize("value", [None, "-1", "00", "999", "x", False])
async def test_invalid_offer_and_confirmation_never_book(value):
    p = InventedVisits()
    await p.step("read")
    await p.step("capacity", {"visit": "invented-visit", "date_from": "2027-01-09"})
    before = len(p.calls)
    with pytest.raises(ManagementError):
        await p.step("prepare_schedule", value)
    await p.step("prepare_schedule", "0")
    with pytest.raises(ManagementError):
        await p.step("confirm", False)
    assert p.accepted == 0 and len(p.calls) == before
    await p.step("back")
    assert p.dialogue.state == "view" and p.dialogue.capacity is None
    await p.step("read")
    assert p.dialogue.state == "view"


@pytest.mark.parametrize("cancel", [False, True])
async def test_already_requested_state_uses_one_preflight_without_a_write(cancel):
    p = InventedVisits()
    p.current.update(date=None, slot=None) if cancel else p.current.update(date="2027-01-09")
    await p.review(cancel=cancel)
    before = len(p.calls)
    await p.step("confirm", True)
    assert p.dialogue.confirmed and not p.dialogue.changed and not p.dialogue.accepted
    assert p.accepted == 0 and [c[0] for c in p.calls[before:]] == ["preflight"]


@pytest.mark.parametrize("case", ["not-typed", "foreign-scope", "wrong-read-type", "wrong-write-type", "wrong-capacity-type", "foreign-capacity-resource", "foreign-capacity-date"])
async def test_foreign_or_wrong_phase_provider_results_cannot_publish_or_confirm(case):
    p = InventedVisits()
    async def wrong(ctx, request, guard):
        if case == "not-typed": return None
        if case == "foreign-scope": return VisitRoster(scope(), (snapshot(),))
        if case == "wrong-read-type": return VisitWriteAccepted(request.scope)
        if case == "wrong-write-type" or case == "wrong-capacity-type": return VisitRoster(request.scope, (snapshot(),))
        if case == "foreign-capacity-resource": return capacity(request.scope, snapshot(id="other"))
        from dataclasses import replace
        return replace(capacity(request.scope), date_from="2027-01-10")
    if case in ("wrong-write-type", "wrong-capacity-type", "foreign-capacity-resource", "foreign-capacity-date"):
        await p.review()
        original = p.visit_request
        async def route(ctx, request, guard):
            target = "write" if case == "wrong-write-type" else "preflight_slots"
            return await wrong(ctx, request, guard) if request.phase == target else await original(ctx, request, guard)
        p.visit_request = route
        command, value = "confirm", True
    else:
        p.visit_request = wrong
        command, value = "read", None
    with pytest.raises(ManagementError):
        await p.step(command, value)
    assert not p.dialogue.confirmed and p.dialogue.collection is None and p.accepted == 0


async def test_unchanged_readback_is_unconfirmed_after_one_accepted_write():
    p = InventedVisits()
    await p.review()
    p.overrides["readback"] = {"data": {"xSListAppointment": {"res": "OK", "maintenances": [raw()]}}}
    with pytest.raises(ManagementError):
        await p.step("confirm", True)
    assert p.accepted == 1 and p.dialogue.reason == "readback_unconfirmed"


async def test_missing_ack_from_a_port_never_enters_code_state():
    p = InventedVisits()
    p.blocks["read"] = 1
    await p.step("read")
    p.visit_send_sms = AsyncMock()
    with pytest.raises(ManagementError):
        await p.step("send", "0")
    assert p.dialogue.state == "unconfirmed" and p.dialogue.verification is None


@pytest.mark.parametrize("error", [MyVerisureAuthenticationError("invented"), MyVerisureServiceBlockedError("invented"), asyncio.CancelledError()])
async def test_authentication_pause_and_cancellation_clear_private_references(error):
    p = InventedVisits()
    p.overrides["read"] = error
    with pytest.raises(type(error)):
        await p.step("read")
    assert p.dialogue.state == "unconfirmed" and p.dialogue.collection is None


async def test_late_foreign_proof_and_rechallenge_cannot_publish_destinations_or_resend():
    for late in (True, False):
        p = InventedVisits()
        proof = VisitVerification.open(VisitRequest(p.scope, "read"), challenge(packet())["errors"][0]["data"], now=20)
        if late:
            async def missing(ctx, request, guard):
                p.dialogue.pending = None
                raise VisitVerificationRequired(proof)
            p.visit_request = missing
            command, value = "read", None
        else:
            p.blocks["read"] = 1
            await p.step("read")
            await p.step("send", "0")
            p.visit_verify = AsyncMock(side_effect=VisitVerificationRequired(proof))
            command, value = "verify", "012345"
        with pytest.raises(ManagementError):
            await p.step(command, value)
        assert p.dialogue.verification is None and proof._request is None


async def test_foreign_request_proof_is_rejected_before_phone_choices_are_published():
    p = InventedVisits()
    proof = VisitVerification.open(VisitRequest(p.scope, "read"), challenge(packet())["errors"][0]["data"], now=20)
    p.visit_request = AsyncMock(side_effect=VisitVerificationRequired(proof))
    with pytest.raises(ManagementError):
        await p.step("read")
    assert p.dialogue.verification is None and proof.choices == {}


async def test_altered_intent_cannot_borrow_the_original_write_proof():
    p = InventedVisits()
    await p.review()
    p.blocks["write"] = 1
    await p.step("confirm", True)
    await p.step("send", "0")
    p.dialogue.edit = change(p.scope, date="2027-01-10")
    p.slots = [{"date": "2027-01-10", "slot": "9-13"}]
    with pytest.raises(ManagementError):
        await p.step("verify", "012345")
    assert p.accepted == 0 and p.dialogue.reason == "conflict"


async def test_replayed_accepted_write_or_missing_original_code_cannot_reach_a_port():
    p = InventedVisits()
    request = VisitRequest(p.scope, "write", change(p.scope), snapshot(), capacity(p.scope))
    proof = VisitVerification.open(request, challenge(request)["errors"][0]["data"], now=20)
    with pytest.raises(ManagementError):
        await p.dialogue._verify_write(request, proof, None, p.ctx, p, p.guard, p.before_write)
    p.dialogue.accepted = True
    with pytest.raises(ManagementError):
        await p.dialogue._drive(request, p.ctx, p, p.guard, p.before_write)
    assert not p.calls


@pytest.mark.parametrize("value", [None, "other", 0])
async def test_invalid_phone_and_code_are_local_and_do_not_consume_a_live_challenge(value):
    p = InventedVisits()
    p.blocks["read"] = 1
    await p.step("read")
    with pytest.raises(ManagementError):
        await p.step("send", value)
    assert p.dialogue.state == "phone" and len(p.calls) == 1
    await p.step("send", "0")
    with pytest.raises(ManagementError):
        await p.step("verify", value)
    assert p.dialogue.state == "code" and len(p.calls) == 2
