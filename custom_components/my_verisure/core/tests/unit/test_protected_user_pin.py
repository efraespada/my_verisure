"""Private PIN packets bind protocol, entry lifetime, exact intent and status."""

from dataclasses import replace
import json
from pathlib import Path

import pytest

from custom_components.my_verisure.core.application.legacy_user_pin import LegacyUserPinChange, LegacyUserPinSnapshot
from custom_components.my_verisure.core.application.management import ManagementContext, ManagementError
from custom_components.my_verisure.core.application.protected_user_pin import (
    PinProtocol, PinUserCollection, UserPinAuthority, UserPinRequest,
    UserPinScope, UserPinStatusLease, UserPinVerification, user_pin_available,
)
from custom_components.my_verisure.core.application.user_pin import UserPinChange, UserPinDispatch, UserPinSnapshot

RAW = json.loads((Path(__file__).parents[1] / "fixtures/user_pin_legacy.json").read_text())["raw_user"]


def context(**changes):
    return replace(ManagementContext("synthetic-installation", "SDVECU", "synthetic-caps", {}), **changes)


def original(protocol):
    if protocol is PinProtocol.DEFAULT:
        return LegacyUserPinSnapshot.parse(RAW)
    return UserPinSnapshot.parse({key: value if key not in ("tag", "keyFob", "ngsTag", "ngsSticker")
                                 or value is None else {"lixCu": value["lixCu"]}
                                 for key, value in RAW.items() if key in {
                                     "idUser", "role", "alias", "hasPin", "appAccess", "tag", "keyFob", "ngsTag", "ngsSticker"}})


def scope(protocol):
    return UserPinScope.open(context(), "synthetic-session", protocol, now=10, generation=0)


def edit(protocol):
    return (UserPinChange(original(protocol), "0427", True) if protocol is PinProtocol.DEVICES
            else LegacyUserPinChange(original(protocol), "0427", False))


@pytest.mark.parametrize("protocol", list(PinProtocol))
def test_each_protocol_has_fixed_roots_fields_and_status_binding(protocol):
    owned = scope(protocol)
    initial = UserPinRequest(owned, "read")
    assert initial.root == "xSUsers" and initial.variables == {}
    intent = edit(protocol)
    assert UserPinRequest(owned, "preflight", intent).variables == {}
    write = UserPinRequest(owned, "write", intent, original(protocol))
    assert write.root == ("xSUpdateUserDevices" if protocol is PinProtocol.DEVICES else "xSEditUser")
    assert write.variables == intent.variables(original(protocol))
    lease = UserPinStatusLease(write, UserPinDispatch("synthetic-status", False))
    poll = UserPinRequest(owned, "status", intent, status=lease, counter=1)
    assert poll.root == ("xSUpdateUserDevicesStatus" if protocol is PinProtocol.DEVICES else "xSEditUserStatus")
    assert poll.variables == ({"referenceId": "synthetic-status"} if protocol is PinProtocol.DEVICES
                              else {"referenceId": "synthetic-status", "counter": 1})
    assert UserPinRequest(owned, "readback", intent).root == "xSUsers"
    assert all(value not in repr(write) for value in ("0427", "synthetic-login"))
    with pytest.raises(ManagementError):
        UserPinRequest(replace(owned), "status", intent, status=lease, counter=1)
    with pytest.raises(ManagementError):
        UserPinRequest(owned, "status", edit(protocol), status=lease, counter=1)


def test_protocol_selection_requires_the_resolved_boolean_not_a_truthy_grant():
    assert PinProtocol.from_rollout(False) is PinProtocol.DEFAULT
    assert PinProtocol.from_rollout(True) is PinProtocol.DEVICES
    for invalid in [None, "false", "true", 0, 1, {}, []]:
        with pytest.raises(ManagementError):
            PinProtocol.from_rollout(invalid)


@pytest.mark.parametrize("changes", [{"installation_id": ""}, {"installation_id": "x" * 129},
    {"installation_id": "x\n"}, {"panel": "SDVFAST"}, {"panel": None},
    {"capabilities": ""}, {"capabilities": "x" * 16385}, {"services": []}])
