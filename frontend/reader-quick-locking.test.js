import { test } from "node:test";
import assert from "node:assert/strict";

import { ReaderQuickLockingRead, readerQuickLockingScope } from "./reader-quick-locking.js";

const scope = "1".repeat(64), a = "physical_" + "a".repeat(64), b = "physical_" + "b".repeat(64);
const fixture = () => ({ entry_id: "one", reason: null, reader_quick_locking_scope: scope,
  reader_quick_locking_devices: [a, b], devices: [
    { family: "VK", reference: a, alias: "<Reader A>" }, { family: "VK", reference: b, alias: null },
    null, { family: "VK", reference: "irrelevant" },
  ] });
const rows = (first, second) => [{ reference: a, enabled: first }, { reference: b, enabled: second }];
const token = "7".repeat(32);
const reply = (state, readers, omitted = 0, received_at = 1000, review = null, changed = null) => ({
  entry_id: "one", scope, reading: { state, readers, omitted }, received_at, review, changed,
});

test("the private read sends one scoped request and projects only registered reader labels", async () => {
  const selected = fixture(), sent = [];
  let time = 0;
  const reader = new ReaderQuickLockingRead(async (...args) => {
    sent.push(args);
    return { ok: true, json: async () => reply("mixed", rows(true, false)) };
  }, () => {}, () => time);
  assert.equal(readerQuickLockingScope(null), null);
  assert.equal(readerQuickLockingScope({ ...selected, reason: "unavailable" }), null);
  assert.equal(readerQuickLockingScope(selected), scope);
  for (const invalid of [null, { ...selected, reason: "forbidden" }, { ...selected, reader_quick_locking_scope: "invalid" },
    { ...selected, reader_quick_locking_devices: [] }, { ...selected, reader_quick_locking_devices: Array(65).fill(a) },
    { ...selected, reader_quick_locking_devices: [a, a] }, { ...selected, reader_quick_locking_devices: [a, 1] },
    { ...selected, reader_quick_locking_devices: [a, "wrong"] }, { ...selected, devices: null },
    { ...selected, devices: [{ family: "VV", reference: a }, { family: "VK", reference: b }] },
    { ...selected, devices: [selected.devices[0], selected.devices[0]] }]) {
    await reader.read(invalid);
  }
  assert.equal(sent.length, 0);
  await reader.read(selected);
  assert.deepEqual(sent, [["/api/my_verisure/reader_quick_locking/one", { method: "POST",
    headers: { "X-My-Verisure-Scope": scope, "X-My-Verisure-Review": "request" }, cache: "no-store", redirect: "error" }]]);
  assert.deepEqual(reader.state.rows, { state: "mixed", readers: [
    { alias: "<Reader A>", enabled: true }, { alias: null, enabled: false },
  ], omitted: 0, receivedAt: 1000, review: null, changed: null });
  time = 300000;
  reader.reconcile(selected);
  assert.equal(reader.state, null);
});

test("receive empty, fully known and incomplete results without treating unknown as false", async () => {
  for (const [state, entries, omitted] of [
    ["empty", [], 0], ["enabled", rows(true, true), 0], ["disabled", rows(false, false), 0],
    ["unknown", rows(null, false), 0], ["unknown", rows(true, true), 1],
  ]) {
    const reader = new ReaderQuickLockingRead(async () => ({ ok: true, json: async () => reply(state, entries, omitted) }), () => {}, () => 0);
    await reader.read(fixture());
    assert.equal(reader.state.rows.state, state);
    assert.deepEqual(reader.state.rows.readers.map(row => row.enabled), entries.map(row => row.enabled));
  }
});

test("reject malformed receipts, mismatched summaries and foreign or repeated records", async () => {
  const sample = reply("mixed", rows(true, false));
  for (const invalid of [
    { ...sample, reading: null }, reply("mixed", null), reply("mixed", rows(true, false), 1.5),
    reply("mixed", rows(true, false), -1), reply("mixed", rows(true, false), 65),
    reply("mixed", rows(true, false), 0, Infinity), reply("mixed", rows(true, false), 0, 0),
    reply("mixed", rows(true, false), 0, 253402300800),
    reply("empty", rows(true, false)), reply("empty", [], 1), reply("mixed", []),
    reply("mixed", [null, rows(true, false)[1]]),
    reply("mixed", [{ reference: "foreign", enabled: true }, rows(true, false)[1]]),
    reply("mixed", [rows(true, false)[0], rows(true, false)[0]]),
    reply("mixed", rows(true, "false")), reply("enabled", rows(true, false)), { ...sample, review: 10 },
    { ...sample, review: "bad" }, { ...sample, changed: true },
    reply("unknown", rows(null, true), 0, 1000, token),
  ]) {
    const reader = new ReaderQuickLockingRead(async () => ({ ok: true, json: async () => invalid }), () => {}, () => 0);
    await reader.read(fixture());
    assert.equal(reader.state.error, "quick_locking_unavailable");
    assert.equal(reader.state.rows, null);
  }
});

