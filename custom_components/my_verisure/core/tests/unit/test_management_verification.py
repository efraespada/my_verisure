"""Ordinary visit services surface proof requirements and never send SMS."""

# flake8: noqa: F811
import pytest
from unittest.mock import AsyncMock

from custom_components.my_verisure.core.application.management import ManagementAction, ManagementError
from custom_components.my_verisure.core.application.management_access import (
    ManagementInterventionRequired, ManagementVerificationRequired,
)
from .test_management_client import (  # noqa:F401
    appointments, transport, _maintenance_snapshot, _maintenance_availability,
)


@pytest.mark.parametrize("phase", ["list", "capacity", "write", "readback"])
@pytest.mark.parametrize("kind", ["OTP", "OTP-DEVICE", "OTP-BIOMET", None, ""])
async def test_visit_challenges_are_typed_intervention_without_sms_or_retry(transport, appointments, phase, kind):
    client, calls, replies, _ = transport
    context, reference = appointments
    root = "xSAppointmentCapacity" if phase == "capacity" else "xSScheduleAppointment" if phase == "write" else "xSListAppointment"
    prefix = [] if phase == "list" else [_maintenance_snapshot()]
    if phase in ("write", "readback"):
        prefix.append(_maintenance_availability())
    if phase == "readback":
        prefix.append({"res": "OK"})
    denied = {"data": {root: None}, "errors": [{"name": "SecurityError", "path": [root], "data": {"auth-type": kind, "auth-code": "10001", "auth-otp-hash": "PRIVATE", "auth-phones": [{"id": 7, "phone": "PRIVATE"}]}}]}
    replies.extend([*prefix, denied])
    with pytest.raises(ManagementError) as error:
        await client.execute(ManagementAction.SCHEDULE_MAINTENANCE, context, None, {"appointment_ref": reference, "date": "2027-01-09", "slot": "9-13", "confirm": True})
    assert type(error.value).__name__ == "ManagementVerificationRequired"
    assert error.value.reason == ("sms_verification_required" if kind == "OTP" else "official_app_verification_required")
    assert error.value.operation_accepted is (phase == "readback")
    assert "PRIVATE" not in repr(error.value.__dict__) and "PRIVATE" not in str(error.value)
    assert len(calls) == len(prefix) + 1 and not replies
    assert not any(name == "xSSendOtp" for _, name, _ in calls)


@pytest.mark.parametrize("values", [{"sms": None}, {"sms": True, "operation_accepted": 1}])
def test_ambiguous_verification_metadata_cannot_construct_an_outcome(values):
    with pytest.raises(ManagementError):
        ManagementVerificationRequired(**values)


@pytest.mark.parametrize("values", [{"action": None}, {"action": ManagementAction.LIST_MAINTENANCE, "reason": "unknown"}, {"action": ManagementAction.LIST_MAINTENANCE, "operation_accepted": 1}])
def test_intervention_projection_accepts_only_known_codes(values):
    with pytest.raises(ManagementError):
        ManagementInterventionRequired(**values)


@pytest.mark.parametrize("kind", ["OTP", "OTP-DEVICE"])
async def test_cancellation_confirmation_challenge_also_preserves_acceptance(transport, appointments, kind):
    client, calls, replies, _ = transport
    context, reference = appointments
    denied = {"data": {"xSListAppointment": None}, "errors": [{"name": "SecurityError", "path": ["xSListAppointment"], "data": {"auth-type": kind, "auth-code": "10001"}}]}
    replies.extend([_maintenance_snapshot(), {"res": "OK"}, denied])
    with pytest.raises(ManagementVerificationRequired) as error:
        await client.execute(ManagementAction.CANCEL_MAINTENANCE, context, None, {"appointment_ref": reference, "reason": "dontWant", "confirm": True})
    assert error.value.operation_accepted and len(calls) == 3


@pytest.mark.parametrize("value", [None, [], False])
async def test_non_object_response_is_unavailable_without_a_manufactured_challenge(transport, appointments, monkeypatch, value):
    client, _, _, _ = transport
    context, _ = appointments
    wire = AsyncMock(return_value=value)
    monkeypatch.setattr(client, "_execute_query_direct", wire)
    with pytest.raises(ManagementError) as error:
        await client.execute(ManagementAction.LIST_MAINTENANCE, context, None, {})
    assert not isinstance(error.value, ManagementVerificationRequired)
    wire.assert_awaited_once()