def test_unknown_or_unsupported_context_cannot_open_a_private_scope(changes):
    assert not user_pin_available(context(**changes))
    with pytest.raises(ManagementError):
        UserPinScope.open(context(**changes), "session", PinProtocol.DEFAULT, now=10, generation=0)
    assert not user_pin_available(None)


@pytest.mark.parametrize("invalid", [None, "", "x" * 16385])
def test_missing_session_cannot_open_pin_authority(invalid):
    with pytest.raises(ManagementError):
        UserPinScope.open(context(), invalid, PinProtocol.DEFAULT, now=10, generation=0)


def test_scope_expiry_generation_protocol_and_current_context_are_bound():
    owned = scope(PinProtocol.DEFAULT)
    owned.require(context(), "synthetic-session", PinProtocol.DEFAULT, now=10, generation=0)
    for now in [9, 310, True, float("nan"), -1]:
        with pytest.raises(ManagementError):
            owned.require(context(), "synthetic-session", PinProtocol.DEFAULT, now=now, generation=0)
    for ctx, session, protocol, generation in [
        (context(installation_id="other"), "synthetic-session", PinProtocol.DEFAULT, 0),
        (context(), "other", PinProtocol.DEFAULT, 0),
        (context(), "synthetic-session", PinProtocol.DEVICES, 0),
        (context(), "synthetic-session", PinProtocol.DEFAULT, 1),
        (context(), "synthetic-session", "default", 0),
        (context(), "synthetic-session", PinProtocol.DEFAULT, True),
        (context(), "synthetic-session", PinProtocol.DEFAULT, 10**9 + 1),
    ]:
        with pytest.raises(ManagementError):
            owned.require(ctx, session, protocol, now=20, generation=generation)
    assert "synthetic-session" not in repr(owned)


def test_registered_scopes_revoke_cancelled_competing_and_restarted_forms():
    authority = UserPinAuthority()
    own = authority.open(context(), "session", PinProtocol.DEFAULT, now=10)
    other = authority.open(context(), "session", PinProtocol.DEFAULT, now=10)
    authority.claim(own, context(), "session", PinProtocol.DEFAULT, now=20)
    authority.claim(own, context(), "session", PinProtocol.DEFAULT, now=20)
    assert authority.generation == 1
    authority.require(own, context(), "session", PinProtocol.DEFAULT, now=20)
    for invalid in [other, None, scope(PinProtocol.DEFAULT)]:
        with pytest.raises(ManagementError):
            authority.require(invalid, context(), "session", PinProtocol.DEFAULT, now=20)
    with pytest.raises(ManagementError):
        UserPinAuthority().require(own, context(), "session", PinProtocol.DEFAULT, now=20)
    authority.release(own)
    authority.release(own)
    with pytest.raises(ManagementError):
        authority.require(own, context(), "session", PinProtocol.DEFAULT, now=20)
    fresh = authority.open(context(), "session", PinProtocol.DEFAULT, now=21)
    authority.claim(fresh, context(), "session", PinProtocol.DEFAULT, now=22)
    with pytest.raises(ManagementError):
        authority.require(fresh, context(), "session", PinProtocol.DEFAULT, now=321)
    assert authority._claim is None


def test_active_scope_count_is_bounded_and_expired_entries_are_purged():
    authority = UserPinAuthority()
    for _ in range(64):
        authority.open(context(), "session", PinProtocol.DEFAULT, now=10)
    with pytest.raises(ManagementError):
        authority.open(context(), "session", PinProtocol.DEFAULT, now=10)
    authority.open(context(), "session", PinProtocol.DEFAULT, now=310)
    assert len(authority._active) == 1
    authority = UserPinAuthority()
    authority.generation = 10**9
    own = authority.open(context(), "session", PinProtocol.DEFAULT, now=10)
    with pytest.raises(ManagementError):
        authority.claim(own, context(), "session", PinProtocol.DEFAULT, now=10)


