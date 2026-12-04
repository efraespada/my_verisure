"""Verify historical incident status from the app's display order."""

import pytest

from custom_components.my_verisure.core.application.incident_history import incident_detail_observation
from custom_components.my_verisure.core.application.incident_reported_status import incident_reported_status


@pytest.mark.parametrize("template,stage,intrusion", [
    ("F1-Cancel-Confia", "closed", False), ("F1-Contingencia", "closed", False),
    ("F1-CEXITO", "closed", False), ("F2-Close-Incident", "closed", False),
    ("F3-Guardian", "responder_verification", False), ("F3-Police", "responder_verification", False),
    ("F3-Cancelacion-Real", "intrusion_confirmed", True), ("F1-Intrusion", "unreported", False),
    ("F2-No-locali", "unreported", False), ("F2-Verify-2", "unreported", False),
    ("F2-Ocupacion", "unreported", False), ("CorrectVerificationEvent", "unreported", False),
    ({}, "unreported", False), ("unknown-private-template", "unreported", False),
])
def test_direct_states_require_recognized_events(template, stage, intrusion):
    assert incident_reported_status([{"template": template, "incomingComment": "private"}]) == {
        "stage": stage, "intrusion_confirmed": intrusion,
    }


@pytest.mark.parametrize("template", ["F2-Cancelacion", "F2-Cancel-FLS", "F3-Cancelacion"])
def test_only_cancellation_with_no_contact_classifies_as_closed_without_contact(template):
    cancellation = {"template": template}
    assert incident_reported_status([cancellation]) == {"stage": "closed", "intrusion_confirmed": False}
    assert incident_reported_status([cancellation, {"template": "F2-No-locali"}]) == {
        "stage": "closed_without_contact", "intrusion_confirmed": False,
    }


@pytest.mark.parametrize("code,reason", [("FB1", "authorized_person"), ("FB2", "animal"), ("FB3", "opening")])
def test_contact_feedback_is_reported_in_the_two_no_contact_stages(code, reason):
    feedback = {"template": f"F2-No-locali-{code}", "contactName": "synthetic-private"}
    assert incident_reported_status([feedback]) == {
        "stage": "contact_feedback_verification", "intrusion_confirmed": False, "contact_feedback": reason,
    }
    assert incident_reported_status([{"template": "F3-Cancelacion"}, feedback, {"template": "F2-No-locali"}]) == {
        "stage": "closed_without_contact", "intrusion_confirmed": False, "contact_feedback": reason,
    }
    assert incident_reported_status([{"template": "F2-Close-Incident"}, feedback]) == {
        "stage": "closed", "intrusion_confirmed": False,
    }


def test_first_recognized_stage_keeps_older_positive_intrusion_and_latest_contact_feedback():
    events = [{"template": template} for template in (
        "F1-Intrusion", "F2-Cancelacion", "F2-No-locali-FB3", "F2-No-locali-FB1", "F3-Cancelacion-Real", "F2-No-locali",
    )]
    assert incident_reported_status(events) == {
        "stage": "closed_without_contact", "intrusion_confirmed": True, "contact_feedback": "opening",
    }
    assert incident_reported_status(events[::-1]) == {"stage": "intrusion_confirmed", "intrusion_confirmed": True}


def test_detail_reverses_provider_order_instead_of_resorting_dates():
    events = [
        {"incidenceNumber": 31, "date": 1780000050, "template": "F3-Cancelacion-Real"},
        {"incidenceNumber": 31, "date": 1780000010, "template": "F2-Close-Incident"},
    ]
    detail = incident_detail_observation(events, 31, "SDVFAST")
    assert [row.event["kind"] for row in detail.events] == ["closed", "confirmed_intrusion"]
    assert detail.summary == {"stage": "closed", "intrusion_confirmed": True}
