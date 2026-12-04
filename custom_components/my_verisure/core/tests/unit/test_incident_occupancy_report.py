"""Exercise the complete report request constructor and its selection lease."""

import pytest

from custom_components.my_verisure.core.application.incident_history import (
    IncidentHistoryScope, IncidentSelections, incident_detail_observation, incident_history_observation,
)
from custom_components.my_verisure.core.application.incident_occupancy_report import prepare_occupancy_report
from custom_components.my_verisure.core.application.management import ManagementError


def event(template, **fields):
    return {"incidenceNumber": 31, "template": template, **fields}


OCCUPANCY = event("F2-Ocupacion")


@pytest.mark.parametrize("number,rows", [(True, []), (0, []), (2147483648, []), (31, [OCCUPANCY] * 257)])
def test_invalid_graphql_number_and_input_bound(number, rows):
    with pytest.raises(ManagementError):
        prepare_occupancy_report(number, rows, "SDVFAST")


@pytest.mark.parametrize("rows", [[], [event("F3-Cancelacion-Real")]])
def test_report_requires_the_occupancy_marker(rows):
    assert prepare_occupancy_report(31, rows, "SDVFAST") is None


def test_marker_alone_still_requests_the_report_without_descriptions():
    report = prepare_occupancy_report(31, [OCCUPANCY, event({}), event("F2-Close-Incident")], "SDVFAST")
    assert report is not None
    assert report.variables() == {"incidenceNumber": 31, "eventType": "F2-Ocupacion", "input": []}


def test_prepares_ordered_bounded_descriptions_and_preserves_wire_placeholders():
    rows = [
        OCCUPANCY, event("F2-Close-Incident"), event("F3-Guardian"), event("F2-Cancelacion"),
        event("F1-CEXITO"), event("F1-Intrusion", zone="YR02", modeDev="E_retardado", area="private-area"),
        event("F2-Contacts-round", contactName="private-contact", eventId=21),
        event("F3-Incoming", incomingComment="private-comment"),
        event("F1-Intrusion", zone="VR00"), event("F1-Intrusion", zone="VR"), event("F1-Intrusion", zone="invented"),
        event("F1-Intrusion"), event("F1-Intrusion", zone="☃１"), event("F1-Intrusion", zone="FR5"),
        event("F3-Imagen-Informe", date=10), event("F3-Imagen-Informe", date=0, incidenceDate=12),
        event("F3-Imagen-Informe", date="15"), event("F3-Imagen-Informe", date=11),
        event("F1-Wifi-Sensing"), event("F3-Imagen-Validada"), event("F1-Wifi-Sensing"),
    ]
    report = prepare_occupancy_report(31, rows, "SDVFAST")
    assert report is not None
    result = report.variables()
    assert result.keys() == {"incidenceNumber", "eventType", "input", "labelsInput"}
    assert result["incidenceNumber"] == 31 and result["eventType"] == "F2-Ocupacion"
    assert [row["template"] for row in result["input"]] == [
        "F1-Wifi-Sensing", "F3-Imagen-Informe", "PresenseAnalysis", "F1-Intrusion", "F3-Incoming",
        "F2-Contacts-round", "Inmediate24h", "F1-CEXITO", "NoMovementDetected", "F2-Cancelacion",
        "CorrectVerificationEvent", "F3-Guardian",
    ]
    assert result["labelsInput"] == {"ZONE": [
        {"code": "FR5", "text": "detector de humo"}, {"code": "VR", "text": "fotodetector"},
        {"code": "YR02", "text": "fotodetector"},
    ]}
    rendered = repr(result)
    assert all(f"%{placeholder}%" in rendered for placeholder in ("AREA", "ZONE", "CONTACTNAME", "CONTACTNUMBER"))
    assert all(value not in rendered for value in ("private-", "invented", "☃"))


def test_unvalidated_image_and_absent_responder_do_not_contribute_descriptions():
    report = prepare_occupancy_report(31, [OCCUPANCY, event("F3-Imagen-Informe"), event("F3-Cancelacion")], "SDVFAST")
    assert report is not None
    assert report.variables() == {"incidenceNumber": 31, "eventType": "F2-Ocupacion", "input": [{
        "template": "F3-Cancelacion", "title": "Alarma cancelada", "body": "La central cerró la señal de alarma.",
    }]}


@pytest.mark.parametrize("panel,interface,device,user,typed,placeholder,default", [
    ("SDVFAST", "TI", "TI", "invented-person", True, "USERLABEL", False),
    ("SDVFAST", "KF", "PC", None, False, "USERLABEL", False),
    ("SDVFAST", [], "unknown", None, False, "USERLABEL", False),
    ("SDVFAST", "outside", [], None, False, "USERLABEL", False),
    ("SDVECU", "KF", "BT", "invented-person", True, "USERNAME", False),
    ("SDVECU", "VV", "HF", None, True, "USERNAME", True),
    ("SDVECU", "TI", "CU", None, False, "USERNAME", True),
])
def test_disarm_preserves_the_panel_interface_and_only_the_authorized_code_labels(
    panel, interface, device, user, typed, placeholder, default,
):
    report = prepare_occupancy_report(31, [OCCUPANCY, event(
        "F1-DX", interfaceType=interface, userDeviceType=device, userName=user, userDeviceLabel="invented-label",
    )], panel)
    assert report is not None
    result = report.variables()
    [description] = result["input"]
    assert description["template"] == "F1-DX" and f"%{placeholder}%" in description["body"]
    assert ("interfaceTypes" in description) is typed
    assert ("%INTERFACETYPE%" in description["body"]) is typed
    assert bool(result.get("labelsInput", {}).get("USERNAME")) is default
    assert "invented-" not in repr(result)


def test_report_reference_rotates_and_rejects_another_actor_selection_or_provider_number():
    state = IncidentSelections()
    scope = IncidentHistoryScope("a" * 64)
    roster = incident_history_observation({"incidences": [{"incidenceNumber": 31}, {"incidenceNumber": 32}]})
    second, first = (row["reference"] for row in state.publish(scope, "browser", roster, now=0)["incidents"])
    first_detail = incident_detail_observation([OCCUPANCY, event("F1-CEXITO")], 31, "SDVFAST")
    second_detail = incident_detail_observation([{"incidenceNumber": 32, "template": "F1-CEXITO"}], 32, "SDVFAST")
    assert "report_reference" not in state.publish_detail(scope, "browser", second, second_detail, now=1)
    ref = state.publish_detail(scope, "browser", first, first_detail, now=2)["report_reference"]
    assert state.require_report(scope, "browser", first, ref, now=3) is first_detail.report
    for actor, incident, candidate in (("other", first, ref), ("browser", second, ref), ("browser", first, "e" * 32)):
        with pytest.raises(ManagementError):
            state.require_report(scope, actor, incident, candidate, now=3)
    foreign = state.publish_detail(scope, "browser", second, first_detail, now=3)["report_reference"]
    with pytest.raises(ManagementError):
        state.require_report(scope, "browser", second, foreign, now=3)
    state.publish_detail(scope, "browser", first, second_detail, now=3)
    with pytest.raises(ManagementError):
        state.require_report(scope, "browser", first, ref, now=3)
    last = state.publish_detail(scope, "browser", first, first_detail, now=4)["report_reference"]
    assert last != ref
    with pytest.raises(ManagementError):
        state.require_report(scope, "browser", first, last, now=300)
