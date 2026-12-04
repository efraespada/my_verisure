"""Summarize recognized states in the official incident detail order."""

from collections.abc import Mapping, Sequence
from typing import Literal, NotRequired, TypedDict

IncidentStage = Literal[
    "unreported", "closed", "closed_without_contact", "responder_verification",
    "contact_feedback_verification", "intrusion_confirmed",
]
ContactFeedback = Literal["authorized_person", "animal", "opening"]


class IncidentReportedStatus(TypedDict):
    stage: IncidentStage
    intrusion_confirmed: bool
    contact_feedback: NotRequired[ContactFeedback]


_DIRECT_STAGES: dict[str, IncidentStage] = {
    "F1-Cancel-Confia": "closed",
    "F1-Contingencia": "closed",
    "F1-CEXITO": "closed",
    "F2-Close-Incident": "closed",
    "F3-Guardian": "responder_verification",
    "F3-Police": "responder_verification",
    "F3-Cancelacion-Real": "intrusion_confirmed",
}
_CANCELLED = frozenset({"F2-Cancelacion", "F2-Cancel-FLS", "F3-Cancelacion"})
_CONTACT_FEEDBACK: dict[str, ContactFeedback] = {
    "F2-No-locali-FB1": "authorized_person",
    "F2-No-locali-FB2": "animal",
    "F2-No-locali-FB3": "opening",
}


def incident_reported_status(rows: Sequence[Mapping[str, object]]) -> IncidentReportedStatus:
    """Use the first supported stage in display order and retain direct intrusion evidence."""
    templates = [template for row in rows if isinstance(template := row.get("template"), str)]
    stage: IncidentStage = "unreported"
    for template in templates:
        if template in _DIRECT_STAGES:
            stage = _DIRECT_STAGES[template]
            break
        if template in _CANCELLED:
            stage = "closed_without_contact" if "F2-No-locali" in templates else "closed"
            break
        if template in _CONTACT_FEEDBACK:
            stage = "contact_feedback_verification"
            break
    result: IncidentReportedStatus = {
        "stage": stage,
        "intrusion_confirmed": "F3-Cancelacion-Real" in templates,
    }
    if stage in ("closed_without_contact", "contact_feedback_verification"):
        for template in templates:
            if template in _CONTACT_FEEDBACK:
                result["contact_feedback"] = _CONTACT_FEEDBACK[template]
                break
    return result
