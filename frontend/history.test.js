import { test } from "node:test";
import assert from "node:assert/strict";
import { historyModel, historyIntent, historyConfirmed, historyGroups, inboxSelections } from "./history.js";

const instance = "a".repeat(32), reference = "b".repeat(64), cursor = "c".repeat(64);
const row = { reference, title: "<literal>", kind: 31, signal_type: 31, device_name: "Synthetic detector", actor: null, source: null,
  occurred_at: "provider time", has_media: false, incident_reported: false };
const activity = { items: [row], offset: 0, limit: 30, more_possible: true, pages_read: [{ position: 0, observed_at: 1000, added: 1 }],
  capped: false, query: { offset: 0, limit: 30, signal_types: [0] } };
const inbox = { category: "ALARM", page: 0, pages: 2, items: [{ reference, title: "Synthetic message", body: "<a>literal</a>\nNext", occurred_at: null, unread: false }],
  pages_read: [{ position: 0, observed_at: 1000, added: 1 }], capped: false, query: { category: "ALARM", page: 0 } };
const counts = { categories: [{ category: "ALARM", unread: 0 }], reported_unread: 0, query: {} };
const observed = value => ({ state: "confirmed", value, observed_at: 1000, receipt: 1, next_cursor: cursor, last_confirmed: { value, observed_at: 1000 } });
function fixture() {
  return structuredClone({ entry_id: "one", reason: null, actions: ["list_activity", "list_inbox", "get_inbox_counts"], history: { instance_id: instance,
    sources: { activity: observed(activity), inbox_ALARM: observed(inbox), inbox_EVENT: { state: "unknown" }, counts: observed(counts) } } });
}
const stripped = value => Object.fromEntries(Object.entries(value).filter(([key]) => !["query", "pages_read", "capped"].includes(key)));

test("only current authorized inbox receipts yield message selections", () => {
  const selected = fixture(), source = "inbox_ALARM", row = selected.history.sources[source];
  const admitted = (name = source, time = 1000) => inboxSelections(selected, historyModel(selected, time), name);
  assert.equal(admitted().size, 0);
  selected.private_actions = ["some_action"];
  assert.equal(admitted().size, 0);
  selected.private_actions = ["inbox_read_state"];
  assert.equal(admitted("activity").size, 0);
  assert.equal(admitted("inbox_EVENT").size, 0);
  assert.equal(admitted().size, 0);
  row.editable = Array(201).fill(reference);
  assert.equal(admitted().size, 0);
  row.editable = [];
  assert.equal(admitted().size, 0);
  row.editable = [reference];
  assert.equal(admitted().size, 0);
  row.value.items[0].occurred_at = "provider date";
  row.value.items[0].unread = null;
  assert.equal(admitted().size, 0);
  row.value.items[0].unread = true;
  row.value.items[0].reference = null;
  assert.equal(admitted().size, 0);
  row.value.items[0].reference = reference;
  assert.equal(admitted(source, 1300).size, 0);
  assert.deepEqual(admitted().get(reference), { instance, category: "ALARM", receipt: 1, reference });
});

test("private sources preserve literal text, false, zero, independent dates and unknown categories", () => {
  const selected = fixture(), model = historyModel(selected, 1000);
  assert.equal(model.sources.length, 4);
  assert.equal(model.sources[0].observation.current.value.items[0].title, "<literal>");
  assert.equal(model.sources[1].observation.current.value.items[0].unread, false);
  assert.equal(model.sources[2].observation.current, null);
  assert.equal(model.sources[3].observation.current.value.reported_unread, 0);
  assert.equal(model.sources[3].observation.next_cursor, null);
  model.sources[0].observation.current.value.items[0].title = "Changed";
  assert.equal(selected.history.sources.activity.value.items[0].title, "<literal>");
  selected.history.sources.activity.value.items[0] = { ...row, reference: null, actor: "Synthetic", source: "App", kind: "unknown", has_media: null, incident_reported: null };
  assert.equal(historyModel(selected, 1000).sources[0].observation.current.value.items[0].has_media, null);
});

test("initial reads compile observed groups and dates without a provider time conversion", () => {
  const selected = fixture();
  assert.deepEqual(historyIntent(selected, "activity", {}, 1000).values, { offset: 0, limit: 30, signal_types: [0] });
  const input = { date_from: "2028-02-29", date_to: "2028-03-01", groups: ["powercuts", "media"] };
  const intent = historyIntent(selected, "activity", input, 1000);
  assert.equal(intent.values.date_from, "2028-02-29");
  assert.deepEqual(intent.values.signal_types, [...new Set([...historyGroups.powercuts, ...historyGroups.media])].sort((a, b) => a - b));
  assert.deepEqual(historyIntent(selected, "inbox_EVENT", {}, 1000).values, { category: "EVENT", page: 0 });
  assert.deepEqual(historyIntent(selected, "counts", {}, 1000).values, {});
  selected.history = {};
  assert.equal(historyIntent(selected, "activity", {}, 1000).instance, null);
});

