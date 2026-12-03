"""Verify key activation intent, exact provider packets and confirmation."""

# flake8: noqa: F811
import asyncio
from dataclasses import replace
import json
from time import monotonic
from unittest.mock import Mock

import pytest

from custom_components.my_verisure.core.api import management_client
from custom_components.my_verisure.core.api.access_keys import keyring_inventory
from custom_components.my_verisure.core.api.protected_key_activation_client import ProtectedKeyClient
from custom_components.my_verisure.core.application.exceptions import MyVerisureAuthenticationError, MyVerisureServiceBlockedError
from custom_components.my_verisure.core.application.management import ManagementError
from custom_components.my_verisure.core.application.protected_key_activation import (
    KeyActivationRequest, KeyActivationScope, KeyActivationSms, KeyActivationVerificationRequired,
)
from .test_keyring_projection import key
from .test_management_client import context, transport  # noqa:F401


def hardware_key(**changes):
    return key(**{"lixCu": "invented-cu", "serialNumber": "invented-key", "lostKey": False, **changes})


def roster(*items):
    return {"keysList": list(items)}


def open_scope(context, *, tracking=False, session="session", now=None):
    return KeyActivationScope.open(context, session, tracking, now=monotonic() if now is None else now)


async def review(transport, context, row, *, scope=None):
    client, _, replies, _ = transport
    scope = scope or open_scope(context)
    reference = keyring_inventory(context.installation_id, [row])[0].identity
    replies.append(roster(row))
    baseline = await client.key_activation_review(context, scope, reference, Mock())
    return scope, baseline


@pytest.mark.parametrize("active", [True, False])
@pytest.mark.parametrize("kind", ["0", "1"])
async def test_exact_activation_packet_preserves_alias_assignment_and_flags(transport, context, active, kind):
    client, calls, replies, _ = transport
    context = replace(context, panel="SDVECU")
    row = hardware_key(keyType=kind, activate=not active, user={"idUser": "invented-user"})
    scope, baseline = await review(transport, context, row)
    request = KeyActivationRequest(scope, baseline, active, True)
    replies.extend([roster(row), {"res": "WAIT", "referenceId": "invented-reference"},
                    {"res": "WAIT"}, {"res": "OK"}, roster({**row, "activate": active})])
    result = await client.key_activation_apply(context, request, Mock())
    assert result.confirmed_active is active and result.tracking == "not_required"
    assert [root for _, root, _ in calls] == ["xSKeys", "xSKeys", "xSUpdateKey", "xSKeyupdStatus", "xSKeyupdStatus", "xSKeys"]
    assert calls[2][2]["input"] == {
        "lix": row["lix"], "lixCu": row["lixCu"], "keyType": row["keyType"],
        "armtype": row["armType"], "workorder": row["workOrder"], "serialNumber": row["serialNumber"],
        "sendEmail": row["sendEmail"], "sendPush": row["sendPush"], "alias": row["alias"],
        "activate": 1 if active else 2, "controlled": 0,
        "oldUserId": "invented-user", "newUserId": "invented-user",
    }
    assert [call[2]["counter"] for call in calls[3:5]] == [1, 2]
    assert all(call[2]["input"] == {"activate": 1, "lixCu": row["lixCu"], "keyType": row["keyType"],
                                    "serialNumber": row["serialNumber"]} for call in calls[3:5])


@pytest.mark.parametrize("tracking_reply, expected", [({"res": "OK"}, "acknowledged"), ({"res": "KO"}, "unconfirmed"),
                                                      (None, "unconfirmed"), (ManagementError("synthetic transport failure"), "unconfirmed")])
async def test_legacy_tracking_reports_its_outcome_without_replaying_activation(transport, context, tracking_reply, expected):
    client, calls, replies, _ = transport
    row = hardware_key(activate=False)
    scope, baseline = await review(transport, context, row, scope=open_scope(context, tracking=True))
    request = KeyActivationRequest(scope, baseline, True, True)
    updated = roster({**row, "activate": True})
    replies.extend([roster(row), {"res": "OK"}, updated, tracking_reply, updated])
    result = await client.key_activation_apply(context, request, Mock())
    assert result.confirmed_active is True and result.tracking == expected and result.settings_preserved
    assert [root for _, root, _ in calls] == ["xSKeys", "xSKeys", "xSUpdateKey", "xSKeys", "xSUpdateKeyTrackingStatus", "xSKeys"]
    assert calls[4][2]["input"] == {"lix": row["lix"], "sendEmail": row["sendEmail"],
                                    "sendPush": row["sendPush"], "controlled": 0}


