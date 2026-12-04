import assert from "node:assert/strict";
import { test } from "node:test";
import { SmartLockStatusRead, smartLockStatusScope } from "./smart-lock-status.js";

const scope = "a".repeat(64);
const selected = { entry_id: "synthetic", reason: null, smart_lock_status_scope: scope };
const lock = { alias: "<b>Front</b>", state: "locked", reported_at: "2026-12-03T22:34:50.123+00:00" };
const result = { entry_id: selected.entry_id, scope, locks: [lock, { alias: null, state: "unknown", reported_at: null }] };
const ok = value => ({ status: 200, ok: true, json: async () => value });

test("one explicit read preserves the reported state and expires the result", async () => {
  const calls = [];
  let now = 0;
  const read = new SmartLockStatusRead(async (...args) => { calls.push(args); return ok(result); }, () => {}, () => now);
  assert.equal(smartLockStatusScope(selected), scope);
  assert.equal(smartLockStatusScope({ ...selected, reason: "inventory_unavailable" }), null);
  assert.equal(smartLockStatusScope(), null);
  await read.read({ ...selected, reason: "inventory_unavailable" });
  assert.deepEqual(calls, []);
  await read.read(selected);
  assert.deepEqual(calls, [["/api/my_verisure/smart_lock_status/synthetic",
    { method: "POST", headers: { "X-My-Verisure-Scope": scope }, cache: "no-store", redirect: "error" }]]);
  assert.deepEqual(read.state.rows.locks, result.locks);
  assert.notEqual(read.state.rows.locks[0], lock);
  now = 300000;
  read.reconcile(selected);
  assert.equal(read.state, null);
});

test("the panel rejects identities, unknown enum values and malformed observation times", async () => {
  const invalidRows = [null, [], Array(65).fill(lock), [null], [{ ...lock, deviceId: "private" }],
    ...[1, " ", "x".repeat(129), "invalid\nname"].map(alias => [{ ...lock, alias }]),
    [{ ...lock, state: "open" }], ...[1, "2026-12-03", "2026-02-31T12:01:00.001+00:00"]
      .map(reported_at => [{ ...lock, reported_at }]),
  ];
  for (const locks of invalidRows) {
    const read = new SmartLockStatusRead(async () => ok({ ...result, locks }), () => {});
    await read.read(selected);
    assert.equal(read.state.error, "smart_lock_status_unavailable");
    assert.equal(read.state.rows, null);
  }
});

test("a failed or revoked read clears previous data without retry", async () => {
  for (const [status, error] of [[409, "verification"], [503, "paused"], [404, "unavailable"]]) {
    let calls = 0;
    const read = new SmartLockStatusRead(async () => ++calls === 1 ? ok(result) : new Response(null, { status }), () => {});
    await read.read(selected);
    await read.read(selected);
    assert.equal(calls, 2);
    assert.equal(read.state.rows, null);
    assert.equal(read.state.error, `smart_lock_status_${error}`);
  }
  let resolve;
  const read = new SmartLockStatusRead(() => new Promise(done => { resolve = done; }), () => {});
  const pending = read.read(selected);
  read.reconcile({ ...selected, smart_lock_status_scope: null });
  resolve(ok(result));
  await pending;
  assert.equal(read.state, null);
});
