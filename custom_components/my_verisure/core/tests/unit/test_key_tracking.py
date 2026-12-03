"""Synthetic tracking review, exact packets and resumable acknowledgement stages."""

# flake8: noqa: F811
import asyncio
from dataclasses import replace
import json
from unittest.mock import Mock

import pytest

from custom_components.my_verisure.core.api.access_keys import keyring_inventory
from custom_components.my_verisure.core.api.protected_key_activation_client import ProtectedKeyClient
from custom_components.my_verisure.core.application.key_tracking import (
    KeyTrackingRequest, KeyTrackingSettings, KeyTrackingVerificationRequired,
)
from custom_components.my_verisure.core.application.management import ManagementError
from .test_keyring_projection import key
from .test_management_client import context, transport  # noqa:F401
from .test_protected_key_activation import denial, hardware_key, open_scope, roster, stall_request


def reference(context, row):
    return keyring_inventory(context.installation_id, [row])[0].identity


async def review(transport, context, row, *, legacy_followup=False, scope=None):
    client, _, replies, _ = transport
    replies.append(roster(row))
    scope = scope or open_scope(context, tracking=legacy_followup)
    return await client.key_tracking_review(context, scope, reference(context, row), Mock())


def changes(row, request):
    current = request.desired
    return {**row, "controlled": current.controlled, "sendEmail": current.email, "sendPush": current.push}


def fixture_challenge(root, identifier):
    result = denial(root)
    result["errors"][0]["data"]["auth-otp-hash"] = identifier
    return result


@pytest.mark.parametrize("builder, original, edit, delta", [
    (hardware_key, False, {"controlled": True}, 1),
    (hardware_key, True, {"controlled": False}, 2),
    (key, True, {"email": True}, 0),
    (key, True, {"push": False}, 0),
])
async def test_exact_key_tracking_patch_preserves_all_other_settings(transport, context, builder, original, edit, delta):
    client, calls, replies, _ = transport
    row = builder(controlled=original, lostKey=False, user={"idUser": "invented-owner"})
    baseline = await review(transport, context, row)
    request = KeyTrackingRequest.from_changes(baseline, edit, True)
    replies.extend([roster(row), {"res": "WAIT", "referenceId": "invented-reference"}, {"res": "WAIT"},
                    {"res": "OK"}, roster(changes(row, request))])
    result = await client.key_tracking_apply(context, request, Mock())
    assert result.confirmed and result.followup == "not_required" and result.observed == request.desired
    assert [root for _, root, _ in calls] == ["xSKeys", "xSKeys", "xSUpdateKey", "xSKeyupdStatus", "xSKeyupdStatus", "xSKeys"]
    assert calls[2][2]["input"] == {
        "lix": row["lix"], "lixCu": row["lixCu"], "keyType": row["keyType"], "armtype": row["armType"],
        "workorder": row["workOrder"], "serialNumber": row["serialNumber"], "alias": row["alias"], "activate": 0,
        "controlled": delta, "sendEmail": edit.get("email", row["sendEmail"]), "sendPush": edit.get("push", row["sendPush"]),
        "oldUserId": "invented-owner", "newUserId": "invented-owner",
    }
    assert all(call[2]["input"] == {"activate": 1, "lixCu": row["lixCu"], "keyType": row["keyType"],
                                    "serialNumber": row["serialNumber"]} for call in calls[3:5])
    with pytest.raises(ManagementError, match="already attempted"):
        await client.key_tracking_apply(context, request, Mock())