async def test_reject_stale_baseline_before_any_write(transport, context):
    client, calls, replies, _ = transport
    row = hardware_key(activate=True)
    scope, baseline = await review(transport, context, row)
    request = KeyActivationRequest(scope, baseline, False, True)
    replies.append(roster({**row, "alias": "Concurrent alias"}))
    with pytest.raises(ManagementError, match="changed"):
        await client.key_activation_apply(context, request, Mock())
    with pytest.raises(ManagementError, match="already"):
        await client.key_activation_apply(context, request, Mock())
    assert [root for _, root, _ in calls] == ["xSKeys", "xSKeys"]


async def test_partitioned_activation_requires_assignment_before_preflight(transport, context):
    _, calls, _, _ = transport
    context = replace(context, panel="SDVECU")
    scope, baseline = await review(transport, context, hardware_key(activate=False))
    with pytest.raises(ManagementError, match="assigned"):
        KeyActivationRequest(scope, baseline, True, True)
    assert [root for _, root, _ in calls] == ["xSKeys"]


def denial(root="xSUpdateKey"):
    return {"data": {root: None}, "errors": [{"path": [root], "message": "Unauthorized", "data": {
        "auth-type": "OTP", "auth-code": "10001", "auth-otp-hash": "synthetic-hash",
        "auth-phones": [{"id": 17, "phone": "000000018"}],
    }}]}


async def test_sms_applies_only_to_the_reviewed_change_after_separate_send(transport, context):
    client, calls, replies, _ = transport
    row = hardware_key(activate=True)
    scope, baseline = await review(transport, context, row)
    request = KeyActivationRequest(scope, baseline, False, True)
    replies.extend([roster(row), denial()])
    with pytest.raises(KeyActivationVerificationRequired) as required:
        await client.key_activation_apply(context, request, Mock())
    proof = required.value.verification
    assert proof.choices == {"0": "••••18"}
    assert not proof.sms_acknowledged
    with pytest.raises(ManagementError):
        await client.key_activation_verify(context, request, proof, "012345", Mock())
    replies.append({"res": "OK"})
    await client.key_activation_send_sms(context, request, proof, "0", Mock())
    assert proof.sms_acknowledged
    replies.extend([roster(row), {"res": "OK"}, roster({**row, "activate": False})])
    result = await client.key_activation_verify(context, request, proof, "012345", Mock())
    assert result.confirmed_active is False
    assert calls[2][2] == calls[5][2]
    assert calls[3][2] == {"recordId": 17, "otpHash": "synthetic-hash"}
    assert not proof.choices
    with pytest.raises(ManagementError):
        await client.key_activation_verify(context, request, proof, "012345", Mock())
    assert [root for _, root, _ in calls] == [
        "xSKeys", "xSKeys", "xSUpdateKey", "xSSendOtp", "xSKeys", "xSUpdateKey", "xSKeys",
    ]


