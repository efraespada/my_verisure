"""Exercise shared delay observations without HA, clocks or provider traffic.

Generated with ha-integration@aurora-smart-home v1.1.0
https://github.com/tonylofgren/aurora-smart-home
"""

from copy import deepcopy
from dataclasses import replace

import pytest

from custom_components.my_verisure.core.application.management import ManagementAction as A, ManagementContext, ManagementError
from custom_components.my_verisure.core.application.panel_settings_state import PanelSettingsState

LEGACY = {"entry_time_total": 30, "exit_time_total": 60, "entry_time_partial": 45, "exit_time_partial": 90}
OPTIONS = {"entry": [30, 45, 60], "exit": [60, 90, 120]}


def context(panel="SDVFAST", installation="synthetic", writable=True):
    return ManagementContext(installation, panel, "permissions", {"511" if writable else "403": {}})


def partition_read():
    return {"partitions": [{"id": "P1", "name": "Synthetic partition", "modes": [
        {"id": "M1", "label": "Synthetic mode", "entryTime": 30, "exitTime": 60},
        {"id": "M2", "entryTime": 60, "exitTime": None},
    ]}], "write_options": {"entry": [30, 60, 90, 120], "exit": [30, 60, 90, 120]}}


def view(state, ctx, now=0, session="session"):
    return state.view(ctx.installation_id, ctx.panel, session, now=now)


def read(state, ctx, result=None, now=0, wall=1000):
    token = state.begin(ctx, "session", A.GET_ENTRY_EXIT_DELAYS, {})
    if result is None:
        result = {**LEGACY, "write_options": OPTIONS} if ctx.panel == "SDVFAST" else partition_read()
    assert state.confirm(token, result, now=now, observed_at=wall)
    return view(state, ctx, now)


def test_legacy_observation_is_shared_scoped_nullable_and_defensive():
    state, ctx = PanelSettingsState(), context()
    assert view(state, ctx)["resources"] == []
    snapshot = read(state, ctx)
    row = snapshot["resources"][0]
    assert snapshot["kind"] == "legacy" and snapshot["read"]["value"] == 1
    assert row["settings"]["entry_time_total"]["value"] == 30
    assert row["settings"]["entry_time_total"]["source"] == "panel_configuration"
    assert row["reference"].startswith("panel_") and len(row["reference"]) == 70
    row["settings"]["entry_time_total"]["value"] = 9999
    assert view(state, ctx)["resources"][0]["settings"]["entry_time_total"]["value"] == 30
    read(state, ctx, {**LEGACY, "entry_time_total": None, "write_options": None}, now=5, wall=1005)
    setting = view(state, ctx, 5)["resources"][0]["settings"]["entry_time_total"]
    assert setting["state"] == "unknown" and setting["value"] is None
    assert setting["last_confirmed"]["value"] == 30
    assert view(state, ctx, 5)["write_options"] is None


def test_expiry_failure_and_new_reads_preserve_dated_history_without_replay():
    state, ctx = PanelSettingsState(), context()
    read(state, ctx)
    assert state.next_expiry() == 300
    assert view(state, ctx, 299)["resources"][0]["settings"]["exit_time_total"]["state"] == "confirmed"
    setting = view(state, ctx, 300)["resources"][0]["settings"]["exit_time_total"]
    assert setting["state"] == "stale" and setting["value"] is None
    assert setting["last_confirmed"]["observed_at"] == 1000
    assert state.next_expiry() is None
    token = state.begin(ctx, "session", A.GET_ENTRY_EXIT_DELAYS, {})
    assert view(state, ctx, 301)["read"]["state"] == "pending"
    assert state.fail(token)
    assert not state.fail(token)
    assert view(state, ctx, 301)["resources"][0]["settings"]["exit_time_total"]["state"] == "unconfirmed"
    read(state, ctx, now=302, wall=1302)
    assert view(state, ctx, 302)["resources"][0]["settings"]["exit_time_total"]["value"] == 60


def test_whole_legacy_write_confirms_exact_results_and_invalidates_only_its_scope():
    state, ctx = PanelSettingsState(), context()
    read(state, ctx)
    token = state.begin(ctx, "session", A.SET_ENTRY_EXIT_DELAYS, {**LEGACY, "entry_time_total": 60, "expected": LEGACY})
    assert view(state, ctx)["resources"][0]["settings"]["entry_time_total"]["state"] == "pending"
    assert state.confirm(token, {**LEGACY, "entry_time_total": 60}, now=50, observed_at=1050)
    assert not state.confirm(token, LEGACY, now=50, observed_at=1050)
    assert view(state, ctx, 50)["resources"][0]["settings"]["entry_time_total"]["value"] == 60


