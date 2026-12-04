"""Private PIN construction preserves independently observed access resources."""

from copy import deepcopy

import pytest

from custom_components.my_verisure.core.application.management import ManagementError
from custom_components.my_verisure.core.application.user_pin import (
    PinStatus, UserPinChange, UserPinDispatch, UserPinRoster, UserPinSnapshot,
    pin_poll_delay,
)


def user(**changes):
    return {
        "idUser": "synthetic-user", "role": "RESTRICTED", "alias": "<literal>",
        "hasPin": True, "appAccess": False, "tag": {"lixCu": "synthetic-tag"},
        "keyFob": None, "ngsTag": None, "ngsSticker": {"lixCu": 12}, **changes,
    }


def test_pin_only_patch_preserves_hardware_access_and_the_fresh_original():
    original = UserPinSnapshot.parse(user())
    intent = UserPinChange(original, "0427", True)
    current = UserPinSnapshot.parse(deepcopy(user()))
    assert intent.variables(current) == {
        "userId": "synthetic-user", "input": {"code": "0427", "codeDuress": "0429"},
    }
    changed = intent.variables(current)
    changed["input"]["code"] = "OTHER"
    assert intent.variables(current)["input"]["code"] == "0427"
    assert current == original and original.assignment_count == 2
    assert not any(value in repr(intent) for value in ("0427", "0429", "synthetic-user"))
    with pytest.raises(ManagementError):
        intent.variables(UserPinSnapshot.parse(user(tag=None)))
    assert intent.preservation_matches(UserPinSnapshot.parse(user()))
    assert not intent.preservation_matches(UserPinSnapshot.parse(user(hasPin=False)))
    assert not intent.preservation_matches(UserPinSnapshot.parse(user(alias="Changed")))
    assert not intent.preservation_matches(None)


def test_a_previously_absent_pin_is_a_change_not_an_inferred_secret_noop():
    original = UserPinSnapshot.parse(user(hasPin=False))
    intent = UserPinChange(original, "9876", True)
    assert intent.variables(original)["input"] == {"code": "9876", "codeDuress": "9878"}
    assert intent.preservation_matches(UserPinSnapshot.parse(user(hasPin=True)))
    assert UserPinChange(UserPinSnapshot.parse(user()), "9876", True).variables(
        UserPinSnapshot.parse(user()))["input"]["code"] == "9876"


def test_all_four_digit_candidates_follow_the_official_rule_and_cyclic_duress():
    snapshot = UserPinSnapshot.parse(user())
    accepted = 0
    for candidate in (f"{value:04d}" for value in range(10000)):
        if candidate in {"0000", "0123", "1111", "1234"}:
            with pytest.raises(ManagementError):
                UserPinChange(snapshot, candidate, True)
            continue
        accepted += 1
        patch = UserPinChange(snapshot, candidate, True).variables(snapshot)["input"]
        assert patch["code"] == candidate
        assert len(patch["codeDuress"]) == 4
        assert patch["codeDuress"][:3] == candidate[:3]
        assert int(patch["codeDuress"][-1]) == (int(candidate[-1]) + 2) % 10
        assert set(patch) == {"code", "codeDuress"}
    assert accepted == 9996


@pytest.mark.parametrize("pin", [None, True, 9876, "", "123", "12345", "１２３５", "123\n", " 123", "12a4"])
def test_invalid_private_input_never_builds_a_mutation(pin):
    with pytest.raises(ManagementError, match="four-digit"):
        UserPinChange(UserPinSnapshot.parse(user()), pin, True)


@pytest.mark.parametrize("change", [
    {"role": "MINIMUM"}, {"role": "NONE"}, {"role": "FUTURE_ROLE"}, {"role": None},
    {"hasPin": None}, {"tag": {"lixCu": None}},
])
def test_unknown_or_ineligible_resources_remain_readable_without_edit_authority(change):
    snapshot = UserPinSnapshot.parse(user(**change))
    assert not snapshot.editable
    with pytest.raises(ManagementError):
        UserPinChange(snapshot, "9876", True)


@pytest.mark.parametrize("rollout", [False, None, "true", 1, {}, []])
def test_an_unknown_or_unselected_modern_protocol_never_authorizes_its_builder(rollout):
    with pytest.raises(ManagementError):
        UserPinChange(UserPinSnapshot.parse(user()), "9876", rollout)
    with pytest.raises(ManagementError):
        UserPinChange(None, "9876", True)