@pytest.mark.parametrize("rollout_response, partial", [({"res": "OK"}, False), ({"res": "OK"}, True), ({"res": "KO"}, True), (None, True)])
async def test_legacy_followup_uses_original_delta_even_when_first_stage_changed_settings(transport, context, rollout_response, partial):
    client, calls, replies, _ = transport
    row = key(controlled=True, lostKey=False)
    baseline = await review(transport, context, row, legacy_followup=True)
    request = KeyTrackingRequest.from_changes(baseline, {"controlled": False}, True)
    desired = changes(row, request)
    replies.extend([roster(row), {"res": "OK"}, roster(row if partial else desired), rollout_response, roster(desired)])
    result = await client.key_tracking_apply(context, request, Mock())
    acknowledged = rollout_response == {"res": "OK"}
    assert result.confirmed is acknowledged and result.observed == request.desired
    assert result.followup == ("acknowledged" if acknowledged else "unconfirmed")
    assert [root for _, root, _ in calls] == ["xSKeys", "xSKeys", "xSUpdateKey", "xSKeys", "xSUpdateKeyTrackingStatus", "xSKeys"]
    assert calls[4][2]["input"] == {"lix": row["lix"], "sendEmail": False, "sendPush": True, "controlled": 2}
    with pytest.raises(ManagementError):
        request.begin_followup()


@pytest.mark.parametrize("changes_to_row", [
    {"activate": False}, {"lostKey": True}, {"lostKey": None}, {"alias": "ab\nc"}, {"alias": 1},
    {"alias": None, "lixCu": None, "serialNumber": None}, {"alias": " ", "lixCu": None, "serialNumber": None},
    {"lixCu": "0"}, {"lixCu": None}, {"user": {"idUser": None}},
])
async def test_tracking_refuses_missing_or_ambiguous_edit_baselines(transport, context, changes_to_row):
    _, calls, _, _ = transport
    row = hardware_key(**changes_to_row)
    with pytest.raises(ManagementError):
        await review(transport, context, row)
    assert all(kind == "query" and root == "xSKeys" for kind, root, _ in calls)


@pytest.mark.parametrize("other", [hardware_key(lixCu="other", serialNumber="other"), hardware_key(lix="other"), hardware_key()])
async def test_tracking_rejects_duplicate_slots_or_hardware(transport, context, other):
    client, calls, replies, _ = transport
    row = hardware_key()
    replies.append(roster(row, other))
    with pytest.raises(ManagementError, match="unambiguous"):
        await client.key_tracking_review(context, open_scope(context), reference(context, row), Mock())
    assert len(calls) == 1


@pytest.mark.parametrize("mode", ["null", "missing", "malformed"])
async def test_unknown_tracking_flags_are_observed_without_coercion(transport, context, mode):
    row = hardware_key(controlled=True)
    if mode == "missing":
        del row["sendEmail"]
    else:
        row["sendEmail"] = None if mode == "null" else "unknown"
    baseline = await review(transport, context, row)
    assert baseline.settings == KeyTrackingSettings(True, None, True)
    with pytest.raises(ManagementError):
        KeyTrackingRequest.from_changes(baseline, {"email": True}, True)
    with pytest.raises(ManagementError):
        KeyTrackingRequest.from_changes(baseline, {"push": False}, True)


@pytest.mark.parametrize("edit, consent", [
    ({"controlled": True}, False), ({"controlled": False}, True), ({"email": True}, True),
    ({"push": False}, True), (None, True), ({}, True), ({"alias": "bad"}, True), ({"email": 1}, True),
])
async def test_tracking_requires_explicit_supported_change(transport, context, edit, consent):
    baseline = await review(transport, context, hardware_key(controlled=False))
    with pytest.raises(ManagementError):
        KeyTrackingRequest.from_changes(baseline, edit, consent)
    if consent is False:
        with pytest.raises(ManagementError):
            KeyTrackingRequest(open_scope(context), baseline, KeyTrackingSettings(True, False, True), True)
        with pytest.raises(ManagementError):
            KeyTrackingRequest(baseline.scope, baseline, KeyTrackingSettings(True, None, True), True)