@pytest.mark.parametrize("change", [None, {"serialNumber": "replacement"}, {"controlled": True}])
async def test_tracking_sms_replays_only_the_followup_after_rechecking_hardware(transport, context, monkeypatch, change):
    client, calls, replies, _ = transport
    row = hardware_key(activate=False)
    updated = {**row, "activate": True}
    scope, baseline = await review(transport, context, row, scope=open_scope(context, tracking=True))
    request = KeyActivationRequest(scope, baseline, True, True)
    original = client._execute_query_direct
    security_headers = []

    async def execute(query, variables, headers):
        if security := headers.get("Security"):
            security_headers.append((query.split("(", 1)[0], json.loads(security)["token"]))
        return await original(query, variables, headers)

    monkeypatch.setattr(client, "_execute_query_direct", execute)
    followup_denial = denial("xSUpdateKeyTrackingStatus")
    followup_denial["errors"][0]["data"]["auth-otp-hash"] = "synthetic-followup"
    replies.extend([roster(row), denial(), {"res": "OK"}, roster(row),
                    {"res": "OK"}, roster(updated), followup_denial])
    with pytest.raises(KeyActivationVerificationRequired) as required:
        await client.key_activation_apply(context, request, Mock())
    primary = required.value.verification
    assert required.value.stage == "primary"
    await client.key_activation_send_sms(context, request, primary, "0", Mock())
    with pytest.raises(KeyActivationVerificationRequired) as required:
        await client.key_activation_verify(context, request, primary, "112233", Mock())
    followup = required.value.verification
    assert required.value.stage == "tracking"
    assert not primary.choices and not followup.sms_acknowledged
    assert request.known_result.confirmed_active is True and request.known_result.tracking == "verification_required"
    with pytest.raises(ManagementError, match="Open a new"):
        await client.key_activation_verify(context, request, primary, "445566", Mock())
    replies.append({"res": "OK"})
    await client.key_activation_send_sms(context, request, followup, "0", Mock())
    replies.append(roster({**updated, **(change or {})}))
    if change is None:
        replies.extend([{"res": "OK"}, roster(updated)])
    result = await client.key_activation_verify(context, request, followup, "445566", Mock())
    assert result.confirmed_active is True
    expected = ["xSKeys", "xSKeys", "xSUpdateKey", "xSSendOtp", "xSKeys",
                "xSUpdateKey", "xSKeys", "xSUpdateKeyTrackingStatus", "xSSendOtp", "xSKeys"]
    assert security_headers[0] == ("mutation xSUpdateKey", "112233")
    if change is None:
        expected.extend(["xSUpdateKeyTrackingStatus", "xSKeys"])
        assert calls[7][2] == calls[10][2]
        assert security_headers[1:] == [("mutation xSUpdateKeyTrackingStatus", "445566")]
        assert result.tracking == "acknowledged" and result.settings_preserved
    else:
        assert len(security_headers) == 1
        assert result.tracking == "unconfirmed" and not result.settings_preserved
    assert [root for _, root, _ in calls] == expected
    with pytest.raises(ManagementError):
        await client.key_activation_verify(context, request, followup, "445566", Mock())
    assert [root for _, root, _ in calls] == expected


@pytest.mark.parametrize("changes, tracking, token", [
    ({"services": {}}, False, "session"), ({"panel": "unknown"}, False, "session"),
    ({"panel": "SDVECU"}, True, "session"), ({}, None, "session"),
    ({}, False, ""), ({}, False, []), ({}, False, "a" * 16385),
    ({"installation_id": ""}, False, "session"), ({"capabilities": " "}, False, "session"),
    ({"services": None}, False, "session"),
])
def test_scope_requires_positive_owner_context_and_known_rollout(context, changes, tracking, token):
    with pytest.raises(ManagementError, match="Open a new"):
        open_scope(replace(context, **changes), tracking=tracking, session=token)


@pytest.mark.parametrize("loss", ["session", "panel", "capabilities", "installation", "expiry", "local grant"])
async def test_scope_revocation_prevents_the_first_request(transport, context, loss, monkeypatch):
    client, calls, _, manager = transport
    scope = open_scope(context, now=100 if loss == "expiry" else monotonic())
    guard = Mock()
    if loss == "session":
        manager.hash_token = "new-session"
    elif loss == "panel":
        context = replace(context, panel="SDVECU")
    elif loss == "capabilities":
        context = replace(context, capabilities="new-scope")
    elif loss == "installation":
        context = replace(context, installation_id="different")
    elif loss == "expiry":
        monkeypatch.setattr(management_client, "ProtectedKeyClient",
                            lambda wire: ProtectedKeyClient(wire, clock=lambda: scope.deadline))
    elif loss == "local grant":
        guard.side_effect = ManagementError("Owner approval unavailable")
    with pytest.raises(ManagementError):
        await client.key_activation_review(context, scope, "a" * 64, guard)
    assert not calls


