import { test } from "node:test";
import assert from "node:assert/strict";
import { panelDelays, delayAllowed, delayBaseline, delayChange, delayConfirmed } from "./delays.js";

const ref = "panel_" + "a".repeat(64);
const program = { entry_time_total: 30, exit_time_total: 60, entry_time_partial: 45, exit_time_partial: 90 };
const observation = value => ({ state: "confirmed", value, source: "panel_configuration", observed_at: 1000, last_confirmed: { value, observed_at: 1000 } });
const actions = ["get_entry_exit_delays", "set_entry_exit_delays", "set_partition_delays"];
function selected(kind = "legacy") {
  return { entry_id: "one", reason: null, actions, delay_write_options: { entry: [60, 30, 45], exit: [120, 60, 90] }, panel_delays: {
    kind, read: observation(1), resources: [{ reference: ref, kind, partition_id: "P1", mode_id: "M1", partition_name: " Synthetic partition ", mode_label: "Synthetic mode",
      settings: Object.fromEntries(Object.entries(kind === "legacy" ? program : { entry_time: 30, exit_time: 60 }).map(([field, value]) => [field, observation(value)])) }],
  } };
}
const change = (s, field = "entry_time_total", option = "60", baseline = program) => delayChange(s, ref, field, option, baseline, 1000);

test("shared panel observations keep bounded identities, choices and dated metadata", () => {
  const s = selected(), model = panelDelays(s, 1000);
  assert.equal(model.kind, "legacy");
  assert.deepEqual(model.choices, { entry: [30, 45, 60], exit: [60, 90, 120] });
  assert.deepEqual(delayBaseline(model.resources[0], model.choices), program);
  assert.equal(model.resources[0].partition_name, "Synthetic partition");
  model.choices.entry.length = 0;
  assert.equal(s.delay_write_options.entry.length, 3);
  assert.deepEqual(change(s), { action: "set_entry_exit_delays", values: { ...program, entry_time_total: 60, expected: program } });
  assert.equal(change(s, "exit_time_total", "90").values.exit_time_total, 90);
  const p = selected("partitioned");
  assert.deepEqual(change(p, "entry_time", "60", { entry_time: 30, exit_time: 60 }), {
    action: "set_partition_delays", values: { partition_id: "P1", mode_id: "M1", entry_time: 60, expected: { entry_time: 30, exit_time: 60 } },
  });
});

test("missing and malformed panel catalogs never expose executable resources", () => {
  for (const payload of [undefined, null, [], {}, { kind: "future", resources: [] }, { kind: "legacy", resources: null }, { kind: "legacy", resources: Array(513).fill({}) }]) {
    assert.deepEqual(panelDelays({ panel_delays: payload }, 1000).resources, []);
  }
  assert.equal(panelDelays(null, 1000).kind, null);
  for (const patch of [null, [], { kind: "partitioned" }, { reference: 1 }, { reference: "PRIVATE" }, { settings: null }, { settings: {} }]) {
    const s = selected();
    s.panel_delays.resources = [patch === null || Array.isArray(patch) ? patch : { ...s.panel_delays.resources[0], ...patch }];
    assert.equal(panelDelays(s, 1000).kind, null);
  }
  for (const kind of ["legacy", "partitioned"]) {
    const s = selected(kind);
    s.panel_delays.resources.push(structuredClone(s.panel_delays.resources[0]));
    assert.equal(panelDelays(s, 1000).kind, null);
  }
  const s = selected();
  s.panel_delays.resources.push({ ...s.panel_delays.resources[0], reference: "panel_" + "b".repeat(64) });
  assert.equal(panelDelays(s, 1000).kind, null);
  for (const field of ["partition_id", "mode_id"]) for (const value of [null, "bad id", "x".repeat(49)]) {
    const s = selected("partitioned");
    s.panel_delays.resources[0][field] = value;
    assert.equal(panelDelays(s, 1000).kind, null);
  }
});

