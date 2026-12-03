"""The default user-edit protocol preserves a validated full original input."""

from copy import deepcopy
from dataclasses import replace
import json
from pathlib import Path

import pytest

from custom_components.my_verisure.core.application.legacy_user_pin import (
    LegacyUserPinChange, LegacyUserPinSnapshot,
)
from custom_components.my_verisure.core.application.management import ManagementError

FIXTURE = json.loads((Path(__file__).parents[1] / "fixtures/user_pin_legacy.json").read_text())


def user(**changes):
    return {**deepcopy(FIXTURE["raw_user"]), **changes}


def test_legacy_variables_match_the_independent_official_normalizer_fixture():
    original = LegacyUserPinSnapshot.parse(user())
    intent = LegacyUserPinChange(original, FIXTURE["desired"], False)
    assert intent.variables(LegacyUserPinSnapshot.parse(user())) == FIXTURE["expected_variables"]
    wire = intent.variables(original)
    wire["input"]["tag"]["lixCu"] = "foreign"
    wire["dataToUpdate"].append("password")
    assert intent.variables(original) == FIXTURE["expected_variables"]
    assert original.target.assignment_count == 1 and original.target.editable
    assert all(value not in repr(intent) for value in ("0427", "synthetic-login", "example.invalid"))
    assert all(value not in repr(original) for value in ("synthetic-login", "example.invalid"))


def test_legacy_full_input_preserves_nulls_false_empty_dates_modes_and_each_assignment():
    values = user(alias="", email="", phone=None, hasPin=False, appAccess=None, tag=None,
                  keyFob={"alias": "", "color": None, "lixCu": 12},
                  ngsTag={"alias": None, "color": "", "lixCu": "ngs",
                          "physicalTechnology": None, "security": "1", "mechanics": "0"},
                  periods=[{"day": 1, "from": "08:00", "to": "12:00"},
                           {"day": None, "from": None, "to": ""}],
                  armModesPermissions=[{"id": "P1", "armModes": [
                      {"id": "M1", "userPermissions": {"enterState": None, "leaveState": False}}]}])
    snapshot = LegacyUserPinSnapshot.parse(values)
    assert snapshot.editable
    wire = LegacyUserPinChange(snapshot, "9876", False).variables(snapshot)
    assert wire["input"]["keyFob"] == {"lixCu": 12}
    assert wire["input"]["ngsTag"] == {"lixCu": "ngs", "physicalTechnology": None, "security": "1", "mechanics": "0"}
    for key in ("periods", "armModesPermissions", "email", "phone", "tracking"):
        assert wire["input"][key] == values[key]
    assert wire["alias"] == "" and wire["dataToUpdate"] == ["pin", "codeDuress"]
    assert not {"appAccess", "hasPin", "password2", "valid", "hasDevice"} & wire["input"].keys()
    assert snapshot.preservation_key != LegacyUserPinSnapshot.parse(user()).preservation_key
    assert LegacyUserPinChange(snapshot, "9876", False).preservation_matches(
        LegacyUserPinSnapshot.parse({**values, "hasPin": True}))


@pytest.mark.parametrize("changes", [
    {"idUser": "other"}, {"role": "ADMIN"}, {"hasPin": False}, {"login": "other"},
    {"email": "other@example.invalid"}, {"tracking": True}, {"tag": None},
    {"periods": []}, {"armModesPermissions": None},
])
def test_fresh_baseline_changes_cannot_be_borrowed_by_the_old_pin_intent(changes):
    snapshot = LegacyUserPinSnapshot.parse(user())
    intent = LegacyUserPinChange(snapshot, "9876", False)
    with pytest.raises(ManagementError):
        intent.variables(LegacyUserPinSnapshot.parse(user(**changes)))
    assert not intent.preservation_matches(LegacyUserPinSnapshot.parse(user(**changes)))
    assert not intent.preservation_matches(None)
    with pytest.raises(ManagementError):
        intent.variables(None)


@pytest.mark.parametrize("rollout", [True, None, 0, "false", {}, []])
def test_modern_or_unknown_protocol_cannot_construct_a_default_protocol_change(rollout):
    with pytest.raises(ManagementError):
        LegacyUserPinChange(LegacyUserPinSnapshot.parse(user()), "9876", rollout)


