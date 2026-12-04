"""Verify expiry, identity and duplicate handling for historical Activity photos."""

from dataclasses import replace

import pytest

from custom_components.my_verisure.core.application.activity_photos import (
    ActivityPhotoOrigin, ActivityPhotoScope, ActivityPhotoSelection, activity_photo_candidate,
)
from custom_components.my_verisure.core.application.management import ManagementAction, ManagementContext, ManagementError
from custom_components.my_verisure.core.application.private_history import activity_page
from custom_components.my_verisure.core.application.private_history_state import PrivateHistoryState

_CONTEXT = ManagementContext("installation", "SDVFAST", "capabilities", {"506": {}})
_SELECT = {"receipt": 1, "instance": "1" * 32, "reference": "2" * 64}


@pytest.mark.parametrize("values", [None, {}, {**_SELECT, "instance": 2}, {**_SELECT, "instance": "bad"},
    {**_SELECT, "receipt": True}, {**_SELECT, "receipt": 0}, {**_SELECT, "receipt": 2**53},
    {**_SELECT, "reference": 7}, {**_SELECT, "reference": "!"}])
def test_invalid_selections_cannot_supply_a_reference(values):
    with pytest.raises(ManagementError):
        ActivityPhotoSelection.parse(values)


def test_scope_and_selection_are_bound_to_entry_session_and_permission():
    selection = ActivityPhotoSelection.parse(_SELECT)
    assert selection.reference == _SELECT["reference"] and selection.receipt == 1
    scope = ActivityPhotoScope.open(_CONTEXT, "session")
    scope.require_context(_CONTEXT, "session")
    for changed in (replace(_CONTEXT, installation_id="other"), replace(_CONTEXT, panel="SDVECUD"),
                    replace(_CONTEXT, capabilities="changed")):
        assert ActivityPhotoScope.open(changed, "session") != scope
    for context, session in ((replace(_CONTEXT, services={}), "session"),
                             (replace(_CONTEXT, capabilities=""), "session"), (_CONTEXT, None), (_CONTEXT, "")):
        with pytest.raises(ManagementError):
            ActivityPhotoScope.open(context, session)
    with pytest.raises(ManagementError):
        scope.require_context(_CONTEXT, "changed")


@pytest.mark.parametrize(("signal", "device", "media", "detector"), [
    ("1", "YP06", True, "YP06"), ("1", "YP", True, "YP"), ("1", "YR", False, None),
    ("1", "VR", True, None), ("1", "VR06", True, None), ("1", "other", True, None), ("1", None, True, None),
])
def test_photo_candidate_matches_the_official_transport_branch(signal, device, media, detector):
    candidate = activity_photo_candidate(_SELECT["reference"], signal, device, media)
    assert candidate.detector == detector and candidate.signal_id == signal


def test_unusable_signal_identity_can_never_open_a_picture():
    for signal in ("0", "abc", "١", "1" * 21):
        assert activity_photo_candidate(_SELECT["reference"], signal, "YP", True) is None


@pytest.mark.parametrize(("requested", "actual", "signal", "matches"), [
    ("YP", "YP06", "10", True), ("YP02", "YP02", "10", True), ("YP02", "YP06", "10", False),
    ("YP", "YR06", "10", False), ("YP", "YP06", 10, False), ("YP", "YP06", "11", False),
    ("YP", "bad", "10", False), ("YP", None, "10", False), ("bad", "YP06", "10", False),
])
def test_photo_reply_proves_the_event_and_reported_detector(requested, actual, signal, matches):
    assert ActivityPhotoOrigin("10", requested, 300, 1800).matches({"idSignal": signal, "deviceCode": actual}) is matches


def add_page(state, options, signals, now=10):
    token = state.begin(_CONTEXT, "session", ManagementAction.LIST_ACTIVITY, options, now=now)
    page = activity_page({"reg": signals}, token.page, _CONTEXT.installation_id)
    assert "photos" not in page and "synthetic" not in repr(dict(page))
    confirmed = state.confirm(token, page, now=now, observed_at=1000 + now)
    assert confirmed is not None
    current = state.view(_CONTEXT, "session", now=now)["sources"]["activity"]
    return confirmed, current


def photo_selection(ack, reference):
    return ActivityPhotoSelection(ack["instance_id"], ack["receipt"], reference)


def test_projected_activity_alone_cannot_authorize_photo_reads():
    history = PrivateHistoryState()
    token = history.begin(_CONTEXT, "session", ManagementAction.LIST_ACTIVITY, {}, now=10)
    page = activity_page({"reg": [{"idSignal": "1", "device": "YP", "img": 1}]}, token.page, _CONTEXT.installation_id)
    ack = history.confirm(token, dict(page), now=10, observed_at=1010)
    assert ack is not None
    source = history.view(_CONTEXT, "session", now=10)["sources"]["activity"]
    row = source["value"]["items"][0]
    assert row["has_media"] is True and "photos" not in source
    with pytest.raises(ManagementError):
        history.activity_photo(photo_selection(ack, row["reference"]), now=10)


def test_duplicate_signals_across_pages_lose_authority_and_original_expiry_is_preserved():
    history = PrivateHistoryState()
    initial = [{"idSignal": "1", "device": "YP", "img": 1}, {"idSignal": "2", "device": "YR", "img": 1}]
    first, source = add_page(history, {"limit": 2}, initial)
    refs = [row["reference"] for row in source["value"]["items"]]
    assert [row["expires_at"] for row in source["photos"]] == [1310, 1310]
    assert history.activity_photo(photo_selection(first, refs[0]), now=10).detector == "YP"
    second, source = add_page(history, {"cursor": source["next_cursor"]}, [
        {"idSignal": "1", "device": "YP", "img": 0, "time": "another occurrence"},
        {"idSignal": "3", "device": "YP05", "img": 1},
    ], now=100)
    third_ref = source["value"]["items"][-1]["reference"]
    assert [row["reference"] for row in source["photos"]] == [refs[1], third_ref]
    assert history.next_expiry() == 310
    with pytest.raises(ManagementError):
        history.activity_photo(photo_selection(first, refs[1]), now=100)
    with pytest.raises(ManagementError):
        history.activity_photo(photo_selection(second, refs[0]), now=100)
    with pytest.raises(ManagementError):
        history.activity_photo(photo_selection(second, refs[1]), now=310)
    assert history.activity_photo(photo_selection(second, third_ref), now=310).signal_id == "3"
    with pytest.raises(ManagementError):
        history.activity_photo(photo_selection(second, third_ref), now=400)


def test_same_page_duplicates_and_scope_loss_never_leave_an_open_photo():
    history = PrivateHistoryState()
    repeated = {"idSignal": "1", "device": "YP", "img": 1}
    old, source = add_page(history, {"limit": 2}, [repeated, repeated])
    ref = source["value"]["items"][0]["reference"]
    assert "photos" not in source
    with pytest.raises(ManagementError):
        history.activity_photo(photo_selection(old, ref), now=10)
    ack, _ = add_page(history, {"limit": 1}, [repeated], now=15)
    with pytest.raises(ManagementError):
        history.activity_photo(replace(photo_selection(ack, ref), instance=old["instance_id"][::-1]), now=15)
    assert history.activity_photo(photo_selection(ack, ref), now=15).detector == "YP"
    token = history.begin(_CONTEXT, "session", ManagementAction.LIST_ACTIVITY, {}, now=16)
    with pytest.raises(ManagementError):
        history.activity_photo(photo_selection(ack, ref), now=16)
    history.fail(token)
    assert history.view(_CONTEXT, "changed", now=17)["sources"]["activity"]["state"] == "unknown"