const ok = value => ({ ok: true, json: async () => value });

test("choose and discard within the review, then save an explicit installation-wide change", async () => {
  const selected = fixture(), sent = [];
  const reader = new ReaderQuickLockingRead(async (path, request) => {
    sent.push([path, request]);
    return request.method === "POST" ? ok(reply("mixed", rows(true, false), 0, 1000, token))
      : ok(reply("disabled", rows(false, false), 0, 1001, null, true));
  }, () => {}, () => 0);
  reader.choose(selected, token, false);
  await reader.save(selected, token);
  await reader.read(selected);
  reader.choose(selected, "foreign", true);
  assert.equal(reader.state.draft, undefined);
  reader.choose(selected, token, "off");
  assert.equal(reader.state.draft, undefined);
  reader.choose(selected, token, true);
  assert.equal(reader.state.draft, true);
  reader.choose(selected, token, null);
  assert.equal(reader.state.draft, undefined);
  reader.choose(selected, token, false);
  await reader.save(selected, "foreign");
  await reader.save({ ...selected, devices: [] }, token);
  assert.equal(sent.length, 1);
  await reader.save(selected, token);
  assert.deepEqual(sent[1], ["/api/my_verisure/reader_quick_locking/one", { method: "PUT", body: '{"enabled":false}',
    headers: { "X-My-Verisure-Scope": scope, "X-My-Verisure-Review": token, "Content-Type": "application/json" },
    cache: "no-store", redirect: "error" }]);
  assert.equal(reader.state.rows.changed, true);
  assert.equal(reader.state.rows.review, null);
  assert.equal(reader.state.rows.state, "disabled");
  await reader.save(selected, token);
  assert.equal(sent.length, 2);
});

test("same-value and expired reviews never issue a mutation", async () => {
  let time = 0, requests = 0;
  const selected = fixture();
  const reader = new ReaderQuickLockingRead(async () => {
    requests++;
    return ok(reply("enabled", rows(true, true), 0, 1000, token));
  }, () => {}, () => time);
  await reader.read(selected);
  reader.choose(selected, token, true);
  assert.equal(reader.state.draft, undefined);
  await reader.save(selected, token);
  reader.choose(selected, token, false);
  time = 300000;
  await reader.save(selected, token);
  assert.equal(requests, 1);
  assert.equal(reader.state, null);
});

test("enabling requires a readback for every reviewed reader", async () => {
  const selected = fixture();
  const reader = new ReaderQuickLockingRead(async (_, request) => request.method === "POST"
    ? ok(reply("mixed", rows(true, false), 0, 1000, token))
    : ok(reply("enabled", rows(true, true), 0, 1001, null, true)), () => {}, () => 0);
  await reader.read(selected);
  reader.choose(selected, token, true);
  await reader.save(selected, token);
  assert.equal(reader.state.rows.state, "enabled");
  assert.equal(reader.state.rows.changed, true);
});

test("a failed or unconfirmed write consumes the displayed review and never retries", async () => {
  for (const [result, error] of [
    [{ ok: false, status: 412 }, "quick_locking_unconfirmed"],
    [{ ok: false, status: 428 }, "quick_locking_verify_result"],
    [ok(reply("disabled", rows(false, false), 0, 1001, null, null)), "quick_locking_unavailable"],
    [ok(reply("disabled", rows(false, false), 0, 1001, token, true)), "quick_locking_unavailable"],
    [ok(reply("enabled", rows(true, true), 0, 1001, null, true)), "quick_locking_unavailable"],
  ]) {
    let requests = 0;
    const selected = fixture();
    const reader = new ReaderQuickLockingRead(async (_, request) => {
      requests++;
      return request.method === "POST" ? ok(reply("mixed", rows(true, false), 0, 1000, token)) : result;
    }, () => {}, () => 0);
    await reader.read(selected);
    reader.choose(selected, token, false);
    await reader.save(selected, token);
    assert.equal(reader.state.error, error);
    assert.equal(reader.state.rows, null);
    await reader.save(selected, token);
    assert.equal(requests, 2);
  }
});

test("verification and pause clear the result and switching scope drops late content", async () => {
  for (const [status, error] of [[409, "verification"], [503, "paused"], [404, "unavailable"]]) {
    const reader = new ReaderQuickLockingRead(async () => ({ ok: false, status }), () => {}, () => 0);
    await reader.read(fixture());
    assert.equal(reader.state.error, "quick_locking_" + error);
    assert.equal(reader.state.rows, null);
  }
  let finish;
  const reader = new ReaderQuickLockingRead(() => new Promise(resolve => { finish = resolve; }), () => {}, () => 0);
  const pending = reader.read(fixture());
  reader.reconcile({ ...fixture(), reader_quick_locking_scope: "2".repeat(64) });
  finish({ ok: true, json: async () => reply("mixed", rows(true, false)) });
  await pending;
  assert.equal(reader.state, null);
});