def test_partition_write_does_not_re_date_other_modes_and_unknown_fields_stay_unknown():
    state, ctx = PanelSettingsState(), context("SDVECU")
    before = read(state, ctx)
    first, second = before["resources"]
    assert second["settings"]["exit_time"]["state"] == "unknown"
    token = state.begin(ctx, "session", A.SET_PARTITION_DELAYS, {"partition_id": "P1", "mode_id": "M1", "entry_time": 60,
        "expected": {"entry_time": 30, "exit_time": 60}})
    result = {"partition_id": "P1", "mode_id": "M1", "entry_time": 60, "exit_time": 60}
    assert state.confirm(token, result, now=50, observed_at=1050)
    rows = view(state, ctx, 50)["resources"]
    assert rows[0]["reference"] == first["reference"]
    assert rows[0]["settings"]["entry_time"]["observed_at"] == 1050
    assert rows[1]["settings"]["entry_time"]["observed_at"] == 1000
    assert view(state, ctx, 300)["resources"][1]["settings"]["entry_time"]["state"] == "stale"
    assert view(state, ctx, 300)["resources"][0]["settings"]["entry_time"]["state"] == "confirmed"


@pytest.mark.parametrize("change", ["session", "panel", "installation"])
def test_scope_changes_discard_history_and_late_results(change):
    state, ctx = PanelSettingsState(), context()
    read(state, ctx)
    token = state.begin(ctx, "session", A.SET_ENTRY_EXIT_DELAYS, LEGACY)
    target, session = ctx, "session"
    if change == "session":
        session = "other"
    elif change == "panel":
        target = replace(ctx, panel="SDVECU")
    else:
        target = replace(ctx, installation_id="other")
    assert view(state, target, session=session)["resources"] == []
    assert not state.confirm(token, LEGACY, now=5, observed_at=1005)
    assert not state.fail(token)
    state.clear()
    state.clear()


def test_new_intent_supersedes_old_without_leaving_a_pending_resource():
    state, ctx = PanelSettingsState(), context("SDVECU")
    read(state, ctx)
    old = state.begin(ctx, "session", A.SET_PARTITION_DELAYS, {"partition_id": "P1", "mode_id": "M1", "entry_time": 60})
    new = state.begin(ctx, "session", A.GET_ENTRY_EXIT_DELAYS, {})
    assert not state.confirm(old, {}, now=1, observed_at=1001)
    assert state.confirm(new, {"partitions": []}, now=2, observed_at=1002)
    assert view(state, ctx, 2)["resources"] == []
    assert view(state, ctx, 2)["read"]["value"] == 0
    assert state.next_expiry() == 302


def test_partition_write_can_publish_an_explicit_unseen_target_without_inventing_other_modes():
    state, ctx = PanelSettingsState(), context("SDVECU")
    token = state.begin(ctx, "session", A.SET_PARTITION_DELAYS, {"partition_id": "P1", "mode_id": "M1", "entry_time": 60})
    assert state.confirm(token, {"partition_id": "P1", "mode_id": "M1", "entry_time": 60, "exit_time": None}, now=0, observed_at=1000)
    snapshot = view(state, ctx)
    assert len(snapshot["resources"]) == 1 and snapshot["read"]["state"] == "unknown"
    assert snapshot["resources"][0]["partition_name"] == "P1"


@pytest.mark.parametrize("result", [None, [], {}, {**LEGACY, "entry_time_total": False}, {**LEGACY, "extra": "private"}])
def test_bad_write_results_never_become_confirmed(result):
    state, ctx = PanelSettingsState(), context()
    token = state.begin(ctx, "session", A.SET_ENTRY_EXIT_DELAYS, LEGACY)
    assert not state.confirm(token, result, now=0, observed_at=1000)
    assert view(state, ctx)["resources"][0]["settings"]["entry_time_total"]["state"] == "unconfirmed"


@pytest.mark.parametrize("result", [
    {"partitions": None}, {"partitions": [None]},
    {"partitions": [{"id": "bad id", "modes": []}]},
    {"partitions": [{"id": "P1", "modes": []}, {"id": "P1", "modes": []}]},
    {"partitions": [{"id": "P1", "modes": None}]},
    {"partitions": [{"id": "P1", "modes": [None]}]},
    {"partitions": [{"id": "P1", "modes": [{"id": "M1", "entryTime": True}]}]},
    {"partitions": [{"id": "P1", "modes": [{"id": "M1"}, {"id": "M1"}]}]},
])
def test_ambiguous_or_malformed_reads_fail_closed(result):
    state, ctx = PanelSettingsState(), context("SDVECU")
    token = state.begin(ctx, "session", A.GET_ENTRY_EXIT_DELAYS, {})
    assert not state.confirm(token, result, now=0, observed_at=1000)
    assert view(state, ctx)["read"]["state"] == "unconfirmed"


@pytest.mark.parametrize("patch", [{}, {"write_options": {}}, {"write_options": {"entry": [], "exit": True}},
    {"write_options": {"entry": [True], "exit": []}}, {"write_options": {"entry": [30, 30], "exit": []}},
    {"write_options": {"entry": [-1], "exit": []}}, {"entry_time_total": -1}, {"entry_time_total": 10000}])
