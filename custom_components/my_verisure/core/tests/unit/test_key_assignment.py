"""Verify the fixed key editor assignment protocol with a synthetic provider."""

# flake8: noqa: F811
from copy import deepcopy
from dataclasses import replace
from unittest.mock import Mock

import pytest

from custom_components.my_verisure.core.api.access_keys import keyring_inventory
from custom_components.my_verisure.core.application.key_assignment import (
    KeyAssignmentRequest, KeyAssignmentReview, KeyAssignmentVerificationRequired,
)
from custom_components.my_verisure.core.application.management import ManagementError
from .test_management_client import context, transport  # noqa:F401
from .test_protected_key_activation import denial, hardware_key, open_scope, roster, stall_request


@pytest.fixture
def partitioned_context(context):
    return replace(context, panel="SDVECU")


def user(identity="destination", **changes):
    return {
        "idUser": identity, "role": "ADMIN", "alias": "Invented " + identity,
        "hasPin": True, "appAccess": True,
        "tag": None, "keyFob": None, "ngsTag": None, "ngsSticker": None,
        "armModesPermissions": [{"id": "partition", "armModes": [
            {"id": "mode-b", "userPermissions": {"enterState": True, "leaveState": False}},
            {"id": "mode-a", "userPermissions": {"enterState": False, "leaveState": False}},
        ]}], **changes,
    }


async def review(transport, context, row, users, *, scope=None):
    client, _, replies, _ = transport
    scope = scope or open_scope(context)
    reference = keyring_inventory(context.installation_id, [row])[0].identity
    replies.extend([roster(row), users])
    return await client.key_assignment_review(context, scope, reference, Mock())


async def intent(transport, context, row=None, users=None):
    row = hardware_key(activate=False) if row is None else row
    users = [user()] if users is None else users
    reviewed = await review(transport, context, row, users)
    reference, _, _ = reviewed.choices()[0]
    return row, users, KeyAssignmentRequest(reviewed.scope, reviewed, reference, True)


@pytest.mark.parametrize("kind, source_slot, target_slot, assigned", [
    ("0", "keyFob", "keyFob", True), ("0", "keyFob", "keyFob", False),
    ("1", "ngsTag", "tag", True), ("1", "tag", "ngsTag", False),
])
async def test_fixed_assignment_packet_leaves_activation_roles_and_other_keys_intact(transport, partitioned_context, kind, source_slot, target_slot, assigned):
    client, calls, replies, _ = transport
    context = partitioned_context
    row = hardware_key(keyType=kind, activate=assigned, controlled=True, user={"idUser": "source"} if assigned else None)
    binding = {"lixCu": row["lixCu"]}
    different = "tag" if kind == "0" else "keyFob"
    users = [user(**{different: {"lixCu": "unrelated"}})]
    if assigned:
        users.append(user("source", role="OWNER", **{source_slot: binding}))
    _, _, request = await intent(transport, context, row, users)
    assert request.original.choices() == ((request.destination_ref, "Invented destination", "ADMIN"),)
    assert request.destination_ref != "destination"
    confirmed_users = deepcopy(users)
    confirmed_users[0][target_slot] = binding
    confirmed_users[0]["armModesPermissions"][0]["armModes"].reverse()
    if assigned:
        confirmed_users[1][source_slot] = None
    final_row = {**row, "user": {"idUser": "destination"}}
    replies.extend([roster(row), users, {"res": "WAIT", "referenceId": "synthetic-reference"}, {"res": "WAIT"},
                    {"res": "OK"}, roster(final_row), confirmed_users])
    assert (await client.key_assignment_apply(context, request, Mock())).confirmed
    assert [root for _, root, _ in calls] == ["xSKeys", "xSUsers", "xSKeys", "xSUsers", "xSUpdateKey",
                                                "xSKeyupdStatus", "xSKeyupdStatus", "xSKeys", "xSUsers"]
    assert calls[4][2]["input"] == {
        "lix": row["lix"], "lixCu": row["lixCu"], "keyType": kind, "armtype": row["armType"],
        "workorder": row["workOrder"], "serialNumber": row["serialNumber"], "sendEmail": row["sendEmail"],
        "sendPush": row["sendPush"], "alias": row["alias"], "activate": 0, "controlled": 0,
        "oldUserId": "source" if assigned else None, "newUserId": "destination",
    }
    assert calls[5][2]["input"] == {"activate": 1, "lixCu": row["lixCu"], "keyType": kind, "serialNumber": row["serialNumber"]}
    with pytest.raises(ManagementError, match="already"):
        await client.key_assignment_apply(context, request, Mock())
    assert [root for _, root, _ in calls].count("xSUpdateKey") == 1