async def test_partitioned_key_channels_preserve_control_and_assignment(transport, context):
    client, calls, replies, _ = transport
    context = replace(context, panel="SDVECU")
    for row in (key(controlled=True, lostKey=False), hardware_key(controlled=True)):
        with pytest.raises(ManagementError):
            await review(transport, context, row)
    row = hardware_key(controlled=True, user={"idUser": "invented-owner"})
    baseline = await review(transport, context, row)
    with pytest.raises(ManagementError, match="only allows"):
        KeyTrackingRequest.from_changes(baseline, {"controlled": False}, True)
    request = KeyTrackingRequest.from_changes(baseline, {"email": True, "push": False}, True)
    replies.extend([roster(row), {"res": "OK"}, roster(changes(row, request))])
    assert (await client.key_tracking_apply(context, request, Mock())).confirmed
    assert calls[-2][2]["input"]["controlled"] == 0
    assert calls[-2][2]["input"]["newUserId"] == "invented-owner"


@pytest.mark.parametrize("override", [{"installation_id": "other"}, {"partitioned": False}])
async def test_tracking_scope_metadata_must_match_the_actual_panel_and_installation(transport, context, override):
    client, calls, _, _ = transport
    partitioned = replace(context, panel="SDVECU")
    forged = replace(open_scope(partitioned), **override)
    with pytest.raises(ManagementError):
        await client.key_tracking_review(partitioned, forged, "f" * 64, Mock())
    assert not calls


@pytest.mark.parametrize("failure", ["stale_preflight", "replaced", "changed_alias", "wrong_flag", "unknown", "lost", "status_failed", "readback_failed", "readback_changed", "readback_mismatch"])
async def test_incomplete_or_conflicting_readback_never_confirms_or_repeats_a_write(transport, context, failure):
    client, calls, replies, _ = transport
    row = hardware_key(controlled=False)
    baseline = await review(transport, context, row, legacy_followup=failure not in ("readback_failed", "readback_changed", "readback_mismatch"))
    request = KeyTrackingRequest.from_changes(baseline, {"controlled": True}, True)
    desired = changes(row, request)
    if failure == "stale_preflight":
        replies.append(roster({**row, "sendEmail": True}))
        with pytest.raises(ManagementError, match="changed"):
            await client.key_tracking_apply(context, request, Mock())
        assert len(calls) == 2
        return
    replies.extend([roster(row), {"res": "WAIT", "referenceId": "response"}, {"res": "KO" if failure == "status_failed" else "OK"}])
    after = {
        "replaced": roster({**desired, "serialNumber": "replaced"}), "changed_alias": roster({**desired, "alias": "new"}),
        "wrong_flag": roster({**desired, "sendEmail": True}), "unknown": roster({**desired, "sendPush": None}),
        "lost": roster({**desired, "lostKey": True}), "status_failed": None, "readback_failed": None,
        "readback_changed": roster({**desired, "user": {"idUser": "changed"}}), "readback_mismatch": roster(row),
    }
    replies.append(after[failure])
    result = await client.key_tracking_apply(context, request, Mock())
    assert not result.confirmed
    assert [root for _, root, _ in calls].count("xSUpdateKey") == 1
    assert "xSUpdateKeyTrackingStatus" not in [root for _, root, _ in calls]