@pytest.mark.parametrize("mutate", [
    lambda scope, baseline: (None, baseline, False, True),
    lambda scope, baseline: (scope, None, False, True),
    lambda scope, baseline: (replace(scope), baseline, False, True),
    lambda scope, baseline: (scope, baseline, 0, True),
    lambda scope, baseline: (scope, replace(baseline, active="true"), False, True),
    lambda scope, baseline: (scope, replace(baseline, assigned=1), False, True),
    lambda scope, baseline: (scope, baseline, True, True),
    lambda scope, baseline: (scope, baseline, False, False),
])
async def test_invalid_activation_intents_cannot_be_submitted(transport, context, mutate):
    scope, baseline = await review(transport, context, hardware_key())
    with pytest.raises(ManagementError, match="Confirm a change"):
        KeyActivationRequest(*mutate(scope, baseline))


@pytest.mark.parametrize("value", [None, "other", "A" * 64])
async def test_invalid_review_reference_sends_no_packet(transport, context, value):
    client, calls, _, _ = transport
    with pytest.raises(ManagementError, match="identified key"):
        await client.key_activation_review(context, open_scope(context), value, Mock())
    assert not calls


@pytest.mark.parametrize("rows", [None, [True], [{}] * 257, "invalid"])
async def test_malformed_provider_inventory_is_unavailable(transport, context, rows):
    client, calls, replies, _ = transport
    replies.append({"keysList": rows})
    with pytest.raises(ManagementError, match="invalid key inventory"):
        await client.key_activation_review(context, open_scope(context), "a" * 64, Mock())
    assert len(calls) == 1


@pytest.mark.parametrize("items", [
    [key(lostKey=False)], [hardware_key(lixCu="0")], [hardware_key(serialNumber=0)],
    [hardware_key(), hardware_key()],
    [hardware_key(), hardware_key(lixCu="other-cu", serialNumber="other-key")],
    [hardware_key(), hardware_key(lix="other-pos", serialNumber="other-key")],
    [hardware_key(), hardware_key(lix="other-pos", lixCu="other-cu")],
])
async def test_unrestorable_or_duplicate_hardware_stays_read_only(transport, context, items):
    client, calls, replies, _ = transport
    ref = keyring_inventory(context.installation_id, items[:1])[0].identity
    replies.append(roster(*items))
    with pytest.raises(ManagementError, match="hardware binding"):
        await client.key_activation_review(context, open_scope(context), ref, Mock())
    assert len(calls) == 1


@pytest.mark.parametrize("row", [
    hardware_key(lostKey=True), hardware_key(lostKey=None), hardware_key(activate=1),
    hardware_key(alias="a" * 129), hardware_key(alias="unsafe\ntext"), hardware_key(sendPush=None),
])
async def test_unknown_or_lost_key_data_cannot_supply_a_write_baseline(transport, context, row):
    with pytest.raises(ManagementError, match="incomplete|complete key"):
        await review(transport, context, row)


@pytest.mark.parametrize("mutated", [
    {"activate": False}, {"activate": True, "controlled": True}, {"activate": True, "alias": "Another alias"},
])
async def test_unconfirmed_primary_readback_prevents_the_slot_only_tracking_write(transport, context, mutated):
    client, calls, replies, _ = transport
    row = hardware_key(activate=False)
    scope, baseline = await review(transport, context, row, scope=open_scope(context, tracking=True))
    request = KeyActivationRequest(scope, baseline, True, True)
    replies.extend([roster(row), {"res": "OK"}, roster({**row, **mutated})])
    result = await client.key_activation_apply(context, request, Mock())
    assert result.confirmed_active is None and result.tracking == "unconfirmed" and not result.settings_preserved
    assert [root for _, root, _ in calls] == ["xSKeys", "xSKeys", "xSUpdateKey", "xSKeys"]


async def test_replaced_hardware_after_primary_ack_never_receives_tracking(transport, context):
    client, calls, replies, _ = transport
    row = hardware_key(activate=False)
    scope, baseline = await review(transport, context, row, scope=open_scope(context, tracking=True))
    request = KeyActivationRequest(scope, baseline, True, True)
    replies.extend([roster(row), {"res": "OK"}, roster(hardware_key(serialNumber="replacement"))])
    result = await client.key_activation_apply(context, request, Mock())
    assert result.confirmed_active is None and not result.settings_preserved
    assert [root for _, root, _ in calls] == ["xSKeys", "xSKeys", "xSUpdateKey", "xSKeys"]