@pytest.mark.parametrize("changes", [
    {"role": "MINIMUM"}, {"role": "FUTURE"}, {"hasPin": None}, {"appAccess": None},
    {"tag": {"lixCu": "another-key"}}, {"ngsTag": {"lixCu": "another-key"}},
    {"ngsSticker": {"lixCu": "another-key"}}, {"armModesPermissions": None},
    {"armModesPermissions": [{"id": "p", "armModes": [{"id": "m", "userPermissions": {"enterState": None, "leaveState": True}}]}]},
])
async def test_targets_without_positive_access_or_free_compatible_slot_do_not_offer_changes(transport, partitioned_context, changes):
    reviewed = await review(transport, partitioned_context, hardware_key(), [user(**changes)])
    assert reviewed.choices() == ()
    with pytest.raises(ManagementError, match="eligible user"):
        KeyAssignmentRequest(reviewed.scope, reviewed, "wrong-reference", True)


@pytest.mark.parametrize("key_changes,users", [
    ({}, None), ({}, [{}] * 257), ({}, [{"idUser": "partial"}]),
    ({}, [user(), user()]), ({}, [user(ngsTag={"lixCu": None})]),
    ({"user": {"idUser": "unknown"}}, [user()]),
    ({}, [user(tag={"lixCu": "invented-cu"})]),
    ({"user": {"idUser": "source"}}, [user("source", keyFob={"lixCu": "invented-cu"}), user()]),
    ({"user": {"idUser": "source"}}, [user("source", tag={"lixCu": "invented-cu"}, role="MINIMUM"), user()]),
    ({"user": {"idUser": "source"}}, [user("source", tag={"lixCu": "invented-cu"}), user(tag={"lixCu": "invented-cu"})]),
])
async def test_unknown_or_contradictory_key_owner_cannot_supply_a_review(transport, partitioned_context, key_changes, users):
    with pytest.raises(ManagementError):
        await review(transport, partitioned_context, hardware_key(**key_changes), users)


async def test_legacy_or_forged_target_cannot_derive_a_key_assignment_packet(transport, context, partitioned_context):
    client, calls, _, _ = transport
    legacy = open_scope(context)
    with pytest.raises(ManagementError, match="does not support"):
        await client.key_assignment_review(context, legacy, "a" * 64, Mock())
    assert not calls
    _, _, request = await intent(transport, partitioned_context)
    with pytest.raises(ManagementError, match="Confirm"):
        KeyAssignmentRequest(request.scope, request.original, request.destination_ref, False)
    other_scope = open_scope(partitioned_context)
    with pytest.raises(ManagementError, match="Confirm"):
        KeyAssignmentRequest(other_scope, request.original, request.destination_ref, True)
    reference = request.original.key.reference
    other_review = await review(transport, partitioned_context, hardware_key(lix="different"), [user()])
    assert other_review.key.reference != reference
    with pytest.raises(ManagementError, match="eligible user"):
        KeyAssignmentRequest(other_review.scope, other_review, request.destination_ref, True)


@pytest.mark.parametrize("change", ["key", "source", "destination", "occupied"])
async def test_stale_review_cannot_send_any_mutation(transport, partitioned_context, change):
    client, calls, replies, _ = transport
    row = hardware_key(user={"idUser": "source"})
    users = [user(), user("source", tag={"lixCu": row["lixCu"]})]
    _, _, request = await intent(transport, partitioned_context, row, users)
    latest = deepcopy(users)
    if change == "key":
        row = {**row, "alias": "Concurrent alias"}
    elif change == "source":
        latest[1]["armModesPermissions"][0]["armModes"][0]["userPermissions"]["enterState"] = False
    elif change == "destination":
        latest[0]["role"] = "RESTRICTED"
    else:
        latest[0]["tag"] = {"lixCu": "different-key"}
    replies.extend([roster(row), latest])
    with pytest.raises(ManagementError):
        await client.key_assignment_apply(partitioned_context, request, Mock())
    assert calls[-1][1] == "xSUsers" and len(calls) == 4


