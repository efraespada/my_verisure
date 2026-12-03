"""Invented codewords exercise private scope, edit and one-request SMS authority.

Generated with ha-integration@aurora-smart-home v1.1.0
https://github.com/tonylofgren/aurora-smart-home
"""

from dataclasses import FrozenInstanceError, replace
import json

import pytest

from custom_components.my_verisure.core.application.management import ManagementContext, ManagementError
from custom_components.my_verisure.core.application.protected_codewords import (
    CodewordEdit, CodewordRequest, CodewordsAuthority, CodewordsScope, CodewordsSnapshot, CodewordVerification,
)


def context(**changes):
    return replace(ManagementContext("installation-a", "SDVFAST", "caps-a", {"404": {}}), **changes)


def snapshot(**changes):
    return CodewordsSnapshot.parse({"securitas": "ALPHA", "customer": "BRAVO", "coercion": "CHARLIE", "wordsKO": "", **changes})


def scope():
    return CodewordsScope.open(context(), "session-a", now=10, generation=0)


def metadata(**changes):
    return {"auth-type": "otp", "auth-code": "10001", "auth-otp-hash": "synthetic-hash",
            "auth-phones": [{"id": 0, "phone": "+34000000001"}, {"id": 8, "phone": "******002"}], **changes}


def challenge():
    request = CodewordRequest(scope(), "read")
    return request, CodewordVerification.open(request, metadata(), now=20)


def test_snapshot_is_private_bounded_and_preserves_legacy_unknown_values():
    value = snapshot(customer="", coercion=None, wordsKO="securitas,customer")
    assert value.values() == {"securitas": "ALPHA", "customer": "", "coercion": None}
    assert value.weak == ("customer", "securitas")
    assert snapshot(wordsKO=None).weak is None
    assert snapshot().weak == ()
    assert repr(value) == object.__repr__(value)
    mutable = value.values(); mutable["customer"] = "OTHER"
    assert value.values()["customer"] == ""
    with pytest.raises(FrozenInstanceError):
        value.weak = ()


@pytest.mark.parametrize("value", [None, [], {}, {"customer": "BRAVO"},
    {"securitas": "ALPHA", "customer": "BRAVO", "coercion": None, "wordsKO": "", "token": "private"}])
def test_snapshot_requires_the_exact_fixed_query_shape(value):
    with pytest.raises(ManagementError, match="Codeword reply is unavailable"):
        CodewordsSnapshot.parse(value)


@pytest.mark.parametrize("changes", [{"customer": True}, {"securitas": 12}, {"coercion": "X" * 129},
    {"customer": "line\nbreak"}, {"customer": "\u202e"}, {"wordsKO": True}, {"wordsKO": "unknown"},
    {"wordsKO": "customer,customer"}, {"wordsKO": "customer,"}, {"wordsKO": "x" * 65}])
def test_snapshot_rejects_malformed_private_material(changes):
    with pytest.raises(ManagementError):
        snapshot(**changes)


@pytest.mark.parametrize("kind", ["securitas", "customer", "coercion"])
def test_edit_builds_exactly_one_normalized_field_and_verifies_preservation(kind):
    original = snapshot(); edit = CodewordEdit.prepare(original, kind, "delta")
    assert edit.mutation_input(original) == {kind: "DELTA"}
    assert edit.confirmed(snapshot(**{kind: "DELTA"}))
    assert not edit.confirmed(original)
    other = next(x for x in original.values() if x != kind)
    assert not edit.confirmed(snapshot(**{kind: "DELTA", other: "CHANGED"}))
    assert not edit.confirmed({kind: "DELTA"})
    assert repr(edit) == object.__repr__(edit)
    with pytest.raises(ManagementError, match="Codewords changed"):
        edit.mutation_input(snapshot(**{other: "CHANGED"}))
    assert edit.mutation_input(snapshot(wordsKO="customer")) == {kind: "DELTA"}


