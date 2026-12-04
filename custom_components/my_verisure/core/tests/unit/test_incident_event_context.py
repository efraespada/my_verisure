"""Verify category and context projection from synthetic official event rows."""

import pytest

from custom_components.my_verisure.core.application.incident_event_context import incident_event_context


@pytest.mark.parametrize("template,kind", [
    ("F1-Cancel-Confia", "cancelled"), ("F1-Contingencia", "cancelled"), ("F2-Cancelacion", "cancelled"),
    ("F2-Cancel-FLS", "cancelled"), ("F3-Cancelacion", "cancelled"), ("F1-CEXITO", "remained_armed"),
    ("F2-No-locali", "contacts_unreached"), ("F2-No-locali-FB1", "authorized_person_reported"),
    ("F2-No-locali-FB2", "animal_reported"), ("F2-No-locali-FB3", "opening_reported"),
    ("F2-Ocupacion", "occupancy"), ("F3-Client", "authorized_person_en_route"),
    ("F3-Client-DESPCLI", "authorized_person_en_route"), ("F3-Client-GESTCLI", "authorized_person_checking"),
    ("F3-ZV-Shoot", "zerovision"), ("F3-Cancelacion-Real", "confirmed_intrusion"),
    ("PresenseAnalysis", "risk_assessment"), ("NoMovementDetected", "no_movement_detected"),
    ("Inmediate24h", "movement_detected"), ("CorrectVerificationEvent", "guard_verification"),
    ("F1-Wifi-Sensing", "wifi_sensing"), ("unknown-private-template", "other"), ({}, "other"),
])
def test_direct_categories_do_not_attest_context_from_other_templates(template, kind):
    untrusted = {"zone": "YR09", "modeDev": "E_retardado", "eventId": 22,
                 "userDeviceType": "PC", "interfaceType": "TI", "incomingComment": "private"}
    assert incident_event_context(untrusted, template) == (kind, {})


@pytest.mark.parametrize("raw,expected", [
    ({"userDeviceType": "PC", "interfaceType": "TI"}, {"credential": "pin", "interface": "tag_reader"}),
    ({"userDeviceType": "TI", "interfaceType": "RR"}, {"credential": "tag", "interface": "remote_request"}),
    ({"userDeviceType": "HF", "interfaceType": "UU"}, {"credential": "hands_free_remote", "interface": "unknown"}),
    ({"userDeviceType": "private", "interfaceType": "private"}, {}),
    ({"userDeviceType": {}, "interfaceType": 42}, {}),
])
def test_disarm_codes_are_separate_from_private_values(raw, expected):
    assert incident_event_context({**raw, "userName": "private", "userDeviceLabel": "private"}, "F1-DX") == ("disarmed", expected)
    assert incident_event_context(raw, "F1-DX-FAST-MYVERISURE") == ("disarmed", {"interface": "my_verisure"})


@pytest.mark.parametrize("raw,expected", [
    ({"zone": "YR09", "modeDev": "E_retardado"}, {"device_family": "photo_detector", "entry_delay": True}),
    ({"zone": "J204"}, {"device_family": "sentinel"}),
    ({"zone": "FR5"}, {"device_family": "smoke_detector"}),
    ({"zone": "unknown-private09", "modeDev": "true"}, {}),
    ({"zone": 21, "modeDev": True}, {}),
    ({"zone": "YR００", "modeDev": "E_retardado"}, {"entry_delay": True}),
])
def test_intrusion_only_publishes_family_and_reported_delay(raw, expected):
    assert incident_event_context({**raw, "area": "private", "serialNumber": "private"}, "F1-Intrusion") == (
        "intrusion_signal", expected,
    )


@pytest.mark.parametrize("event,context", [
    (20, {"contact_position": 1}), ("25", {"contact_position": 6}), (23, {"contact_position": 4}),
    (26, {}), ("020", {}), (True, {}), (20.0, {}), (None, {}),
])
def test_contact_round_uses_only_official_action_plan_positions(event, context):
    assert incident_event_context({"eventId": event, "contactName": "private", "contactPhone": "private"},
                                  "F2-Contacts-round") == ("contact_round", context)


def test_verification_channels_follow_the_template():
    assert incident_event_context({}, "F2-Verify-1") == ("verification", {"verification_method": "panel"})
    assert incident_event_context({}, "F2-Verify-2") == ("verification", {"verification_method": "landline"})