@pytest.mark.parametrize("failure", ["unassigned", "permissions", "other slot", "source slot", "source absent", "source permissions", "malformed"])
async def test_acknowledgement_without_full_key_and_user_preservation_is_not_confirmation(transport, partitioned_context, failure):
    client, calls, replies, _ = transport
    row = hardware_key(user={"idUser": "source"})
    users = [user(), user("source", tag={"lixCu": row["lixCu"]}, keyFob={"lixCu": "former-fob"})]
    _, _, request = await intent(transport, partitioned_context, row, users)
    after_row = {**row, "user": {"idUser": "destination"}}
    after_users = deepcopy(users)
    after_users[0]["tag"], after_users[1]["tag"] = {"lixCu": row["lixCu"]}, None
    if failure == "unassigned":
        after_row, after_users = row, users
    elif failure == "permissions":
        after_users[0]["armModesPermissions"][0]["armModes"][0]["userPermissions"]["leaveState"] = True
    elif failure == "other slot":
        after_users[0]["keyFob"] = {"lixCu": "surprise-fob"}
    elif failure == "source slot":
        after_users[1]["keyFob"] = None
    elif failure == "source absent":
        after_users.pop()
    elif failure == "source permissions":
        after_users[1]["appAccess"] = False
    else:
        after_users = None
    replies.extend([roster(row), users, {"res": "OK"}, roster(after_row), after_users])
    assert not (await client.key_assignment_apply(partitioned_context, request, Mock())).confirmed
    assert request.accepted and [root for _, root, _ in calls].count("xSUpdateKey") == 1


async def sms_challenge(transport, context):
    client, _, replies, _ = transport
    row, users, request = await intent(transport, context)
    replies.extend([roster(row), users, denial()])
    with pytest.raises(KeyAssignmentVerificationRequired) as required:
        await client.key_assignment_apply(context, request, Mock())
    return row, users, request, required.value.verification


async def test_sms_is_bound_to_the_exact_review_and_only_replayed_after_ack(transport, partitioned_context, monkeypatch):
    client, calls, replies, _ = transport
    row, users, request, verification = await sms_challenge(transport, partitioned_context)
    assert verification.choices == {"0": "••••18"}
    sibling = KeyAssignmentRequest(request.scope, request.original, request.destination_ref, True)
    with pytest.raises(ManagementError):
        await client.key_assignment_send_sms(partitioned_context, sibling, verification, "0", Mock())
    with pytest.raises(ManagementError, match="six-digit"):
        await client.key_assignment_verify(partitioned_context, request, verification, "0123456", Mock())
    with pytest.raises(ManagementError):
        await client.key_assignment_verify(partitioned_context, request, verification, "012345", Mock())
    assert len(calls) == 5
    original = client._execute_query_direct
    secured = []

    async def execute(query, variables, headers):
        if "Security" in headers:
            secured.append((query.split("(", 1)[0], variables))
        return await original(query, variables, headers)

    monkeypatch.setattr(client, "_execute_query_direct", execute)
    replies.append({"res": "OK"})
    await client.key_assignment_send_sms(partitioned_context, request, verification, "0", Mock())
    replies.extend([roster(row), users, {"res": "OK"}, roster({**row, "user": {"idUser": "destination"}}),
                    [user(tag={"lixCu": row["lixCu"]})]])
    assert (await client.key_assignment_verify(partitioned_context, request, verification, "012345", Mock())).confirmed
    assert secured == [("mutation xSUpdateKey", calls[4][2])]
    assert not verification.choices
    with pytest.raises(ManagementError):
        await client.key_assignment_verify(partitioned_context, request, verification, "012345", Mock())


@pytest.mark.parametrize("phase", ["review", "send", "write", "readback"])
async def test_assignment_timeouts_have_no_automatic_replay(transport, partitioned_context, monkeypatch, phase):
    client, calls, replies, _ = transport
    if phase == "review":
        stall_request(client, monkeypatch, lambda _: True)
        with pytest.raises(ManagementError):
            await client.key_assignment_review(partitioned_context, open_scope(partitioned_context), "a" * 64, Mock())
        assert not calls
        return
    if phase == "send":
        _, _, request, verification = await sms_challenge(transport, partitioned_context)
        stall_request(client, monkeypatch, lambda query: query.startswith("mutation xSSendOtp("))
        with pytest.raises(ManagementError, match="SMS send"):
            await client.key_assignment_send_sms(partitioned_context, request, verification, "0", Mock())
        assert not verification.choices
        return
    row, users, request = await intent(transport, partitioned_context)
    replies.extend([roster(row), users, {"res": "OK"}])
    operation = "mutation xSUpdateKey(" if phase == "write" else "query xSKeys("
    length = 4 if phase == "write" else 5
    stall_request(client, monkeypatch, lambda query: len(calls) == length and query.startswith(operation))
    if phase == "write":
        with pytest.raises(ManagementError):
            await client.key_assignment_apply(partitioned_context, request, Mock())
    else:
        assert not (await client.key_assignment_apply(partitioned_context, request, Mock())).confirmed
    assert len(calls) == length
