import assert from "node:assert/strict";
import { test } from "node:test";
import { WifiSignalRead, wifiSignalScope } from "./wifi-signal.js";

const scope = "d".repeat(64);
const entry = { entry_id: "fixture", wifi_signal_scope: scope };
const reading = { state: "measured", level: 2 };
const reply = { entry_id: "fixture", scope, reading, received_at: 1700000000 };

test("the installation diagnostic requests one scoped result and expires locally", async () => {
  const calls = [];
  let now = 0;
  const model = new WifiSignalRead(async (...args) => { calls.push(args); return Response.json(reply); }, () => {}, () => now);
  assert.equal(wifiSignalScope(entry), scope);
  assert.equal(wifiSignalScope(), null);
  await model.read({ ...entry, wifi_signal_scope: null });
  assert.equal(calls.length, 0);
  await model.read(entry);
  assert.deepEqual(calls, [["/api/my_verisure/wifi_signal/fixture", {
    method: "POST", cache: "no-store", redirect: "error", headers: { "X-My-Verisure-Scope": scope },
  }]]);
  assert.deepEqual(model.state.rows, { state: "measured", level: 2, receivedAt: reply.received_at });
  now += 300000;
  model.reconcile(entry);
  assert.equal(model.state, null);
});

test("unreported and disconnected results remain distinct from four measured levels", async () => {
  const states = [{ state: "disconnected", level: null }, { state: "unknown", level: null },
    ...[1, 2, 3, 4].map(level => ({ state: "measured", level }))];
  for (const observed of states) {
    const model = new WifiSignalRead(async () => Response.json({ ...reply, reading: observed }), () => {});
    await model.read(entry);
    assert.deepEqual(model.state.rows, { ...observed, receivedAt: reply.received_at });
  }
});

test("the view admits only owned, bounded results with the supported meaning", async () => {
  for (const malformed of [
    { entry_id: "other" }, { scope: "other" }, { received_at: 0 }, { received_at: "1700000000" },
    { reading: null }, { reading: { ...reading, dbm: -70 } }, { reading: { ...reading, level: "2" } },
    { reading: { ...reading, level: 0 } }, { reading: { ...reading, level: 5 } },
    { reading: { state: "disconnected", level: 0 } }, { reading: { state: "unfamiliar", level: null } },
  ]) {
    const model = new WifiSignalRead(async () => Response.json({ ...reply, ...malformed }), () => {});
    await model.read(entry);
    assert.equal(model.state.rows, null);
    assert.equal(model.state.error, "wifi_signal_unavailable");
  }
});

test("intervention and pauses make no automatic attempt and scope changes clear pending results", async () => {
  for (const [status, message] of [
    [409, "verification"], [428, "verify_result"], [503, "paused"], [404, "unavailable"],
  ]) {
    let packets = 0;
    const model = new WifiSignalRead(async () => { packets++; return new Response(null, { status }); }, () => {});
    await model.read(entry);
    assert.equal(model.state.error, "wifi_signal_" + message);
    assert.equal(packets, 1);
  }
  let release;
  const model = new WifiSignalRead(async () => new Promise(resolve => { release = resolve; }), () => {});
  const measurement = model.read(entry);
  model.reconcile({ ...entry, wifi_signal_scope: null });
  release(Response.json(reply));
  await measurement;
  assert.equal(model.state, null);
});
