"""Verify official keypad identity, access and level projection."""

from dataclasses import replace

import pytest

from custom_components.my_verisure.core.api.mappers.device_mapper import device_from_dto, device_to_dto
from custom_components.my_verisure.core.api.models.dto.device_dto import DeviceDTO
from custom_components.my_verisure.core.application.management import ManagementContext, ManagementError
from custom_components.my_verisure.core.application.svk_sound import (
    SvkSoundReview, SvkSoundScope, SvkSoundSnapshot, SvkSoundTarget, svk_sound_levels,
    svk_sound_settings, svk_sound_snapshot, svk_sound_targets,
)


def keypad(identifier, zone, *, serial=None, active=True):
    return {"id": identifier, "type": "VV", "code": "5", "id_service": "508", "is_active": active,
            "serial_number": serial, "zone_id": zone}


def snapshot(rows):
    return {"detailed_installation": {"installation": {"numinst": "synthetic", "devices": rows}}}


@pytest.mark.parametrize("zone", ["VV07", None, 7])
def test_wire_identity_survives_without_changing_preexisting_snapshot_shapes(zone):
    raw = {"id": "ID", "code": "5", "name": "Synthetic", "type": "VV", "subtype": None,
           "remoteUse": True, "idService": "508", "isActive": True, "zoneId": zone}
    dto = DeviceDTO.from_dict(raw)
    device = device_from_dto(dto)
    restored = device_to_dto(device)
    if isinstance(zone, str):
        assert device.dict()["zone_id"] == zone
        assert restored.dict()["zoneId"] == zone
    else:
        assert "zone_id" not in device.dict()
        assert "zoneId" not in restored.dict()


def test_targets_keep_only_active_exact_zones_and_exclude_collisions():
    rows = [keypad("first", "VV21", serial="synthetic-serial"), keypad("shared", "VV22"),
            keypad("inactive-duplicate", "VV22", active=False), keypad("invalid-zone", "other"),
            keypad("no-zone", None), keypad("inactive", "VV23", active=False),
            keypad([], "VV24"), {**keypad("different-family", "VV25"), "type": "MG"}, None]
    selected = svk_sound_targets("entry", "synthetic", snapshot(rows))
    [target] = selected
    assert target.zone == "VV21" and target.serial == "synthetic-serial" and target.reference.startswith("physical_")
    assert selected == svk_sound_targets("entry", "synthetic", snapshot(list(reversed(rows))))
    assert not svk_sound_targets("entry", "other", snapshot(rows))
    assert not svk_sound_targets("entry", "synthetic", None)
    assert not svk_sound_targets("entry", "synthetic", snapshot("invalid"))
    assert not svk_sound_targets("entry", "synthetic", snapshot([keypad(str(i), f"VV{i}") for i in range(65)]))


@pytest.mark.parametrize("serial", [False, "", "  ", "x" * 129, "line\nbreak"])
def test_optional_serial_never_replaces_hardware_identity(serial):
    [target] = svk_sound_targets("entry", "synthetic", snapshot([keypad("verified", "VV02", serial=serial)]))
    assert target.serial is None and target.zone == "VV02"


def test_scope_requires_service_508_and_binds_the_roster_and_current_session():
    context = ManagementContext("synthetic", "SDVECUD", "caps", {"508": {}})
    target = SvkSoundTarget("physical_" + "1" * 64, "VV02", "synthetic-serial")
    scope = SvkSoundScope.open(context, "session", (target,))
    scope.require_context(context, "session")
    assert scope.target(target.reference) == target
    with pytest.raises(ManagementError):
        scope.target("other")
    with pytest.raises(ManagementError):
        scope.require_context(context, "another-session")
    assert scope != SvkSoundScope.open(context, "session", (replace(target, zone="VV03"),))
    assert scope != SvkSoundScope.open(context, "session", (replace(target, serial="another-serial"),))
    for changed, token, targets in [
        (replace(context, panel="UNKNOWN"), "session", (target,)),
        (replace(context, services={"97": {}}), "session", (target,)),
        (replace(context, capabilities=""), "session", (target,)),
        (context, "session", ()), (context, None, (target,)), (context, "", (target,)),
    ]:
        with pytest.raises(ManagementError):
            SvkSoundScope.open(changed, token, targets)


def test_project_only_known_level_settings_and_reject_wrong_hardware():
    target = SvkSoundTarget("physical_" + "1" * 64, "VV09", "serial")
    raw = {"zoneId": "VV09", "serialNumber": "serial", "beepsEntryExitFeedbackDb": 62,
           "soundsDb": 85, "voiceDb": 75, "location": "synthetic-private"}
    assert svk_sound_levels(raw, target) == {"entry_exit": 62, "general": 85, "voice": 75}
    assert svk_sound_levels({**raw, "beepsEntryExitFeedbackDb": 99, "soundsDb": True, "voiceDb": "90"}, target) == {
        "entry_exit": None, "general": None, "voice": None,
    }
    assert svk_sound_levels({"zoneId": "VV09"}, replace(target, serial=None)) == {
        "entry_exit": None, "general": None, "voice": None,
    }
    for payload in ({**raw, "zoneId": "VV08"}, {**raw, "serialNumber": "changed"}, {"zoneId": "VV09"}):
        with pytest.raises(ManagementError):
            svk_sound_levels(payload, target)


PRESETS = {"entry_exit": 62, "general": 77, "voice": 90}


@pytest.mark.parametrize("invalid", [None, [], {}, {**PRESETS, "extra": 1}, {**PRESETS, "entry_exit": True},
                                      {**PRESETS, "general": 82}, {**PRESETS, "voice": "90"}, {**PRESETS, "voice": None}])
def test_write_accepts_only_the_three_exact_presets(invalid):
    assert svk_sound_settings(PRESETS) == PRESETS
    with pytest.raises(ManagementError):
        svk_sound_settings(invalid)


def test_review_binds_the_exact_reported_keypad_levels_and_one_current_actor():
    target = SvkSoundTarget("physical_" + "1" * 64, "VV09", None)
    payload = {"zoneId": "VV09", "serialNumber": "serial", "beepsEntryExitFeedbackDb": 62, "soundsDb": 77, "voiceDb": 90}
    snapshot = svk_sound_snapshot(payload, target)
    assert snapshot == SvkSoundSnapshot(PRESETS, "serial") and snapshot.editable
    assert not svk_sound_snapshot({**payload, "serialNumber": ""}, target).editable
    assert not svk_sound_snapshot({**payload, "voiceDb": 85}, target).editable
    scope = SvkSoundScope("scope", (target,))
    review = SvkSoundReview("token", scope, target.reference, "actor", snapshot.fingerprint(), 10.0)
    desired = svk_sound_settings({**PRESETS, "entry_exit": 85})
    assert review.variables(snapshot, desired) == {"beepsEntryExitFeedbackDb": 85, "soundsDb": 77, "voiceDb": 90}
    args = [scope, target.reference, "actor", "token", 9.0]
    review.require(*args)
    for index, value in enumerate((replace(scope, binding="another"), "another-device", "another-actor", "another-token", 10.0)):
        changed = args.copy()
        changed[index] = value
        with pytest.raises(ManagementError):
            review.require(*changed)
    for observed in (replace(snapshot, serial="replaced"), replace(snapshot, levels={**PRESETS, "voice": 82})):
        with pytest.raises(ManagementError):
            review.variables(observed, desired)
    incomplete = replace(snapshot, serial=None)
    with pytest.raises(ManagementError):
        replace(review, baseline=incomplete.fingerprint()).variables(incomplete, desired)