test("uncertain options, labels and observations are represented without guessing", () => {
  for (const offered of [null, [], { entry: null, exit: [] }, { entry: Array(10001).fill(30), exit: [] },
    { entry: [30, 30], exit: [] }, { entry: [true], exit: [] }, { entry: [-1], exit: [10000] }]) {
    const s = selected(); s.delay_write_options = offered;
    assert.deepEqual(panelDelays(s, 1000).choices, { entry: [], exit: [] });
  }
  for (const name of [null, "", "x".repeat(129), "line\nbreak"]) {
    const s = selected("partitioned");
    s.panel_delays.resources[0].partition_name = name;
    assert.equal(panelDelays(s, 1000).resources[0].partition_name, "P1");
  }
  for (const value of [null, {}, { state: "future", source: "PRIVATE", observed_at: "PRIVATE" },
    { ...observation(30), value: true }, { ...observation(30), source: null },
    { ...observation(30), last_confirmed: { value: true } }, { ...observation(30), last_confirmed: { value: 30, observed_at: -1 } }]) {
    const s = selected(); s.panel_delays.resources[0].settings.entry_time_total = value;
    const row = panelDelays(s, 1000).resources[0];
    if (value?.last_confirmed?.value !== 30 || value.last_confirmed.observed_at === -1) assert.equal(row.settings.entry_time_total.last_confirmed, null);
    assert.equal(delayBaseline(row, panelDelays(s, 1000).choices) === null, value?.value !== 30 || value?.source === null);
  }
  assert.equal(delayBaseline({ kind: "future" }, {}), null);
});

test("current authority expires at five minutes and rejects future or absent receipt times", () => {
  assert.equal(panelDelays(selected(), 1299.999).resources[0].settings.entry_time_total.state, "confirmed");
  for (const now of [1300, 939]) {
    const field = panelDelays(selected(), now).resources[0].settings.entry_time_total;
    assert.equal(field.state, "stale"); assert.equal(field.value, null); assert.equal(field.last_confirmed.value, 30);
  }
  const s = selected(); s.panel_delays.resources[0].settings.entry_time_total.observed_at = NaN;
  assert.equal(panelDelays(s, 1000).resources[0].settings.entry_time_total.state, "stale");
});

test("edit builders require current exact permissions, offered canonical seconds and the full rendered baseline", () => {
  for (const s of [null, { reason: null, actions: "set_entry_exit_delays" }, { ...selected(), reason: false }, { ...selected(), actions: [] }]) {
    assert.equal(delayAllowed(s, "set_entry_exit_delays"), false);
    assert.throws(() => change(s));
  }
  for (const [field, option, expected] of [["PRIVATE", "60", program], ["entry_time_total", true, program], ["entry_time_total", "030", program],
    ["entry_time_total", "9999", program], ["entry_time_total", "60", null], ["entry_time_total", "60", {}],
    ["entry_time_total", "60", { ...program, entry_time_total: 45 }]]) assert.throws(() => change(selected(), field, option, expected));
  const s = selected(); s.panel_delays.resources[0].settings.exit_time_total = { ...observation(60), state: "pending" };
  assert.throws(() => change(s));
  assert.throws(() => delayChange(selected(), "missing", "entry_time_total", "60", program, 1000));
});

test("confirmation requires a current scoped catalog and matching complete readback", () => {
  const s = selected(), get = "get_entry_exit_delays", set = "set_entry_exit_delays";
  const result = { ...program, write_options: s.delay_write_options };
  assert(delayConfirmed(s, get, {}, result, 1000));
  for (const value of [null, [], {}, { ...result, entry_time_total: true }, { ...program, extra: true }]) assert(!delayConfirmed(s, get, {}, value, 1000));
  assert(delayConfirmed(s, get, {}, { ...result, entry_time_total: null }, 1000));
  assert(!delayConfirmed(s, get, {}, result, 1300));
  assert(!delayConfirmed({ ...s, actions: [] }, get, {}, result, 1000));
  assert(delayConfirmed(s, set, { ...program, expected: program }, program, 1000));
  for (const value of [{ ...program, extra: true }, { ...program, entry_time_total: 60 }]) assert(!delayConfirmed(s, set, program, value, 1000));
  assert(!delayConfirmed(s, set, { ...program, entry_time_total: 60 }, program, 1000));
  const missing = selected(); missing.panel_delays.resources = [];
  assert(!delayConfirmed(missing, set, program, program, 1000));
  const p = selected("partitioned"), partValues = { partition_id: "P1", mode_id: "M1", entry_time: 30, exit_time: 60 }, partSet = "set_partition_delays";
  assert(delayConfirmed(p, get, {}, { partitions: [] }, 1000));
  assert(!delayConfirmed(p, get, {}, {}, 1000));
  assert(delayConfirmed(p, partSet, partValues, partValues, 1000));
  assert(!delayConfirmed(s, partSet, partValues, partValues, 1000));
  assert(!delayConfirmed(p, set, program, program, 1000));
  for (const patch of [{ partition_id: "other" }, { mode_id: "other" }, { exit_time: true }, { extra: "PRIVATE" }]) assert(!delayConfirmed(p, partSet, partValues, { ...partValues, ...patch }, 1000));
  assert(!delayConfirmed(p, partSet, { ...partValues, partition_id: "other" }, partValues, 1000));
  assert(!delayConfirmed({ ...s, panel_delays: {} }, get, {}, result, 1000));
});

export { selected, observation, program, ref };
