"""Verify the VDoc owner scope and typed SMS request policy."""

from dataclasses import replace
from unittest.mock import AsyncMock, Mock

import pytest

from custom_components.my_verisure.core.application.contract_document import (
    ContractAccess, ContractDialogue, ContractRequest, ContractVerification, ContractVerificationRequired,
)
from custom_components.my_verisure.core.application.management import ManagementContext, ManagementError

ATTR = {"key": "contractProvider", "value": "vDoc"}
GRANT = {"generic_config": {"attributes": [ATTR]}}
CONTEXT = ManagementContext("sample", "SDVFAST", "sample-caps", {"512": GRANT})
AUTH = {"auth-type": "otp", "auth-code": "10001", "auth-otp-hash": "fixture",
        "auth-phones": [{"id": 0, "phone": "+34 000 000 012"}]}


@pytest.mark.parametrize("changes, session", [
    ({"services": {}}, "same"), ({"services": {"512": {"generic_config": {"attributes": [
        {"key": "contractProvider", "value": "ironMountain"},
    ]}}}}, "same"),
    ({"panel": "unknown"}, "same"), ({"capabilities": ""}, "same"), ({}, ""), ({}, None), ({}, 12),
])
def test_positive_entitlement(changes, session):
    with pytest.raises(ManagementError):
        ContractAccess.open(replace(CONTEXT, **changes), session)


def test_scope_and_expiry_are_exact():
    access = ContractAccess.open(CONTEXT, "same")
    assert len(access.binding) == 64
    access.require_context(CONTEXT, "same")
    with pytest.raises(ManagementError):
        access.require_context(CONTEXT, "different")
    clock = Mock(return_value=4.0)
    dialogue = ContractDialogue(access, "actor-a", clock)
    dialogue.require_live()
    clock.return_value = 304.0
    with pytest.raises(ManagementError):
        dialogue.require_live()
    dialogue.close()
    clock.return_value = 5.0
    with pytest.raises(ManagementError):
        dialogue.require_live()


def flow():
    clock = Mock(return_value=40.0)
    dialogue = ContractDialogue(ContractAccess.open(CONTEXT, "same"), "actor", clock)
    repository = Mock(
        contract_read=AsyncMock(), contract_send=AsyncMock(), contract_verify=AsyncMock(),
    )
    return dialogue, repository


@pytest.mark.parametrize("outcome", ["wrong_type", "wrong_request", "lost_access"])
async def test_invalid_or_late_proof_never_publishes_a_phone(outcome):
    dialogue, repository = flow()
    guard = Mock()
    if outcome == "wrong_type":
        proof = object()
    else:
        request = ContractRequest(dialogue.request.scope) if outcome == "wrong_request" else dialogue.request
        proof = ContractVerification.open(request, AUTH, now=40)
    if outcome == "lost_access":
        guard.side_effect = [None, ManagementError("lost")]
    repository.contract_read.side_effect = ContractVerificationRequired(proof)
    with pytest.raises(ManagementError):
        await dialogue.execute("read", None, CONTEXT, repository, guard)
    assert dialogue.verification is None
    if isinstance(proof, ContractVerification):
        assert proof.choices == {}


async def test_send_requires_positive_provider_acknowledgement():
    dialogue, repository = flow()
    proof = ContractVerification.open(dialogue.request, AUTH, now=40)
    repository.contract_read.side_effect = ContractVerificationRequired(proof)
    assert (await dialogue.execute("read", None, CONTEXT, repository, Mock()))["step"] == "phone"
    for command, value in (("read", "unexpected"), ("send", "11"), ("send", None), ("verify", "123456")):
        with pytest.raises(ManagementError):
            await dialogue.execute(command, value, CONTEXT, repository, Mock())
    repository.contract_send.assert_not_awaited()
    with pytest.raises(ManagementError):
        await dialogue.execute("send", "0", CONTEXT, repository, Mock())
    repository.contract_send.assert_awaited_once()
    assert proof.choices and not proof.sms_acknowledged
    dialogue.close()
    assert not proof.choices


async def test_confirm_accepts_only_the_current_code_step():
    dialogue, repository = flow()
    proof = ContractVerification.open(dialogue.request, AUTH, now=40)
    repository.contract_read.side_effect = ContractVerificationRequired(proof)
    await dialogue.execute("read", None, CONTEXT, repository, Mock())

    async def send(context, request, supplied, choice, guard):
        supplied.start_send(request, choice, now=40)
        supplied.mark_sent(request, now=40)

    repository.contract_send.side_effect = send
    assert (await dialogue.execute("send", "0", CONTEXT, repository, Mock()))["step"] == "code"
    for command, value in (("send", "0"), ("verify", "not-a-code")):
        with pytest.raises(ManagementError):
            await dialogue.execute(command, value, CONTEXT, repository, Mock())
    repository.contract_verify.assert_not_awaited()