async def test_revocation_before_write_admission_has_no_transport(transport, context):
    client, calls, _, _ = transport
    row = hardware_key(activate=False)
    scope, baseline = await review(transport, context, row)
    request = KeyActivationRequest(scope, baseline, True, True)
    with pytest.raises(ManagementError, match="Owner approval unavailable"):
        await client.key_activation_apply(context, request, Mock(side_effect=ManagementError("Owner approval unavailable")))
    assert len(calls) == 1 and request.known_result is None


async def test_post_tracking_conflict_keeps_the_earlier_confirmed_activation(transport, context):
    client, calls, replies, _ = transport
    row = hardware_key(activate=False, alias=None)
    scope, baseline = await review(transport, context, row, scope=open_scope(context, tracking=True))
    request = KeyActivationRequest(scope, baseline, True, True)
    replies.extend([roster(row), {"res": "OK"}, roster({**row, "activate": True}), {"res": "OK"},
                    roster({**row, "activate": True, "sendEmail": True})])
    result = await client.key_activation_apply(context, request, Mock())
    assert result.confirmed_active is True and result.tracking == "acknowledged" and not result.settings_preserved
    assert len([root for _, root, _ in calls if root == "xSUpdateKey"]) == 1


@pytest.mark.parametrize("statuses", [[{"res": "KO"}], [{"res": "WAIT"}] * 12, [None]])
async def test_deferred_but_unconfirmed_change_cannot_be_replayed(transport, context, statuses):
    client, calls, replies, _ = transport
    row = hardware_key(activate=False)
    scope, baseline = await review(transport, context, row)
    request = KeyActivationRequest(scope, baseline, True, True)
    replies.extend([roster(row), {"res": "OK", "referenceId": "pending"}, *statuses])
    result = await client.key_activation_apply(context, request, Mock())
    assert result.confirmed_active is None and not result.settings_preserved
    assert [call[2]["counter"] for call in calls[3:]] == list(range(1, len(statuses) + 1))
    with pytest.raises(ManagementError, match="already"):
        await client.key_activation_apply(context, request, Mock())


@pytest.mark.parametrize("reply", [
    {"res": "WAIT"}, {"res": "KO", "referenceId": "r"}, {"res": "OK", "referenceId": " "},
    {"res": "WAIT", "referenceId": "a" * 257}, {"res": "WAIT", "referenceId": "a\nb"},
    True, None, denial("foreignRoot"),
])
async def test_unrecognized_update_acknowledgement_never_polls_or_retries(transport, context, reply):
    client, calls, replies, _ = transport
    row = hardware_key()
    scope, baseline = await review(transport, context, row)
    request = KeyActivationRequest(scope, baseline, False, True)
    replies.extend([roster(row), reply])
    with pytest.raises(ManagementError, match="reconciliation"):
        await client.key_activation_apply(context, request, Mock())
    assert request.known_result is None
    assert [root for _, root, _ in calls] == ["xSKeys", "xSKeys", "xSUpdateKey"]


async def issued_challenge(transport, context):
    client, _, replies, _ = transport
    row = hardware_key()
    scope, baseline = await review(transport, context, row)
    request = KeyActivationRequest(scope, baseline, False, True)
    replies.extend([roster(row), denial()])
    with pytest.raises(KeyActivationVerificationRequired) as required:
        await client.key_activation_apply(context, request, Mock())
    return row, request, required.value.verification


@pytest.mark.parametrize("stage", ["send", "verify"])
async def test_cross_request_proof_rejected_without_transport(transport, context, stage):
    client, calls, _, _ = transport
    _, request, verification = await issued_challenge(transport, context)
    sibling = KeyActivationRequest(request.scope, request.baseline, False, True)
    backdoor = KeyActivationSms.open(request, denial()["errors"][0]["data"], now=monotonic())
    method = client.key_activation_send_sms if stage == "send" else client.key_activation_verify
    value = "0" if stage == "send" else "012345"
    for alleged_request, proof in ((sibling, verification), (request, backdoor)):
        with pytest.raises(ManagementError, match="Open a new"):
            await method(context, alleged_request, proof, value, Mock())
    assert verification.choices == {"0": "••••18"}
    assert len(calls) == 3