def test_legacy_read_shape_ranges_and_choices_are_validated(patch):
    state, ctx = PanelSettingsState(), context()
    result = {**LEGACY, "write_options": OPTIONS, **patch} if patch else LEGACY
    token = state.begin(ctx, "session", A.GET_ENTRY_EXIT_DELAYS, {})
    assert not state.confirm(token, result, now=0, observed_at=1000)


@pytest.mark.parametrize("case", ["root", "extra", "partitions_size", "modes_size", "total_size", "options_size", "pid_type", "mid_type", "mid_invalid"])
def test_partition_reads_are_bounded_and_only_use_unambiguous_identities(case):
    result = deepcopy(partition_read())
    if case == "root":
        result = {}
    elif case == "extra":
        result["private"] = "ignored"
    elif case == "partitions_size":
        result["partitions"] *= 513
    elif case == "modes_size":
        result["partitions"][0]["modes"] *= 257
    elif case == "total_size":
        result["partitions"] = [{"id": f"P{i}", "modes": [{"id": f"M{j}"} for j in range(257)]} for i in range(2)]
    elif case == "options_size":
        result["write_options"]["entry"] = list(range(10001))
    elif case == "pid_type":
        result["partitions"][0]["id"] = 1
    elif case == "mid_type":
        result["partitions"][0]["modes"][0]["id"] = 1
    else:
        result["partitions"][0]["modes"][0]["id"] = "bad id"
    state, ctx = PanelSettingsState(), context("SDVECU")
    token = state.begin(ctx, "session", A.GET_ENTRY_EXIT_DELAYS, {})
    assert not state.confirm(token, result, now=0, observed_at=1000)


@pytest.mark.parametrize("label", [None, "", "x" * 129, "line\nbreak", 1])
def test_invalid_labels_use_resource_ids_and_results_are_copied(label):
    state, ctx = PanelSettingsState(), context("SDVECU")
    result = partition_read()
    result["partitions"][0].update(name=label)
    result["partitions"][0]["modes"][0].update(label=label)
    snapshot = read(state, ctx, result)
    assert snapshot["resources"][0]["partition_name"] == "P1"
    assert snapshot["resources"][0]["mode_label"] == "M1"
    snapshot["write_options"]["entry"].clear()
    assert view(state, ctx)["write_options"]["entry"]


@pytest.mark.parametrize("clock", [None, True, -1, float("nan"), float("inf")])
def test_bad_clocks_cannot_confirm_a_result(clock):
    state, ctx = PanelSettingsState(), context()
    token = state.begin(ctx, "session", A.GET_ENTRY_EXIT_DELAYS, {})
    assert not state.confirm(token, {**LEGACY, "write_options": OPTIONS}, now=clock, observed_at=1000)


@pytest.mark.parametrize("scope", [(None, "SDVFAST", "session"), ("", "SDVFAST", "session"),
    ("x" * 129, "SDVFAST", "session"), ("test", None, "session"), ("test", "OTHER", "session"),
    ("test", "SDVFAST", None), ("test", "SDVFAST", ""), ("test", "SDVFAST", "x" * 1025)])
def test_invalid_scope_clears_previous_authority(scope):
    state, ctx = PanelSettingsState(), context()
    read(state, ctx)
    assert state.view(*scope, now=1)["kind"] is None
    assert state.view(*scope, now=1)["resources"] == []


@pytest.mark.parametrize("action,values,session,ctx", [("get_entry_exit_delays", {}, "session", context()),
    (A.LIST_KEYS, {}, "session", context()), (A.SET_ENTRY_EXIT_DELAYS, LEGACY, "session", context(writable=False)),
    (A.GET_ENTRY_EXIT_DELAYS, {}, None, context()), (A.GET_ENTRY_EXIT_DELAYS, {"extra": 1}, "session", context())])
def test_invalid_intents_have_no_pending_observations(action, values, session, ctx):
    state = PanelSettingsState()
    with pytest.raises(ManagementError):
        state.begin(ctx, session, action, values)
    assert view(state, ctx)["read"]["state"] == "unknown"


@pytest.mark.parametrize("patch", [{"mode_id": "other"}, {"entry_time": 30}, {"exit_time": True}, {"extra": "private"}])
def test_partition_write_confirmation_binds_both_identity_and_values(patch):
    state, ctx = PanelSettingsState(), context("SDVECU")
    token = state.begin(ctx, "session", A.SET_PARTITION_DELAYS, {"partition_id": "P1", "mode_id": "M1", "entry_time": 60})
    assert not state.confirm(token, {"partition_id": "P1", "mode_id": "M1", "entry_time": 60, "exit_time": 60, **patch}, now=0, observed_at=1000)