def test_same_word_is_a_noop_but_other_existing_words_are_forbidden():
    original = snapshot(customer="bravo");edit = CodewordEdit.prepare(original, "customer", "BRAVO")
    assert edit.noop and edit.mutation_input(original) == {}
    assert edit.confirmed(original)
    assert not edit.confirmed(snapshot(customer="BRAVO"))
    with pytest.raises(ManagementError):
        CodewordEdit.prepare(original, "customer", "alpha")
    assert CodewordEdit.prepare(snapshot(coercion=None), "coercion", "delta").mutation_input(snapshot(coercion=None)) == {"coercion": "DELTA"}


@pytest.mark.parametrize("kind,value", [(None, "DELTA"), ([], "DELTA"), ("other", "DELTA"),
    ("customer", None), ("customer", True), ("customer", "A"), ("customer", "A" * 21),
    ("customer", "a b"), ("customer", "áá"), ("customer", "ß"), ("customer", "AB\n"), ("customer", "AB1")])
def test_new_word_policy_is_exact_ascii_and_never_echoes_input(kind, value):
    with pytest.raises(ManagementError, match="Choose a supported word and 2–20 ASCII letters"):
        CodewordEdit.prepare(snapshot(), kind, value)


def test_edit_requires_a_valid_private_snapshot():
    with pytest.raises(ManagementError):
        CodewordEdit.prepare({}, "customer", "DELTA")
    edit=CodewordEdit.prepare(snapshot(), "customer", "DELTA")
    with pytest.raises(ManagementError):
        edit.mutation_input({})


@pytest.mark.parametrize("changes", [{"installation_id": ""}, {"installation_id": "X" * 129},
    {"installation_id": "line\nbreak"}, {"installation_id": None}, {"panel": "OTHER"}, {"panel": []},
    {"capabilities": ""}, {"capabilities": "X" * 16385}, {"capabilities": None}, {"services": {}}, {"services": []}])
def test_scope_requires_positive_supported_installation_context(changes):
    with pytest.raises(ManagementError):
        CodewordsScope.open(context(**changes), "session-a", now=10, generation=0)


@pytest.mark.parametrize("value", [None, "", " ", True, "X" * 16385])
def test_scope_requires_a_bounded_current_session(value):
    with pytest.raises(ManagementError):
        CodewordsScope.open(context(), value, now=10, generation=0)


@pytest.mark.parametrize("value", [None, True, -1, float("nan"), float("inf"), 10**16])
def test_scope_rejects_invalid_clocks(value):
    with pytest.raises(ManagementError):
        CodewordsScope.open(context(), "session-a", now=value, generation=0)


@pytest.mark.parametrize("value", [True, -1, None, 1.0, 10**10])
def test_scope_rejects_invalid_revision(value):
    with pytest.raises(ManagementError):
        CodewordsScope.open(context(), "session-a", now=10, generation=value)


def test_scope_binds_session_capabilities_panel_installation_revision_and_time():
    lease=scope();lease.require(context(), "session-a", now=309.9, generation=0)
    assert "session-a" not in repr(lease) and "installation-a" not in repr(lease)
    for changed, session, clock, generation in [(context(panel="SDVFSW"),"session-a",20,0),
        (context(installation_id="installation-b"),"session-a",20,0), (context(capabilities="caps-b"),"session-a",20,0),
        (context(),"session-b",20,0), (context(),"session-a",20,1), (context(),"session-a",310,0),
        (context(),"session-a",9,0), (None,"session-a",20,0)]:
        with pytest.raises(ManagementError):lease.require(changed,session,now=clock,generation=generation)


def test_write_reservation_keeps_its_own_scope_and_invalidates_other_forms():
    authority=CodewordsAuthority()
    first=authority.open(context(),"session-a",now=10)
    other=authority.open(context(),"session-a",now=10)
    authority.require(first,context(),"session-a",now=20)
    authority.claim(first,context(),"session-a",now=20)
    assert authority.generation==1
    authority.require(first,context(),"session-a",now=21)
    authority.claim(first,context(),"session-a",now=21)
    assert authority.generation==1
    with pytest.raises(ManagementError):authority.require(other,context(),"session-a",now=21)
    newer=authority.open(context(),"session-a",now=21)
    authority.claim(newer,context(),"session-a",now=22)
    assert authority.generation==2
    with pytest.raises(ManagementError):authority.require(first,context(),"session-a",now=23)
    authority.release(first)
    authority.require(newer,context(),"session-a",now=23)
    authority.release(newer)
    with pytest.raises(ManagementError):authority.require(newer,context(),"session-a",now=24)
    fresh=authority.open(context(),"session-a",now=24)
    authority.require(fresh,context(),"session-a",now=24)
    with pytest.raises(ManagementError):authority.require(None,context(),"session-a",now=24)
    with pytest.raises(ManagementError):authority.require(fresh,context(),"session-b",now=24)
    authority.generation=10**9
    limit=authority.open(context(),"session-a",now=24)
    with pytest.raises(ManagementError):authority.claim(limit,context(),"session-a",now=24)


