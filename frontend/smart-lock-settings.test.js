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

const editable = { ...entry, smart_lock_assistant_edit: true };
const review = "c".repeat(32);
const reviewed = { ...packet, review, changed: null, autolock_editable: false };
const saved = { ...packet, settings: { ...settings, hold_back_latch_time: 10 }, review: null, changed: true };

test("the selected review waits for a deliberate save and then uses the independent result", async () => {
  const calls = [];
  const model = new SmartLockSettingsRead(async (...args) => {
    calls.push(args);
    return Response.json(calls.length === 1 ? reviewed : saved);
  }, () => {}, () => 0);
  model.chooseAssistant(10);
  model.cancelChange();
  await model.saveSettings(editable, reference);
  assert.equal(calls.length, 0);
  await model.readLock(editable, reference);
  assert.equal(calls[0][1].headers["X-My-Verisure-Review"], "settings");
  model.chooseAssistant(7);
  await model.saveSettings(editable, reference);
  assert.equal(calls.length, 1);
  model.chooseAssistant(10);
  await model.saveSettings(entry, reference);
  await model.saveSettings(editable, "physical_" + "0".repeat(64));
  await model.saveSettings({ ...editable, devices: [] }, reference);
  assert.equal(calls.length, 1);
  model.cancelChange();
  assert.equal(model.state.draft, undefined);
  model.chooseAssistant(10);
  assert.equal(calls.length, 1);
  await model.saveSettings(editable, reference);
  assert.equal(calls.length, 2);
  assert.deepEqual(calls[1][1], {
    method: "PUT", cache: "no-store", redirect: "error", body: '{"seconds":10}',
    headers: { "Content-Type": "application/json", "X-My-Verisure-Scope": scope,
      "X-My-Verisure-Device": reference.slice(9), "X-My-Verisure-Review": review },
  });
  assert.deepEqual(model.state.rows, { reference, latch: 10, active: false, timeout: 1800,
    receivedAt: 1700000000, review: null, changed: true, autolockChanged: false });
  await model.saveSettings(editable, reference);
  assert.equal(calls.length, 2);
});

test("enabling, disabling and changing the delay send one explicit field", async () => {
  for (const [field, value] of [["active", true], ["active", false], ["timeout_seconds", 30]]) {
    let packets = 0;
    const observed = { ...settings, autolock: { ...settings.autolock, [field]: value } };
    const model = new SmartLockSettingsRead(async (url, request) => {
      assert.equal(url, "/api/my_verisure/smart_lock_settings/synthetic-entry");
      if (++packets === 1) return Response.json({ ...reviewed, autolock_editable: true });
      assert.equal(request.method, "PUT");
      assert.deepEqual(JSON.parse(request.body), { [field]: value });
      return Response.json({ ...packet, settings: observed, review: null, changed: true });
    }, () => {}, () => 0);
    model.chooseAutolock(field, value);
    await model.readLock(editable, reference);
    model.state.pending = true;
    model.chooseAutolock(field, value);
    model.state.pending = false;
    for (const [invalid, bad] of [["seconds", 30], ["active", "true"], ["timeout_seconds", 31]]) model.chooseAutolock(invalid, bad);
    assert.equal(model.state.draft, undefined);
    model.chooseAutolock(field, value);
    assert.equal(packets, 1);
    await model.saveSettings(editable, reference);
    assert.equal(packets, 2);
    assert.equal(model.state.rows.autolockChanged, true);
    assert.equal(model.state.rows.changed, true);
  }
});

test("an automatic closing review requires known activity and a valid delay", async () => {
  const unavailable = new SmartLockSettingsRead(async () => Response.json(reviewed), () => {}, () => 0);
  await unavailable.readLock(editable, reference);
  unavailable.chooseAutolock("active", true);
  assert.equal(unavailable.state.draft, undefined);
  unavailable.state.draft = { active: true };
  await unavailable.saveSettings(editable, reference);
  assert.equal(unavailable.state.rows.autolockEditable, false);

  for (const result of [{ ...reviewed, autolock_editable: "yes" }, { ...reviewed, autolock_editable: true, review: null },
    { ...reviewed, autolock_editable: true, settings: { ...settings, autolock: { active: null, timeout_seconds: 30 } } },
    { ...reviewed, autolock_editable: true, settings: { ...settings, autolock: { active: true, timeout_seconds: null } } }]) {
    const model = new SmartLockSettingsRead(async () => Response.json(result), () => {}, () => 0);
    await model.readLock(editable, reference);
    assert.equal(model.state.error, "smart_lock_settings_unavailable");
  }
  for (const [field, value] of [["active", true], ["timeout_seconds", 30]]) {
    let packets = 0;
    const model = new SmartLockSettingsRead(async () => Response.json(++packets === 1
      ? { ...reviewed, autolock_editable: true } : { ...packet, review: null, changed: true }), () => {}, () => 0);
    await model.readLock(editable, reference);
    model.chooseAutolock(field, value);
    await model.saveSettings(editable, reference);
    assert.equal(model.state.error, "smart_lock_settings_unavailable");
  }
});

test("malformed reviews and unsupported current values never open the editor", async () => {
  const unavailable = new SmartLockSettingsRead(async () => Response.json({
    ...reviewed, review: null, settings: { ...settings, hold_back_latch_time: 4 },
  }), () => {}, () => 0);
  await unavailable.readLock(editable, reference);
  unavailable.chooseAssistant(10);
  assert.equal(unavailable.state.draft, undefined);
  for (const bad of [{ changed: false }, { review: 1 }, { review: "wrong" },
    { settings: { ...settings, hold_back_latch_time: 4 } }]) {
    const model = new SmartLockSettingsRead(async () => Response.json({ ...reviewed, ...bad }), () => {}, () => 0);
    await model.readLock(editable, reference);
    assert.equal(model.state.error, "smart_lock_settings_unavailable");
  }
});

test("save distinguishes intervention, uncertain results and foreign confirmations", async () => {
  for (const [result, error] of [
    [new Response(null, { status: 412 }), "smart_lock_assistant_unconfirmed"],
    [new Response(null, { status: 428 }), "smart_lock_assistant_accepted_verification"],
    [Response.json({ ...saved, review }), "smart_lock_settings_unavailable"],
    [Response.json({ ...saved, changed: null }), "smart_lock_settings_unavailable"],
    [Response.json({ ...saved, settings }), "smart_lock_settings_unavailable"],
  ]) {
    let packets = 0;
    const model = new SmartLockSettingsRead(async () => ++packets === 1 ? Response.json(reviewed) : result, () => {}, () => 0);
    await model.readLock(editable, reference);
    model.chooseAssistant(10);
    await model.saveSettings(editable, reference);
    assert.equal(model.state.error, error);
    assert.equal(model.state.rows, null);
    assert.equal(packets, 2);
  }
});