async def test_tracking_challenges_are_separate_and_each_code_replays_only_its_exact_packet(transport, context, monkeypatch):
    client, calls, replies, _ = transport
    row = key(controlled=False, lostKey=False)
    baseline = await review(transport, context, row, legacy_followup=True)
    request = KeyTrackingRequest.from_changes(baseline, {"controlled": True, "email": True}, True)
    desired = changes(row, request)
    secured = []
    wire = client._execute_query_direct

    async def execute(query, variables, headers):
        if "Security" in headers:
            secured.append((query.split("(", 1)[0], variables, json.loads(headers["Security"])["otpHash"]))
        return await wire(query, variables, headers)

    monkeypatch.setattr(client, "_execute_query_direct", execute)
    replies.extend([roster(row), fixture_challenge("xSUpdateKey", "first-proof")])
    with pytest.raises(KeyTrackingVerificationRequired) as required:
        await client.key_tracking_apply(context, request, Mock())
    primary = required.value.verification
    assert required.value.stage == "primary" and primary.choices == {"0": "••••18"}
    foreign = KeyTrackingRequest.from_changes(baseline, {"controlled": True}, True)
    with pytest.raises(ManagementError):
        await client.key_tracking_send_sms(context, foreign, primary, "0", Mock())
    with pytest.raises(ManagementError):
        await client.key_tracking_verify(context, request, primary, "012345", Mock())
    with pytest.raises(ManagementError, match="six-digit"):
        await client.key_tracking_verify(context, request, primary, "bad", Mock())
    replies.append({"res": "OK"})
    await client.key_tracking_send_sms(context, request, primary, "0", Mock())
    replies.extend([roster(row), {"res": "OK"}, roster(row), fixture_challenge("xSUpdateKeyTrackingStatus", "second-proof")])
    with pytest.raises(KeyTrackingVerificationRequired) as later:
        await client.key_tracking_verify(context, request, primary, "012345", Mock())
    assert not primary.choices and later.value.stage == "followup"
    assert request.known_result.followup == "verification_required" and not request.known_result.confirmed
    followup = later.value.verification
    with pytest.raises(ManagementError):
        await client.key_tracking_verify(context, request, primary, "012345", Mock())
    replies.append({"res": "OK"})
    await client.key_tracking_send_sms(context, request, followup, "0", Mock())
    replies.extend([roster({**row, "controlled": True}), {"res": "OK"}, roster(desired)])
    assert (await client.key_tracking_verify(context, request, followup, "012345", Mock())).confirmed
    assert secured == [("mutation xSUpdateKey", calls[2][2], "first-proof"),
                       ("mutation xSUpdateKeyTrackingStatus", calls[7][2], "second-proof")]
    assert [root for _, root, _ in calls].count("xSUpdateKey") == 2
    assert [root for _, root, _ in calls].count("xSUpdateKeyTrackingStatus") == 2
    assert not followup.choices
    with pytest.raises(ManagementError):
        await client.key_tracking_verify(context, request, followup, "012345", Mock())


@pytest.mark.parametrize("phase", ["review", "pre_ack", "final_readback", "followup_send", "revoked_send"])
async def test_timeouts_retain_only_established_stages_and_close_unusable_proof(transport, context, monkeypatch, phase):
    client, calls, replies, manager = transport
    row = hardware_key(controlled=False)
    if phase == "review":
        stall_request(client, monkeypatch, lambda _: True)
        with pytest.raises(ManagementError):
            await client.key_tracking_review(context, open_scope(context), reference(context, row), Mock())
        assert not calls
        return
    baseline = await review(transport, context, row, legacy_followup=True)
    request = KeyTrackingRequest.from_changes(baseline, {"controlled": True}, True)
    desired = changes(row, request)
    if phase in ("followup_send", "revoked_send"):
        replies.extend([roster(row), {"res": "OK"}, roster(row), denial("xSUpdateKeyTrackingStatus")])
        with pytest.raises(KeyTrackingVerificationRequired) as required:
            await client.key_tracking_apply(context, request, Mock())
        proof = required.value.verification
        if phase == "revoked_send":
            manager.hash_token = "rotated"
        else:
            stall_request(client, monkeypatch, lambda query: query.startswith("mutation xSSendOtp("))
        with pytest.raises(ManagementError):
            await client.key_tracking_send_sms(context, request, proof, "0", Mock())
        assert not proof.choices and request.known_result.followup == "verification_required"
        return
    replies.extend([roster(row), {"res": "OK"}, roster(desired), {"res": "OK"}])
    target_root = "mutation xSUpdateKey(" if phase == "pre_ack" else "query xSKeys("
    call_count = 2 if phase == "pre_ack" else 5
    stall_request(client, monkeypatch, lambda query: len(calls) == call_count and query.startswith(target_root))
    if phase == "pre_ack":
        with pytest.raises(ManagementError):
            await client.key_tracking_apply(context, request, Mock())
    else:
        partial = await client.key_tracking_apply(context, request, Mock())
        assert not partial.confirmed and partial.observed == request.desired and partial.followup == "acknowledged"
    assert len(calls) == call_count