def test_authority_cancellation_expiry_restart_and_capacity_revoke_read_authority():
    authority=CodewordsAuthority();lease=authority.open(context(),"session-a",now=10)
    authority.release(replace(lease,binding="other"))
    authority.require(lease,context(),"session-a",now=20)
    authority.release(lease)
    with pytest.raises(ManagementError):authority.require(lease,context(),"session-a",now=21)
    lease=authority.open(context(),"session-a",now=21)
    with pytest.raises(ManagementError):CodewordsAuthority().require(lease,context(),"session-a",now=22)
    authority.claim(lease,context(),"session-a",now=22)
    replacement=authority.open(context(),"session-a",now=321)
    with pytest.raises(ManagementError):authority.require(lease,context(),"session-a",now=321)
    authority.require(replacement,context(),"session-a",now=321)
    for _ in range(63):authority.open(context(),"session-a",now=321)
    with pytest.raises(ManagementError):authority.open(context(),"session-a",now=322)
    authority.open(context(),"session-a",now=621)
    assert len(authority._active)==1


def test_request_phase_owns_exact_private_values_and_preflight():
    lease=scope();original=snapshot();edit=CodewordEdit.prepare(original,"customer","DELTA")
    for phase in ("read", "preflight", "readback"):
        request=CodewordRequest(lease,phase,None if phase=="read" else edit)
        assert request.root=="xSCodeWords" and request.variables=={}
    request=CodewordRequest(lease,"write",edit,original)
    assert request.root=="xSUpdateCodeWords" and request.variables=={"input":{"customer":"DELTA"}}
    values=request.variables;values["input"]["customer"]="OTHER"
    assert request.variables["input"]["customer"]=="DELTA"
    assert repr(request)==object.__repr__(request)
    for args in [(None,"read"),(lease,"unknown"),(lease,[],None),(lease,"read",edit),
        (lease,"preflight"),(lease,"write",edit),(lease,"write",edit,snapshot(customer="OTHER")),
        (lease,"readback",{}),(lease,"read",None,original),
        (lease,"write",CodewordEdit.prepare(original,"customer","BRAVO"),original)]:
        with pytest.raises(ManagementError):CodewordRequest(*args)


def test_challenge_masks_choices_requires_acknowledgement_and_consumes_each_stage():
    request,verification=challenge()
    assert verification.choices=={"0":"••••01","1":"••••02"}
    assert repr(verification)==object.__repr__(verification)
    with pytest.raises(ManagementError):verification.start_confirmation(request,"123456",now=21)
    with pytest.raises(ManagementError):verification.mark_sent(request,now=21)
    with pytest.raises(ManagementError):verification.start_send(request,"8",now=21)
    assert verification.start_send(request,"1",now=21)=={"recordId":8,"otpHash":"synthetic-hash"}
    with pytest.raises(ManagementError):verification.start_send(request,"1",now=22)
    verification.mark_sent(request,now=23)
    with pytest.raises(ManagementError):verification.mark_sent(request,now=24)
    with pytest.raises(ManagementError):verification.start_confirmation(request,"１２３４５６",now=24)
    header=verification.start_confirmation(request,"12345678",now=25)
    assert json.loads(header)=={"type":"otp","token":"12345678","otpHash":"synthetic-hash"}
    assert "12345678" not in str(vars(verification))
    with pytest.raises(ManagementError):verification.start_confirmation(request,"12345678",now=26)
    verification.close()


