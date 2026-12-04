import assert from "node:assert/strict";
import { test } from "node:test";
import { ConectameStatusRead, conectameStatusScope } from "./conectame-status.js";

const scope = "a".repeat(64);
const selected = { entry_id: "synthetic", reason: null, conectame_status_scope: scope };
const result = { entry_id: selected.entry_id, scope, status: "pending", received_at: 1700000000 };

test("an explicit read returns the scoped service status and expires it", async () => {
  const calls = [];
  let now = 0;
  const reader = new ConectameStatusRead(async (...args) => { calls.push(args); return Response.json(result); }, () => {}, () => now);
  assert.equal(conectameStatusScope(selected), scope);
  assert.equal(conectameStatusScope({ ...selected, reason: "inventory_unavailable" }), scope);
  assert.equal(conectameStatusScope({ ...selected, reason: "stale" }), null);
  assert.equal(conectameStatusScope(), null);
  await reader.read({ ...selected, conectame_status_scope: null });
  assert.equal(calls.length, 0);
  await reader.read(selected);
  assert.deepEqual(calls, [["/api/my_verisure/conectame_status/synthetic",
    { method: "POST", headers: { "X-My-Verisure-Scope": scope }, cache: "no-store", redirect: "error" }]]);
  assert.deepEqual(reader.state.rows, { status: "pending", receivedAt: 1700000000 });
  now = 300000;
  reader.reconcile(selected);
  assert.equal(reader.state, null);
});

test("the panel accepts only a valid service state, time and minimal envelope", async () => {
  for (const status of ["enabled", "disabled", "unknown"]) {
    const reader = new ConectameStatusRead(async () => Response.json({ ...result, status }), () => {});
    await reader.read(selected);
    assert.equal(reader.state.rows.status, status);
  }
  for (const packet of [
    { ...result, status: "ENABLED" }, { ...result, deviceStatus: "ENABLED" },
    { ...result, received_at: "1700000000" }, { ...result, received_at: 0 },
    { ...result, received_at: 253402300800 }, { ...result, scope: "f".repeat(64) },
  ]) {
    const reader = new ConectameStatusRead(async () => Response.json(packet), () => {});
    await reader.read(selected);
    assert.equal(reader.state.error, "conectame_status_unavailable");
    assert.equal(reader.state.rows, null);
  }
});

test("challenges, pauses and scope loss drop the last result", async () => {
  for (const [status, error] of [[409, "verification"], [503, "paused"], [404, "unavailable"]]) {
    let packets = 0;
    const reader = new ConectameStatusRead(async () => ++packets === 1 ? Response.json(result) : new Response(null, { status }), () => {});
    await reader.read(selected);
    await reader.read(selected);
    assert.equal(packets, 2);
    assert.equal(reader.state.rows, null);
    assert.equal(reader.state.error, `conectame_status_${error}`);
  }
  let resolve;
  const reader = new ConectameStatusRead(() => new Promise(done => { resolve = done; }), () => {});
  const pending = reader.read(selected);
  reader.reconcile({ ...selected, conectame_status_scope: null });
  resolve(Response.json(result));
  await pending;
  assert.equal(reader.state, null);
});
