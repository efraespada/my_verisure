"""Operation families cannot share a challenge or extend its original lifetime."""

from dataclasses import dataclass
from math import nextafter
from types import SimpleNamespace

import pytest

from custom_components.my_verisure.core.application.management import ManagementError
from custom_components.my_verisure.core.application.private_sms import (
    PrivateRequest, RequestSmsVerification,
)


@dataclass(frozen=True)
class Lifetime:
    opened_at: float = 10
    deadline: object = 310


@dataclass(frozen=True)
class FirstRequest(PrivateRequest):
    scope: Lifetime


@dataclass(frozen=True)
class OtherRequest(PrivateRequest):
    scope: Lifetime


class FirstVerification(RequestSmsVerification):
    request_type = FirstRequest
    context_name = "first synthetic operation"


class OtherVerification(RequestSmsVerification):
    request_type = OtherRequest
    context_name = "other synthetic operation"


def metadata():
    return {"auth-type": "otp", "auth-code": "10001", "auth-otp-hash": "synthetic-hash",
            "auth-phones": [{"id": 7, "phone": "******01"}]}


def test_factory_deadline_is_admitted_across_a_monotonic_float_precision_boundary():
    opened = 212.0007
    deadline = opened + 300
    assert deadline - opened > 300  # IEEE-754 subtraction can round upward.
    request = FirstRequest(Lifetime(opened, deadline))
    challenge = FirstVerification.open(request, metadata(), now=opened)
    assert challenge.choices == {"0": "••••01"}


def test_even_one_float_step_beyond_the_original_maximum_deadline_is_rejected():
    opened = 212.0007
    extended = nextafter(opened + 300, float("inf"))
    with pytest.raises(ManagementError):
        FirstVerification.open(FirstRequest(Lifetime(opened, extended)), metadata(), now=opened)


def test_nominal_operation_family_and_request_identity_are_required_before_send():
    first, other = FirstRequest(Lifetime()), OtherRequest(Lifetime())
    for verification, request in [(RequestSmsVerification, first),
                                  (FirstVerification, other), (OtherVerification, first),
                                  (FirstVerification, PrivateRequest())]:
        with pytest.raises(ManagementError):
            verification.open(request, metadata(), now=10)
    challenge = FirstVerification.open(first, metadata(), now=10)
    with pytest.raises(ManagementError):
        challenge.start_send(FirstRequest(Lifetime()), "0", now=10)
    assert challenge.start_send(first, "0", now=10) == {"recordId": 7, "otpHash": "synthetic-hash"}
    assert not challenge.sms_acknowledged
    challenge.mark_sent(first, now=11)
    assert challenge.sms_acknowledged
    header = challenge.start_confirmation(first, "012345", now=12)
    assert '"token": "012345"' in header and challenge.choices == {}
    assert challenge._request is None and challenge._hash == "" and challenge._deadline == 0
    with pytest.raises(ManagementError):
        challenge.start_send(first, "0", now=12)


@pytest.mark.parametrize("scope", [None, SimpleNamespace(), Lifetime(-1, 299),
    Lifetime(10, float("nan")), Lifetime(10, 10), Lifetime(10, 311),
    Lifetime(True, 310), Lifetime(10, "310")])
def test_malformed_or_extended_lease_never_opens_sms(scope):
    with pytest.raises(ManagementError):
        FirstVerification.open(FirstRequest(scope), metadata(), now=10)


def test_the_challenge_keeps_its_original_deadline_even_if_a_future_packet_is_mutable():
    scope = SimpleNamespace(opened_at=10, deadline=310)
    request = FirstRequest(scope)
    challenge = FirstVerification.open(request, metadata(), now=10)
    scope.deadline = 900
    with pytest.raises(ManagementError):
        challenge.start_send(request, "0", now=310)
    assert challenge._request is None and challenge._deadline == 0


def test_unopened_verification_is_closed_and_explicit_close_is_idempotent():
    challenge = FirstVerification()
    assert not challenge.sms_acknowledged and challenge.choices == {}
    challenge.close()
    challenge.close()
    with pytest.raises(ManagementError):
        challenge.mark_sent(FirstRequest(Lifetime()), now=10)