@pytest.mark.parametrize("change", [
    {"idUser": ""}, {"idUser": "x" * 129}, {"idUser": 12}, {"role": 2},
    {"alias": "x\n"}, {"alias": "x" * 129}, {"hasPin": 1}, {"appAccess": 0},
    {"tag": {}}, {"tag": {"lixCu": True}}, {"tag": {"lixCu": -1}},
    {"tag": {"lixCu": 2**31}}, {"tag": {"lixCu": ""}}, {"tag": {"lixCu": "x\n"}},
    {"tag": {"lixCu": "x" * 129}}, {"tag": []},
    {"tag": {"lixCu": "tag", "serialNumber": "unrequested"}}, {"code": "unexpected-secret"},
])
def test_malformed_or_secret_bearing_rosters_fail_without_reflecting_input(change):
    with pytest.raises(ManagementError) as error:
        UserPinSnapshot.parse(user(**change))
    assert "unexpected-secret" not in str(error.value)
    for invalid in [None, [], "private"]:
        with pytest.raises(ManagementError):
            UserPinSnapshot.parse(invalid)


def test_private_roster_bounds_duplicate_identity_and_unknowns_are_explicit():
    roster = UserPinRoster.parse([user(alias=None, appAccess=None, role="OWNER"),
                                user(idUser="other", role="ADMIN", tag=None)])
    assert len(roster.users) == 2 and roster.find("other").editable
    assert roster.find("synthetic-user").alias is None
    assert not any(value in repr(roster) for value in ("synthetic-user", "synthetic-tag"))
    assert len(UserPinRoster.parse([]).users) == 0
    assert len(UserPinRoster.parse([user(idUser=str(i)) for i in range(256)]).users) == 256
    for invalid in [None, {}, [user(), user()], [user(idUser=str(i)) for i in range(257)]]:
        with pytest.raises(ManagementError):
            UserPinRoster.parse(invalid)
    for invalid in [None, "absent"]:
        with pytest.raises(ManagementError):
            roster.find(invalid)


def test_empty_labels_and_roles_remain_distinct_from_unknown_provider_values():
    empty = UserPinSnapshot.parse(user(alias="", role=""))
    unknown = UserPinSnapshot.parse(user(alias=None, role=None))
    assert empty.alias == "" and empty.role == "" and not empty.editable
    assert unknown.alias is None and unknown.role is None and not unknown.editable


def test_direct_constructors_cannot_forge_mutable_resources_or_completed_references():
    from dataclasses import replace

    snapshot = UserPinSnapshot.parse(user())
    for assignments in [None, [], (), (None,) * 4, (("a", "b"),) * 4, (([],),) * 4]:
        with pytest.raises(ManagementError):
            replace(snapshot, _assignments=assignments)
    for collection in [None, [], (None,), (snapshot,) * 257]:
        with pytest.raises(ManagementError):
            UserPinRoster(collection)
    for reference, completed in [(None, False), ("ref", True), ("ref", 1), ("x\n", False)]:
        with pytest.raises(ManagementError):
            UserPinDispatch(reference, completed)


@pytest.mark.parametrize("res,reference,completed", [("OK", None, True), ("OK", "synthetic-ref", False), ("WAIT", "synthetic-ref", False)])
def test_dispatch_distinguishes_reference_polling_from_a_completed_provider_operation(res, reference, completed):
    receipt = UserPinDispatch.parse({"res": res, "msg": None, "referenceId": reference})
    assert receipt.operation_completed is completed and receipt.reference_id == reference
    assert "synthetic-ref" not in repr(receipt)


@pytest.mark.parametrize("payload", [None, {}, {"res": "WAIT", "msg": None, "referenceId": None},
    {"res": "ERROR", "msg": "private failure", "referenceId": "ref"},
    {"res": "OK", "msg": {}, "referenceId": None},
    {"res": "OK", "msg": "x" * 1025, "referenceId": None},
    {"res": "OK", "msg": None, "referenceId": ""},
    {"res": "OK", "msg": None, "referenceId": True},
    {"res": "OK", "msg": None, "referenceId": "x" * 129}])
def test_invalid_dispatch_never_becomes_a_verified_pin(payload):
    with pytest.raises(ManagementError) as error:
        UserPinDispatch.parse(payload)
    assert "private failure" not in str(error.value)


def test_status_polls_are_bounded_and_do_not_claim_to_read_the_pin_value():
    for status in PinStatus:
        assert PinStatus.parse({"res": status.value, "msg": None}) is status
    for invalid in [None, {}, {"res": "UNKNOWN", "msg": None}, {"res": True, "msg": None}, {"res": "OK", "msg": 1}]:
        with pytest.raises(ManagementError):
            PinStatus.parse(invalid)
    assert [pin_poll_delay(i) for i in range(1, 25)] == [1.0] * 10 + [2.5] * 8 + [5.0] * 6
    for invalid in [0, 25, True, None, "1", 1.0]:
        with pytest.raises(ManagementError):
            pin_poll_delay(invalid)
