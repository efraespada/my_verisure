"""Selective projection of camera scope and raw inventory facts."""

from dataclasses import replace

import pytest

from custom_components.my_verisure.core.application.connected_camera_inventory import CameraInventoryScope, camera_inventory
from custom_components.my_verisure.core.application.management import ManagementContext, ManagementError


def camera_fixture():
    return {"res": "OK", "cameras": [{"alias": "<b>Patio</b>", "serial": "synth-a", "model": "SYN1", "brand": "Samsung",
        "password": "synthetic-private-secret", "config": [
            {"name": "CONFIGURATION", "enabled": False, "reason": "synthetic-private-reason"},
            {"name": "INITIATE_STREAMING", "enabled": True}, {"name": "BLACKLISTED", "enabled": False},
    ]}], "pir": [{"type": "YP", "deviceId": "04", "alias": "Foto"}], "vc4": [], "verisure": None,
        "arlo": {"catalog": [], "custom": [{"serial": "synth-AR", "alias": None, "model": "CAM1"}]},
        "xmpp": {"password": "synthetic-private-token"}}


def camera_service(attributes):
    return {"generic_config": {"attributes": attributes}}


@pytest.mark.parametrize("panel", ["SDVFAST", "SDVECUD"])
def test_scope_matches_profile_and_exact_official_camera_type_precedence(panel):
    service = camera_service([{"key": "Samsung"}, {"key": "VC4 Camera"}, {"key": "Verisure Camera"}, {"key": "Samsung"}])
    context = ManagementContext("synthetic", panel, "caps", {"91": service})
    scope = CameraInventoryScope.open(context, "session")
    assert scope.camera_types == ("Samsung", "Verisure Camera")
    scope.require_context(context, "session")
    with pytest.raises(ManagementError):
        scope.require_context(replace(context, services={"91": camera_service([{"key": "VC4 Camera"}])}), "session")
    with pytest.raises(ManagementError):
        scope.require_context(context, "new-session")
    for bad, session in [(replace(context, panel="unknown"), "session"), (replace(context, services={}), "session"),
                         (replace(context, capabilities=""), "session"), (context, None), (context, "")]:
        with pytest.raises(ManagementError):
            CameraInventoryScope.open(bad, session)
    assert CameraInventoryScope.open(replace(context, services={"91": {}}), "session").camera_types == ()
    assert CameraInventoryScope.open(replace(context, services={"91": camera_service([{"key": "VC4 Camera"}])}), "session").camera_types == ("VC4 Camera",)


@pytest.mark.parametrize("attributes", [False, [{}] * 65, [None], [{"key": " "}], [{"key": "x" * 81}], [{"key": "a\nb"}]])
def test_malformed_official_type_filter_cannot_widen_read(attributes):
    with pytest.raises(ManagementError):
        CameraInventoryScope.open(ManagementContext("synthetic", "SDVFAST", "caps", {"91": camera_service(attributes)}), "session")


def test_camera_projection_excludes_passwords_reasons_and_identifiers():
    by_family = {row["family"]: row for row in camera_inventory(camera_fixture())}
    assert by_family["samsung"]["cameras"] == [{"alias": "<b>Patio</b>", "brand": "Samsung", "model": "SYN1",
        "capabilities": {"streaming": True, "gallery": None, "settings": False, "snapshot": None, "streaming_blocked": False}}]
    assert by_family["vc4"]["cameras"] == [] and by_family["verisure"]["cameras"] is None
    assert by_family["photo_detector"]["cameras"][0]["model"] == "YP"
    assert by_family["arlo_installation"]["cameras"][0]["model"] == "CAM1"
    assert "synthetic-private-" not in repr(by_family) and "synth-a" not in repr(by_family)
    assert all(row["cameras"] is None for row in camera_inventory({"arlo": None}))


def test_duplicate_identity_and_invalid_metadata_do_not_become_camera_facts():
    packet = {"cameras": [{"serial": "x"}, {"serial": "X"}, None, {"serial": "---"},
        {"serial": "readable", "alias": " ", "brand": "x" * 129, "type": "a\nb", "config": [
            None, {"name": 8}, {"name": "unfamiliar"}, {"name": "CONFIGURATION", "enabled": True},
            {"name": "TAKE_SNAPSHOT", "enabled": 1}, {"name": "CONFIGURATION", "enabled": False},
        ]}], "vc4": [{}] * 65, "arlo": {"catalog": [{"serial": "a", "config": [{}] * 65}]}}
    by_family = {row["family"]: row for row in camera_inventory(packet)}
    row = by_family["samsung"]
    assert row["omitted"] == 4
    assert row["cameras"] == [{"alias": None, "brand": None, "model": None,
        "capabilities": dict.fromkeys(("streaming", "gallery", "settings", "snapshot", "streaming_blocked"))}]
    assert by_family["vc4"]["cameras"] is None
    assert by_family["arlo_linked"]["cameras"][0]["capabilities"]["settings"] is None