test("only a current exact continuation can advance its original source and query", () => {
  const selected = fixture();
  const intent = historyIntent(selected, "activity", { cursor }, 1000);
  assert.deepEqual(intent.values, { cursor });
  assert.equal(intent.query.offset, 30);
  assert.equal(historyIntent(selected, "inbox_ALARM", { cursor }, 1000).query.page, 1);
  for (const [source, input] of [["counts", { cursor }], ["inbox_EVENT", { cursor }], ["activity", { cursor: reference }], ["activity", { cursor, groups: ["all"] }]])
    assert.throws(() => historyIntent(selected, source, input, 1000), /history_read_required/);
  assert.throws(() => historyIntent(selected, "activity", { cursor }, 1300), /history_read_required/);
  selected.history.sources.activity.value.capped = true;
  assert.throws(() => historyIntent(selected, "activity", { cursor }, 1000), /history_read_required/);
});

test("unavailable, malformed, oversized and future-dated observations never authorize a private view", () => {
  for (const mutate of [s => s.reason = "stale", s => s.actions = [], s => s.history.instance_id = "raw", s => s.history = null]) {
    const selected = fixture(); mutate(selected);
    const model = historyModel(selected, 1000);
    assert(model.sources.every(source => !source.observation.current));
  }
  for (const mutate of [o => o.state = "invalid", o => o.receipt = 0, o => o.observed_at = 1100, o => o.value = null,
    o => o.value.items = [null], o => o.value.items = [{}], o => o.value.items = Array(201).fill(row),
    o => o.value.items[0].reference = "raw-id", o => o.value.items[0].title = "x".repeat(129), o => o.value.items[0].kind = true,
    o => o.value.items[0].has_media = 0, o => o.value.items[0].actor = "\u0000", o => o.value.items[0].token = "PRIVATE",
    o => o.value.offset = true, o => o.value.limit = 0, o => o.value.more_possible = 0, o => o.value.capped = 0,
    o => o.value.query.signal_types = [0, 31], o => o.value.query.date_from = "2027-02-29",
    o => o.value.pages_read = [], o => o.value.pages_read[0].added = 2, o => o.value.pages_read[0].position = 1,
    o => o.value.pages_read[0].observed_at = 1100, o => o.value.pages_read.push({ ...o.value.pages_read[0] }),
    o => o.value.token = "PRIVATE"]) {
    const selected = fixture(); mutate(selected.history.sources.activity);
    assert.equal(historyModel(selected, 1000).sources[0].observation.current, null);
  }
  assert.deepEqual(historyModel(null, NaN).sources, []);
});

test("expired and failed observations retain dated history with no continuation", () => {
  const selected = fixture();
  let observation = historyModel(selected, 1300).sources[0].observation;
  assert.equal(observation.state, "stale"); assert.equal(observation.current, null); assert.equal(observation.history.observed_at, 1000); assert.equal(observation.next_cursor, null);
  selected.history.sources.activity.state = "unconfirmed";
  selected.history.sources.activity.value = null;
  observation = historyModel(selected, 1001).sources[0].observation;
  assert.equal(observation.history.value.items[0].title, "<literal>");
  selected.history.sources.activity.last_confirmed = { value: null, observed_at: 1000 };
  assert.equal(historyModel(selected, 1001).sources[0].observation.history, null);
});

test("initial inputs fail closed without including their private contents in errors", () => {
  for (const [source, input] of [["unknown", {}], ["activity", null], ["activity", { groups: [] }], ["activity", { groups: ["PRIVATE"] }],
    ["activity", { groups: ["all", "keys"] }], ["activity", { date_from: null }], ["activity", { date_to: "invalid" }],
    ["activity", { date_from: "2028-03-01", date_to: "2028-02-29" }], ["activity", { operation: "READ" }],
    ["inbox_ALARM", { category: "NEWS" }], ["counts", { operation: "READ" }]]) {
    assert.throws(() => historyIntent(fixture(), source, input, 1000), error => error.message === "history_read_required");
  }
  const selected = fixture(); selected.entry_id = "invalid/";
  assert.throws(() => historyIntent(selected, "activity", {}, 1000));
  assert.throws(() => historyIntent(fixture(), "activity", {}, Infinity));
});

