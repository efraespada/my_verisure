import test from "node:test";
import assert from "node:assert/strict";
import { SmartLockSettingsRead, smartLockSettingsDevices, smartLockSettingsScope } from "./smart-lock-settings.js";

const scope = "e".repeat(64), reference = "physical_" + "f".repeat(64);
const device = { family: "DR", active: true, reference, alias: "Synthetic front door" };
const entry = { entry_id: "synthetic-entry", reason: null, devices: [device],
  smart_lock_settings_scope: scope, smart_lock_settings_devices: [reference] };
const settings = { hold_back_latch_time: 0, autolock: { active: false, timeout_seconds: 1800 } };
const packet = { entry_id: entry.entry_id, scope, reference, received_at: 1700000000, settings };

test("exact device-bound uncached read preserves zero and false", async () => {
  const calls = [];
  const model = new SmartLockSettingsRead(async (...args) => { calls.push(args); return Response.json(packet); }, () => {}, () => 0);
  assert.equal(smartLockSettingsScope(entry), scope);
  assert.deepEqual(smartLockSettingsDevices(entry), [device]);
  await model.readLock(entry, reference);
  assert.deepEqual(model.state.rows, { reference, latch: 0, active: false, timeout: 1800, receivedAt: 1700000000 });
  assert.deepEqual(calls, [["/api/my_verisure/smart_lock_settings/synthetic-entry", {
    method: "POST", cache: "no-store", redirect: "error", headers: {
      "X-My-Verisure-Scope": scope, "X-My-Verisure-Device": reference.slice(9),
    },
  }]]);
});

test("unknown and stale results never fall back to another door", async () => {
  let now = 0;
  const responses = [
    Response.json({ ...packet, settings: { hold_back_latch_time: null, autolock: { active: null, timeout_seconds: null } } }),
    new Response(null, { status: 409 }), new Response(null, { status: 503 }),
  ];
  const model = new SmartLockSettingsRead(async () => responses.shift(), () => {}, () => now);
  await model.readLock(entry, reference);
  assert.equal(model.state.rows.latch, null);
  assert.equal(model.state.rows.active, null);
  assert.equal(model.state.rows.timeout, null);
  now = 300000;
  model.reconcile(entry);
  assert.equal(model.state, null);
  for (const error of ["smart_lock_status_verification", "smart_lock_status_paused"]) {
    await model.readLock(entry, reference);
    assert.equal(model.state.error, error);
    assert.equal(model.state.rows, null);
  }
  let release;
  const pending = new SmartLockSettingsRead(() => new Promise(resolve => { release = resolve; }), () => {}, () => 0);
  const work = pending.readLock(entry, reference);
  pending.reconcile({ ...entry, smart_lock_settings_scope: "a".repeat(64) });
  release(Response.json(packet));
  await work;
  assert.equal(pending.state, null);
});

test("reject unauthorized, unregistered or malformed device candidates", async () => {
  const model = new SmartLockSettingsRead(() => assert.fail("unexpected request"), () => {}, () => 0);
  for (const invalid of [undefined, { ...entry, reason: "management_disabled" }, { ...entry, smart_lock_settings_devices: null },
    { ...entry, smart_lock_settings_devices: Array(65).fill(reference) }, { ...entry, devices: null },
    { ...entry, devices: [null, { ...device, family: "VK" }, { ...device, active: false },
      { ...device, reference: 1 }, { ...device, reference: "invalid" }, { ...device, reference: "physical_" + "0".repeat(64) }] }]) {
    assert.deepEqual(smartLockSettingsDevices(invalid), []);
    await model.readLock(invalid, reference);
  }
  await model.readLock(entry, "physical_" + "0".repeat(64));
  assert.equal(model.state, null);
});

test("reject foreign, unbounded and inconsistent observations", async () => {
  const invalid = [
    { reference: "physical_" + "0".repeat(64) }, { received_at: null }, { received_at: 0 }, { received_at: 253402300800 },
    { settings: {} }, { settings: { ...settings, autolock: {} } },
    ...["0", -1, 16].map(latch => ({ settings: { ...settings, hold_back_latch_time: latch } })),
    ...[{ active: 0, timeout_seconds: null }, { active: true, timeout_seconds: "30" }].map(autolock =>
      ({ settings: { ...settings, autolock } })),
  ];
  for (const update of invalid) {
    const model = new SmartLockSettingsRead(async () => Response.json({ ...packet, ...update }), () => {}, () => 0);
    await model.readLock(entry, reference);
    assert.equal(model.state.error, "smart_lock_settings_unavailable");
    assert.equal(model.state.rows, null);
  }
});
