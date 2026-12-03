"""Private visits share the existing authenticated transport, never a new login."""

# flake8: noqa: F811 -- reuse the existing fixed transport fixture.
from copy import deepcopy
import json
from time import monotonic

import pytest

from custom_components.my_verisure.core.api import management_client
from custom_components.my_verisure.core.application.exceptions import MyVerisureAuthenticationError
from custom_components.my_verisure.core.application.management import ManagementContext, ManagementError, ManagementRepository
from custom_components.my_verisure.core.application.protected_visits import (
    VisitAuthority, VisitRequest, VisitRoster, VisitVerification,
)
from custom_components.my_verisure.core.application.protected_visits_port import VisitRepository
from custom_components.my_verisure.core.dependency_injection.composition_root import build_my_verisure_composition_root
from .test_private_visits import raw
from .test_terminals_management_transport import private_wire  # noqa:F401


@pytest.fixture
def visits_wire(private_wire):
    client, _, _, _, calls, replies, manager, state = private_wire
    ctx = ManagementContext("installation-a", "SDVFAST", "caps", {"67": {}})
    authority = VisitAuthority()
    owned = authority.open(ctx, "session-a", now=monotonic())
    def guard():
        if not state["valid"]:
            raise ManagementError("Unavailable")
        authority.require(owned, ctx, manager.hash_token, now=monotonic())
    return client, ctx, owned, guard, calls, replies, manager, state


async def test_fixed_visit_read_uses_current_headers_and_safe_projection(visits_wire):
    client, ctx, owned, guard, calls, replies, _, _ = visits_wire
    replies.append({"res": "OK", "maintenances": [raw()]})
    result = await client.visit_request(ctx, VisitRequest(owned, "read"), guard)
    assert isinstance(result, VisitRoster) and result.scope is owned
    assert result.visits[0].identity == "invented-visit"
    assert calls[0][:2] == ("xSListAppointment", {"numinst": "installation-a"})
    assert calls[0][2]["panel"] == "SDVFAST" and calls[0][2]["x-capabilities"] == "caps"


async def test_sms_send_and_replay_use_one_original_request_and_current_security_header(visits_wire):
    client, ctx, owned, guard, calls, replies, _, _ = visits_wire
    request = VisitRequest(owned, "read")
    proof = VisitVerification.open(request, {"auth-type": "otp", "auth-code": "10001", "auth-otp-hash": "invented-hash", "auth-phones": [{"id": 7, "phone": "******01"}]}, now=monotonic())
    replies.extend([{"res": "OK"}, {"res": "OK", "maintenances": []}])
    await client.visit_send_sms(ctx, request, proof, "0", guard)
    result = await client.visit_verify(ctx, request, proof, "012345", guard)
    assert result.visits == ()
    assert calls[0][:2] == ("xSSendOtp", {"recordId": 7, "otpHash": "invented-hash"})
    assert json.loads(calls[1][2]["Security"])["token"] == "012345"
    with pytest.raises(ManagementError):
        await client.visit_verify(ctx, request, proof, "012345", guard)
    assert len(calls) == 2


@pytest.mark.parametrize("when", ["before", "after-pacing", "after-reply"])
async def test_actual_boundary_revocation_prevents_request_or_publication(visits_wire, monkeypatch, when):
    client, ctx, owned, guard, calls, replies, _, state = visits_wire
    if when == "before":
        state["valid"] = False
    elif when == "after-pacing":
        client._next_management_request = monotonic() + 1
        async def pause(_):
            state["valid"] = False
        monkeypatch.setattr(management_client.asyncio, "sleep", pause)
    else:
        def finish():
            state["valid"] = False
            return {"res": "OK", "maintenances": []}
        replies.append(finish)
    with pytest.raises(ManagementError):
        await client.visit_request(ctx, VisitRequest(owned, "read"), guard)
    assert len(calls) == (1 if when == "after-reply" else 0)


@pytest.mark.parametrize("change", ["installation", "permission", "session"])
async def test_actual_transport_independently_rejects_another_context(visits_wire, change):
    client, ctx, owned, _, calls, _, manager, _ = visits_wire
    if change == "installation":
        ctx = ManagementContext("other-installation", "SDVFAST", "caps", {"67": {}})
    elif change == "permission":
        ctx = ManagementContext("installation-a", "SDVFAST", "caps", {})
    else:
        manager.hash_token = "other-session"
    with pytest.raises(ManagementError):
        await client.visit_request(ctx, VisitRequest(owned, "read"), lambda: None)
    assert not calls


async def test_timeout_and_changed_session_do_not_replay(visits_wire, monkeypatch):
    import asyncio
    client, ctx, owned, guard, calls, replies, manager, _ = visits_wire
    def changed():
        manager.hash_token = "session-b"
        return {"res": "OK", "maintenances": []}
    replies.append(changed)
    with pytest.raises(MyVerisureAuthenticationError):
        await client.visit_request(ctx, VisitRequest(owned, "read"), lambda: None)
    assert len(calls) == 1
    manager.hash_token = "session-a"
    monkeypatch.setattr(management_client, "_OPERATION_SECONDS", 0.01)
    entered = []
    async def stalled(*args):
        entered.append(True)
        await asyncio.Event().wait()
    monkeypatch.setattr(client, "_execute_query_direct", stalled)
    with pytest.raises(ManagementError):
        await client.visit_request(ctx, VisitRequest(owned, "read"), guard)
    assert entered == [True]


def test_private_port_resolves_to_existing_entry_instance_and_isolates_entries(tmp_path):
    first = build_my_verisure_composition_root(project_root=tmp_path / "first")
    second = build_my_verisure_composition_root(project_root=tmp_path / "second")
    assert first.get(VisitRepository) is first.get(ManagementRepository)
    assert first.get(VisitRepository) is not second.get(VisitRepository)