def test_readable_but_ineligible_target_and_invalid_pin_cannot_construct_changes():
    for changes in [{"hasPin": None}, {"role": "MINIMUM"},
                    {"tag": {**user()["tag"], "lixCu": None}}]:
        with pytest.raises(ManagementError):
            LegacyUserPinChange(LegacyUserPinSnapshot.parse(user(**changes)), "9876", False)
    with pytest.raises(ManagementError):
        LegacyUserPinChange(None, "9876", False)
    with pytest.raises(ManagementError):
        LegacyUserPinChange(LegacyUserPinSnapshot.parse(user()), "bad", False)


def test_contradictory_tag_and_ngs_tag_cannot_trigger_the_official_incidental_removal():
    values = user(ngsTag={**user()["tag"], "lixCu": "synthetic-ngs"})
    snapshot = LegacyUserPinSnapshot.parse(values)
    assert snapshot.target.assignment_count == 2 and snapshot.target.editable
    assert not snapshot.editable
    with pytest.raises(ManagementError):
        LegacyUserPinChange(snapshot, "9876", False)


@pytest.mark.parametrize("changes", [
    {"login": []}, {"login": "x" * 257}, {"email": "line\n"}, {"phone": 12},
    {"pushNotifications": 1}, {"emailNotifications": "false"}, {"tracking": {}},
    {"tag": {}}, {"keyFob": {}}, {"tag": {**user()["tag"], "security": True}},
    {"tag": {**user()["tag"], "serialNumber": "unrequested"}},
    {"armModesPermissions": {}}, {"armModesPermissions": [None]},
    {"armModesPermissions": [{"id": None, "armModes": []}]},
    {"armModesPermissions": [{"id": True, "armModes": []}]},
    {"armModesPermissions": [{"id": "P", "armModes": None}]},
    {"armModesPermissions": [{"id": "P", "armModes": [{}]}]},
    {"armModesPermissions": [{"id": "P", "armModes": [{"id": "M", "userPermissions": {}}]}]},
    {"armModesPermissions": [{"id": "P", "armModes": [{"id": "M", "userPermissions": {"enterState": 1, "leaveState": False}}]}]},
    {"periods": {}}, {"periods": [None]}, {"periods": [{"day": [], "from": None, "to": None}]},
    {"periods": [{"day": 1, "from": "x" * 65, "to": None}]},
    {"code": "unexpected-secret"}, {"familiesInvitation": None},
])
def test_unvalidated_full_input_is_never_passed_through_to_the_provider(changes):
    with pytest.raises(ManagementError) as error:
        LegacyUserPinSnapshot.parse(user(**changes))
    assert "unexpected-secret" not in str(error.value)


def test_collection_bounds_and_duplicate_permission_identities_are_not_silently_normalized():
    for changes in [
        {"armModesPermissions": [{"id": "P", "armModes": []}] * 65},
        {"armModesPermissions": [{"id": "P", "armModes": []}] * 2},
        {"armModesPermissions": [{"id": 1, "armModes": [{"id": "M", "userPermissions": None}]}]},
        {"armModesPermissions": [{"id": "P", "armModes": [{"id": "M", "userPermissions": {"enterState": True, "leaveState": False}}] * 65}]},
        {"armModesPermissions": [{"id": "P", "armModes": [{"id": "M", "userPermissions": {"enterState": True, "leaveState": False}}] * 2}]},
        {"periods": [{"day": 1, "from": None, "to": None}] * 65},
    ]:
        with pytest.raises(ManagementError):
            LegacyUserPinSnapshot.parse(user(**changes))
    for value in [None, [], {}]:
        with pytest.raises(ManagementError):
            LegacyUserPinSnapshot.parse(value)
    snapshot = LegacyUserPinSnapshot.parse(user())
    for value in [None, 123, "x" * 65537, "not-json", "[]", '{"unexpected":true}',
                  json.dumps(user(), indent=2)]:
        with pytest.raises(ManagementError):
            replace(snapshot, _encoded=value)