@pytest.mark.parametrize("step", ["send", "verify"])
async def test_revoked_authority_closes_the_issued_verification(transport, context, step):
    client, calls, _, _ = transport
    _, request, verification = await issued_challenge(transport, context)
    guard = Mock(side_effect=ManagementError("local authority revoked"))
    with pytest.raises(ManagementError, match="revoked"):
        if step == "send":
            await client.key_activation_send_sms(context, request, verification, "0", guard)
        else:
            await client.key_activation_verify(context, request, verification, "012345", guard)
    assert not verification.choices and len(calls) == 3


@pytest.mark.parametrize("variant", ["missing path", "different path", "wrong status", "native proof"])
async def test_unverified_challenge_metadata_cannot_open_an_sms(transport, context, variant):
    client, calls, replies, _ = transport
    row = hardware_key()
    scope, baseline = await review(transport, context, row)
    request = KeyActivationRequest(scope, baseline, False, True)
    reply = denial()
    error = reply["errors"][0]
    if variant == "missing path":
        del error["path"]
    elif variant == "different path":
        error["path"] = ["foreignRoot"]
    elif variant == "wrong status":
        error["data"]["auth-code"] = "10002"
    else:
        error["data"]["auth-type"] = "APP"
    replies.extend([roster(row), reply])
    with pytest.raises(ManagementError) as failed:
        await client.key_activation_apply(context, request, Mock())
    assert not isinstance(failed.value, KeyActivationVerificationRequired)
    assert len(calls) == 3


@pytest.mark.parametrize("reply", [{"res": "KO"}, None])
async def test_unacknowledged_sms_clears_the_challenge(transport, context, reply):
    client, calls, replies, _ = transport
    _, request, verification = await issued_challenge(transport, context)
    replies.append(reply)
    with pytest.raises(ManagementError):
        await client.key_activation_send_sms(context, request, verification, "0", Mock())
    assert not verification.choices and not verification.sms_acknowledged
    assert [root for _, root, _ in calls][-1] == "xSSendOtp"
    with pytest.raises(ManagementError):
        await client.key_activation_verify(context, request, verification, "012345", Mock())


async def test_confirmation_does_not_send_on_stale_state_and_forgets_the_proof(transport, context):
    client, calls, replies, _ = transport
    row, request, verification = await issued_challenge(transport, context)
    replies.append({"res": "OK"})
    await client.key_activation_send_sms(context, request, verification, "0", Mock())
    with pytest.raises(ManagementError, match="six-digit"):
        await client.key_activation_verify(context, request, verification, "0123456", Mock())
    assert verification.sms_acknowledged
    replies.append(roster({**row, "activate": False}))
    with pytest.raises(ManagementError, match="changed"):
        await client.key_activation_verify(context, request, verification, "012345", Mock())
    assert len(calls) == 5 and not verification.choices


async def test_security_header_goes_only_to_the_one_proof_replay(transport, context, monkeypatch):
    client, _, replies, _ = transport
    original = client._execute_query_direct
    seen = []

    async def execute(query, variables, headers):
        seen.append((query.split("(", 1)[0], headers.get("Security")))
        return await original(query, variables, headers)

    monkeypatch.setattr(client, "_execute_query_direct", execute)
    row, request, verification = await issued_challenge(transport, context)
    replies.extend([{"res": "OK"}, roster(row), {"res": "OK"}, roster({**row, "activate": False})])
    await client.key_activation_send_sms(context, request, verification, "0", Mock())
    result = await client.key_activation_verify(context, request, verification, "012345", Mock())
    assert result.confirmed_active is False
    assert [(root, json.loads(value)) for root, value in seen if value is not None] == [
        ("mutation xSUpdateKey", {"type": "OTP", "token": "012345", "otpHash": "synthetic-hash"})
    ]