test("success requires advanced matching shared receipts and the exact returned page", () => {
  for (const source of ["activity", "inbox_ALARM", "counts"]) {
    const selected = fixture(), intent = historyIntent(selected, source, {}, 1000), original = structuredClone(selected.history.sources[source].value);
    const result = { ...stripped(original), observation: { instance_id: instance, source, receipt: 2 } };
    assert.equal(historyConfirmed(selected, intent, result, 1000), false);
    selected.history.sources[source].receipt = 2;
    assert.equal(historyConfirmed(selected, intent, result, 1000), true);
    for (const bad of [null, { ...result, token: "PRIVATE" }, { ...result, items: null }]) assert.equal(historyConfirmed(selected, intent, bad, 1000), false);
    selected.history.sources[source].value.query = source === "activity" ? { offset: 1, limit: 30, signal_types: [0] } : { invalid: true };
    assert.equal(historyConfirmed(selected, intent, result, 1000), false);
  }
  const selected = fixture(), intent = historyIntent(selected, "activity", { cursor }, 1000);
  selected.history.instance_id = "f".repeat(32);
  assert.equal(historyConfirmed(selected, intent, { ...stripped(activity), observation: { instance_id: instance, source: "activity", receipt: 2 } }, 1000), false);
  assert.equal(historyConfirmed(null, null, null, 1000), false);
});

test("inbox, counters and page provenance reject malformed private publication", () => {
  for (const [source, mutate] of [
    ["inbox_ALARM", v => v.category = "NEWS"], ["inbox_ALARM", v => v.page = 1], ["inbox_ALARM", v => v.pages = true],
    ["inbox_ALARM", v => v.pages = 0], ["inbox_ALARM", v => v.query = { category: "NEWS", page: 0 }],
    ["inbox_ALARM", v => v.items[0].unread = 0], ["inbox_ALARM", v => v.items[0].body = "x".repeat(8193)],
    ["counts", v => v.categories = null], ["counts", v => v.categories = Array(33).fill(v.categories[0])], ["counts", v => v.categories[0].unread = true],
    ["counts", v => v.categories[0].category = "bad space"], ["counts", v => v.categories.push({ ...v.categories[0] })],
    ["counts", v => v.categories[0].token = "PRIVATE"], ["counts", v => v.reported_unread = false], ["counts", v => v.token = "PRIVATE"],
    ["activity", v => v.items.push({ ...v.items[0] })], ["activity", v => v.query.offset = -1], ["activity", v => v.query.limit = 31],
    ["activity", v => v.query.signal_types = []], ["activity", v => v.query.signal_types = [true]], ["activity", v => v.query.signal_types = Array(129).fill(1)],
    ["activity", v => v.query.extra = "PRIVATE"], ["activity", v => v.query = null], ["activity", v => v.query.date_to = "invalid"],
    ["activity", v => v.pages_read = Array(21).fill(v.pages_read[0])], ["activity", v => v.pages_read[0].observed_at = null], ["activity", v => v.pages_read[0].added = -1],
  ]) {
    const selected = fixture(); mutate(selected.history.sources[source].value);
    assert.equal(historyModel(selected, 1000).sources.find(row => row.source === source).observation.current, null);
  }
  const selected = fixture();
  selected.history.sources.counts.value.categories[0].unread = null;
  selected.history.sources.counts.value.reported_unread = null;
  assert.equal(historyModel(selected, 1000).sources[3].observation.current.value.reported_unread, null);
  selected.history.sources.activity.next_cursor = "invalid";
  assert.equal(historyModel(selected, 1000).sources[0].observation.next_cursor, null);
  for (const input of [{ limit: null }, { limit: 0 }, { limit: true }, { groups: null }, { groups: "keys" }, { groups: Array(8).fill("keys") }])
    assert.throws(() => historyIntent(fixture(), "activity", input, 1000));
});

test("the exact result acknowledgement cannot be borrowed across reads or runtime replacement", () => {
  const selected = fixture(), intent = historyIntent(selected, "activity", {}, 1000);
  selected.history.sources.activity.receipt = 2;
  const response = { ...stripped(activity), observation: { instance_id: instance, source: "activity", receipt: 2 } };
  for (const observation of [null, {}, { ...response.observation, receipt: 1 }, { ...response.observation, source: "counts" }, { ...response.observation, instance_id: "f".repeat(32) }])
    assert.equal(historyConfirmed(selected, intent, { ...response, observation }, 1000), false);
  assert.equal(historyConfirmed(selected, intent, { ...response, items: [] }, 1000), false);
  assert.equal(historyConfirmed(selected, intent, { ...response, items: [{ ...row, title: "Changed" }] }, 1000), false);
  assert.equal(historyConfirmed(selected, intent, { ...response, more_possible: false }, 1000), false);
  selected.history.sources.activity.value.capped = true;
  assert.equal(historyConfirmed(selected, intent, { ...response, items: [row, { ...row, reference: "e".repeat(64) }] }, 1000), true);
  selected.history.instance_id = "f".repeat(32);
  assert.equal(historyConfirmed(selected, intent, { ...response, observation: { ...response.observation, instance_id: selected.history.instance_id } }, 1000), true);
  selected.entry_id = "other";
  assert.equal(historyConfirmed(selected, intent, response, 1000), false);
});