@pytest.mark.parametrize("changes", [{"auth-type":"OTP-DEVICE"},{"auth-type":"OTP-BIOMET"},
    {"auth-type":None},{"auth-code":"10003"},{"auth-code":10001},{"auth-otp-hash":""},
    {"auth-otp-hash":"X"*1025},{"auth-otp-hash":None},{"auth-phones":[]},{"auth-phones":None},
    {"auth-phones":[None]},{"auth-phones":[{"id":True,"phone":"******001"}]},
    {"auth-phones":[{"id":-1,"phone":"******001"}]},{"auth-phones":[{"id":2**31,"phone":"******001"}]},
    {"auth-phones":[{"id":0,"phone":None}]},{"auth-phones":[{"id":0,"phone":"bad"}]},
    {"auth-phones":[{"id":0,"phone":"******0"}]},{"auth-phones":[{"id":0,"phone":"X"*129}]},
    {"auth-phones":[{"id":0,"phone":"******001"}]*2},
    {"auth-phones":[{"id":i,"phone":"******001"} for i in range(17)]}])
def test_only_the_proven_sms_metadata_can_open_a_challenge(changes):
    with pytest.raises(ManagementError):CodewordVerification.open(CodewordRequest(scope(),"read"),metadata(**changes),now=20)


def test_invalid_challenge_objects_and_time_never_grant_authority():
    request=CodewordRequest(scope(),"read")
    for req,data,now in [(None,metadata(),20),(request,None,20),(request,metadata(),310),(request,metadata(),9)]:
        with pytest.raises(ManagementError):CodewordVerification.open(req,data,now=now)
    for clock in (310,19,float("nan")):
        request,verification=challenge()
        with pytest.raises(ManagementError):verification.start_send(request,"0",now=clock)
        with pytest.raises(ManagementError):verification.start_send(request,"0",now=21)
    request,verification=challenge();verification.close()
    with pytest.raises(ManagementError):verification.start_send(request,"0",now=21)


def test_verification_does_not_transfer_to_an_equal_request_or_changed_step():
    request,verification=challenge()
    other=CodewordRequest(request.scope,"read")
    with pytest.raises(ManagementError):verification.start_send(other,"0",now=21)
    assert verification.start_send(request,"0",now=22)=={"recordId":0,"otpHash":"synthetic-hash"}
    verification.mark_sent(request,now=23)
    with pytest.raises(ManagementError):verification.start_confirmation(other,"123456",now=24)
    assert json.loads(verification.start_confirmation(request,"012345",now=25))["token"]=="012345"


def test_close_and_consumption_release_the_request_and_all_verification_material():
    original=snapshot();edit=CodewordEdit.prepare(original,"customer","DELTA")
    request=CodewordRequest(scope(),"write",edit,original)
    value=CodewordVerification.open(request,metadata(),now=20)
    value.close()
    assert value._request is None and value._hash=="" and value._kind=="" and value.choices=={}
    value=CodewordVerification.open(request,metadata(),now=20)
    value.start_send(request,"0",now=21);value.mark_sent(request,now=22)
    value.start_confirmation(request,"123456",now=23)
    assert value._request is None and value._hash=="" and value._kind=="" and value.choices=={}


def test_masked_phone_choices_expand_only_until_the_destination_is_unambiguous():
    request=CodewordRequest(scope(),"read")
    value=CodewordVerification.open(request,metadata(**{"auth-phones":[
        {"id":1,"phone":"******101"},{"id":2,"phone":"******201"}]}),now=20)
    assert value.choices=={"0":"••••101","1":"••••201"}
    value=CodewordVerification.open(request,metadata(**{"auth-phones":[
        {"id":1,"phone":"******0101"},{"id":2,"phone":"******1101"}]}),now=20)
    assert value.choices=={"0":"••••0101","1":"••••1101"}
    for phones in ([{"id":1,"phone":"******01"},{"id":2,"phone":"******01"}],
                   [{"id":1,"phone":"+34000000101"},{"id":2,"phone":"+34000000101"}]):
        with pytest.raises(ManagementError):CodewordVerification.open(request,metadata(**{"auth-phones":phones}),now=20)
    with pytest.raises(ManagementError):CodewordVerification.open(request,metadata(**{"auth-otp-hash":"line\nbreak"}),now=20)