@pytest.mark.parametrize("protocol", list(PinProtocol))
def test_malformed_and_wrong_protocol_packets_cannot_build_a_request(protocol):
    owned, intent = scope(protocol), edit(protocol)
    opposite = PinProtocol.DEFAULT if protocol is PinProtocol.DEVICES else PinProtocol.DEVICES
    write = UserPinRequest(owned, "write", intent, original(protocol))
    for args, kwargs in [((None, "read"), {}), ((owned, "other"), {}),
        ((owned, "read", intent), {}), ((owned, "read"), {"counter": 1}),
        ((owned, "read"), {"current": original(protocol)}), ((owned, "preflight"), {}),
        ((owned, "preflight", edit(opposite)), {}), ((owned, "write", intent), {}),
        ((owned, "write", intent, original(opposite)), {}),
        ((owned, "status", intent), {"counter": 1}),
        ((owned, "status", intent), {"status": UserPinStatusLease(write, UserPinDispatch("ref", False)), "counter": 25})]:
        with pytest.raises(ManagementError):
            UserPinRequest(*args, **kwargs)
    for packet, dispatch in [(None, UserPinDispatch("ref", False)),
                              (UserPinRequest(owned, "read"), UserPinDispatch("ref", False)),
                              (write, None), (write, UserPinDispatch(None, True))]:
        with pytest.raises(ManagementError):
            UserPinStatusLease(packet, dispatch)


@pytest.mark.parametrize("protocol", list(PinProtocol))
def test_roster_is_private_bounded_and_keeps_only_the_selected_protocol(protocol):
    row = RAW if protocol is PinProtocol.DEFAULT else {
        key: value if key not in ("tag", "keyFob", "ngsTag", "ngsSticker") or value is None
        else {"lixCu": value["lixCu"]} for key, value in RAW.items() if key in {
            "idUser", "role", "alias", "hasPin", "appAccess", "tag", "keyFob", "ngsTag", "ngsSticker"}}
    collection = PinUserCollection.parse(protocol, [row])
    assert collection.find("synthetic-user") == original(protocol)
    assert PinUserCollection.parse(protocol, []).users == ()
    for invalid in [None, [], "foreign"]:
        with pytest.raises(ManagementError):
            collection.find(invalid)
    for invalid in [None, {}, [row, row], [dict(row, idUser=str(i)) for i in range(257)]]:
        with pytest.raises(ManagementError):
            PinUserCollection.parse(protocol, invalid)
    for mode, users in [("unknown", ()), (protocol, []), (protocol, (None,)),
                        (protocol, (original(PinProtocol.DEFAULT if protocol is PinProtocol.DEVICES else PinProtocol.DEVICES),))]:
        with pytest.raises(ManagementError):
            PinUserCollection(mode, users)
    assert "synthetic-user" not in repr(collection)


def test_collection_aggregate_private_memory_is_bounded():
    large = dict(RAW, periods=[{"day": i, "from": "x" * 64, "to": "x" * 64} for i in range(64)])
    with pytest.raises(ManagementError):
        PinUserCollection.parse(PinProtocol.DEFAULT, [dict(large, idUser=str(i)) for i in range(128)])


def test_pin_sms_does_not_accept_a_word_request_or_an_equal_replacement_packet():
    from custom_components.my_verisure.core.tests.unit.test_protected_codewords import (
        scope as word_scope, metadata,
    )
    from custom_components.my_verisure.core.application.protected_codewords import CodewordRequest, CodewordVerification
    request = UserPinRequest(scope(PinProtocol.DEFAULT), "read")
    word = CodewordRequest(word_scope(), "read")
    with pytest.raises(ManagementError):
        UserPinVerification.open(word, metadata(), now=20)
    with pytest.raises(ManagementError):
        CodewordVerification.open(request, metadata(), now=20)
    verification = UserPinVerification.open(request, metadata(), now=20)
    with pytest.raises(ManagementError):
        verification.start_send(replace(request), "0", now=21)
    verification.start_send(request, "0", now=21)
    verification.mark_sent(request, now=22)
    assert verification.sms_acknowledged
    from custom_components.my_verisure.core.application.protected_user_pin import UserPinVerificationRequired
    required = UserPinVerificationRequired(verification)
    assert required.verification is verification
    assert "synthetic-hash" not in str(required)
    verification.close()