async def test_tracking_expiry_prevents_a_followup_proof_from_dispatching(context):
    clock = 100.0
    scope = open_scope(context, tracking=True, now=clock)
    row = hardware_key(controlled=False)
    queries = []
    replies = [roster(row), roster(row), {"res": "OK"}, roster(row), denial("xSUpdateKeyTrackingStatus"), {"res": "OK"}]

    async def wire(query, variables, **kwargs):
        queries.append(query.root)
        value = replies.pop(0)
        return value if "errors" in value else {"data": {query.root: value}}

    client = ProtectedKeyClient(wire, clock=lambda: clock)
    baseline = await client.tracking_review(scope, reference(context, row), Mock())
    request = KeyTrackingRequest.from_changes(baseline, {"controlled": True}, True)
    with pytest.raises(KeyTrackingVerificationRequired) as required:
        await client.tracking_apply(request, Mock())
    proof = required.value.verification
    await client.tracking_send_sms(request, proof, "0", Mock())
    clock = scope.deadline
    with pytest.raises(ManagementError):
        await client.tracking_verify(request, proof, "012345", Mock())
    assert not proof.choices and queries == ["xSKeys", "xSKeys", "xSUpdateKey", "xSKeys", "xSUpdateKeyTrackingStatus", "xSSendOtp"]


async def test_tracking_can_only_attempt_each_stage_once_during_concurrent_confirmation(transport, context, monkeypatch):
    client, calls, replies, _ = transport
    row = hardware_key(controlled=False)
    baseline = await review(transport, context, row)
    request = KeyTrackingRequest.from_changes(baseline, {"controlled": True}, True)
    replies.extend([roster(row), {"res": "OK"}, roster(changes(row, request))])
    original = client._execute_query_direct
    reached, release = asyncio.Event(), asyncio.Event()

    async def stall(query, variables, headers):
        if query.startswith("mutation xSUpdateKey("):
            reached.set()
            await release.wait()
        return await original(query, variables, headers)

    monkeypatch.setattr(client, "_execute_query_direct", stall)
    first = asyncio.create_task(client.key_tracking_apply(context, request, Mock()))
    try:
        await asyncio.wait_for(reached.wait(), 1)
        with pytest.raises(ManagementError, match="already attempted"):
            await client.key_tracking_apply(context, request, Mock())
    finally:
        release.set()
        result = await first
    assert result.confirmed and [root for _, root, _ in calls].count("xSUpdateKey") == 1


async def test_followup_rechecks_target_after_sms_and_retains_primary_acceptance(transport, context):
    client, calls, replies, _ = transport
    row = hardware_key(controlled=False)
    baseline = await review(transport, context, row, legacy_followup=True)
    request = KeyTrackingRequest.from_changes(baseline, {"controlled": True}, True)
    replies.extend([roster(row), {"res": "OK"}, roster(row), denial("xSUpdateKeyTrackingStatus")])
    with pytest.raises(KeyTrackingVerificationRequired) as required:
        await client.key_tracking_apply(context, request, Mock())
    proof = required.value.verification
    replies.append({"res": "OK"})
    await client.key_tracking_send_sms(context, request, proof, "0", Mock())
    replies.append(roster({**row, "serialNumber": "replaced"}))
    result = await client.key_tracking_verify(context, request, proof, "012345", Mock())
    assert result.followup == "unconfirmed" and not result.confirmed and result.observed is None
    assert not proof.choices
    assert [root for _, root, _ in calls] == ["xSKeys", "xSKeys", "xSUpdateKey", "xSKeys", "xSUpdateKeyTrackingStatus", "xSSendOtp", "xSKeys"]