@pytest.mark.parametrize("error", [MyVerisureAuthenticationError, MyVerisureServiceBlockedError, asyncio.CancelledError])
async def test_authentication_pause_and_cancellation_propagate(transport, context, error):
    client, calls, replies, _ = transport
    replies.append(error("synthetic pause"))
    with pytest.raises(error):
        await client.key_activation_review(context, open_scope(context), "a" * 64, Mock())
    assert len(calls) == 1


async def test_unexpected_wire_error_has_no_provider_detail(transport, context):
    client, _, replies, _ = transport
    replies.append(RuntimeError("private provider detail"))
    with pytest.raises(ManagementError, match="requires reconciliation") as error:
        await client.key_activation_review(context, open_scope(context), "a" * 64, Mock())
    assert "private provider detail" not in str(error.value)


def stall_request(client, monkeypatch, when):
    original = client._execute_query_direct

    async def execute(query, variables, headers):
        if when(query):
            await asyncio.Event().wait()
        return await original(query, variables, headers)

    monkeypatch.setattr(management_client, "_OPERATION_SECONDS", 0.1)
    monkeypatch.setattr(client, "_execute_query_direct", execute)


async def test_review_timeout_does_not_authorize_a_write(transport, context, monkeypatch):
    client, calls, _, _ = transport
    stall_request(client, monkeypatch, lambda _: True)
    with pytest.raises(ManagementError, match="Check the current"):
        await client.key_activation_review(context, open_scope(context), "a" * 64, Mock())
    assert not calls


async def test_sms_timeout_discards_private_material(transport, context, monkeypatch):
    client, calls, _, _ = transport
    _, request, verification = await issued_challenge(transport, context)
    stall_request(client, monkeypatch, lambda query: query.startswith("mutation xSSendOtp("))
    with pytest.raises(ManagementError, match="confirm the key activation SMS send"):
        await client.key_activation_send_sms(context, request, verification, "0", Mock())
    assert not verification.choices and len(calls) == 3


@pytest.mark.parametrize("phase", ["mutation", "confirmation", "tracking", "readback"])
async def test_timeout_preserves_only_acknowledgements_and_verified_state(transport, context, monkeypatch, phase):
    client, calls, replies, _ = transport
    row = hardware_key(activate=False)
    scope, baseline = await review(transport, context, row, scope=open_scope(context, tracking=True))
    request = KeyActivationRequest(scope, baseline, True, True)
    revised = roster({**row, "activate": True})
    replies.extend([roster(row), {"res": "OK"}, revised, {"res": "OK"}, revised])
    before_call = {
        "mutation": (2, "mutation xSUpdateKey("),
        "confirmation": (3, "query xSKeys("),
        "tracking": (4, "mutation xSUpdateKeyTrackingStatus("),
        "readback": (5, "query xSKeys("),
    }
    length, operation = before_call[phase]
    stall_request(client, monkeypatch, lambda query: len(calls) == length and query.startswith(operation))
    if phase == "mutation":
        with pytest.raises(ManagementError, match="Check the current"):
            await client.key_activation_apply(context, request, Mock())
        assert request.known_result is None
    else:
        result = await client.key_activation_apply(context, request, Mock())
        assert not result.settings_preserved
        assert result.confirmed_active is (None if phase == "confirmation" else True)
        assert result.tracking == ("acknowledged" if phase == "readback" else "unconfirmed")
    assert len(calls) == length


async def test_concurrent_send_keeps_the_first_challenge_live(transport, context, monkeypatch):
    client, calls, replies, _ = transport
    _, request, verification = await issued_challenge(transport, context)
    entered, finish = asyncio.Event(), asyncio.Event()
    original = client._execute_query_direct

    async def execute(query, variables, headers):
        if query.startswith("mutation xSSendOtp("):
            entered.set()
            await finish.wait()
        return await original(query, variables, headers)

    monkeypatch.setattr(client, "_execute_query_direct", execute)
    replies.append({"res": "OK"})
    first = asyncio.create_task(client.key_activation_send_sms(context, request, verification, "0", Mock()))
    try:
        await asyncio.wait_for(entered.wait(), 1)
        with pytest.raises(ManagementError):
            await client.key_activation_send_sms(context, request, verification, "0", Mock())
    finally:
        finish.set()
        await first
    assert verification.sms_acknowledged
    assert [root for _, root, _ in calls].count("xSSendOtp") == 1
