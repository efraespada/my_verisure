import test from "node:test";
import assert from "node:assert/strict";
import { SensorSuspensionsRead, sensorSuspensionDevices, sensorSuspensionsScope } from "./sensor-suspensions.js";

const scope = "e".repeat(64), reference = "physical_" + "f".repeat(64);
const device = { family: "MG", active: false, reference, alias: "Synthetic detector" };
const entry = { entry_id: "synthetic-entry", reason: null, devices: [device],
  sensor_suspensions_scope: scope, sensor_suspensions_devices: [reference] };
const schedule = { reference, date: "2026-03-29", time: "02:08:23" };
const packet = { entry_id: entry.entry_id, scope, reference, received_at: 1700000000,
  reading: { state: "suspended", schedules: [schedule], omitted: 0 } };

test("exact private requests distinguish selected state from an aggregate schedule", async () => {
  const calls = [];
  const aggregate = { ...packet, reference: null, reading: { state: null, omitted: 0,
    schedules: [schedule, { reference: null, date: null, time: null }] } };
  const model = new SensorSuspensionsRead(async (...args) => {
    calls.push(args);
    return Response.json(calls.length === 1 ? packet : aggregate);
  }, () => {}, () => 0);
  assert.equal(sensorSuspensionsScope(entry), scope);
  assert.equal(sensorSuspensionsScope({ ...entry, reason: "inventory_unavailable" }), scope);
  assert.deepEqual(sensorSuspensionDevices(entry), [device]);
  await model.readSelection(entry, reference);
  assert.deepEqual(model.state.rows, { reference, state: "suspended", schedules: [schedule],
    omitted: 0, receivedAt: 1700000000 });
  await model.readSelection(entry, null);
  assert.deepEqual(model.state.rows, { reference: null, ...aggregate.reading, receivedAt: 1700000000 });
  const path = "/api/my_verisure/sensor_suspensions/synthetic-entry";
  const init = { method: "POST", cache: "no-store", redirect: "error", headers: { "X-My-Verisure-Scope": scope } };
  assert.deepEqual(calls, [[path, { ...init, headers: { ...init.headers, "X-My-Verisure-Device": reference.slice(9) } }],
    [path, init]]);
});

test("admission preserves aggregate access while denying unknown targets", async () => {
  const model = new SensorSuspensionsRead(() => assert.fail("unexpected request"), () => {}, () => 0);
  for (const invalid of [undefined, { ...entry, reason: "management_disabled" }, { ...entry, sensor_suspensions_scope: "x" }]) {
    assert.equal(sensorSuspensionsScope(invalid), null);
    await model.readSelection(invalid, null);
  }
  for (const invalid of [undefined, { ...entry, sensor_suspensions_devices: null },
    { ...entry, sensor_suspensions_devices: Array(129).fill(reference) }, { ...entry, devices: null },
    { ...entry, devices: [null, { reference: "invalid" }, { reference: "physical_" + "a".repeat(64) }] }]) {
    assert.deepEqual(sensorSuspensionDevices(invalid), []);
    await model.readSelection(invalid, reference);
  }
  await model.readSelection(entry, "physical_" + "a".repeat(64));
  assert.equal(model.state, null);
});

test("do not display foreign zones, malformed dates or inconsistent active flags", async () => {
  const malformed = [
    { reference: null }, { received_at: null }, { received_at: 0 }, { received_at: 253402300800 },
    ...[null, { state: "active", schedules: [schedule], omitted: 1 }, { state: "suspended", schedules: [], omitted: 0 },
      { state: "missing", schedules: [], omitted: 0 }, { state: "unknown", schedules: [], omitted: -1 },
      { state: "unknown", schedules: [], omitted: 0.1 }, { state: "unknown", schedules: null, omitted: 0 },
      { state: "unknown", schedules: [schedule], omitted: 128 },
      ...[{}, { ...schedule, reference: null }, { ...schedule, date: 3 }, { ...schedule, date: "2026-02-29" },
        { ...schedule, time: 23 }, { ...schedule, time: "24:00" }].map(row => ({ ...packet.reading, schedules: [row] })),
    ].map(reading => ({ reading })),
  ];
  for (const update of malformed) {
    const model = new SensorSuspensionsRead(async () => Response.json({ ...packet, ...update }), () => {}, () => 0);
    await model.readSelection(entry, reference);
    assert.equal(model.state.error, "sensor_suspensions_unavailable");
  }
  for (const reading of [{ state: "active", schedules: [], omitted: 0 },
    { state: null, schedules: [{ ...schedule, reference: "other" }], omitted: 0 }]) {
    const model = new SensorSuspensionsRead(async () => Response.json({ ...packet, reference: null, reading }), () => {}, () => 0);
    await model.readSelection(entry, null);
    assert.equal(model.state.error, "sensor_suspensions_unavailable");
  }
});

test("omitted rows remain separate, verification stops and expiration clears", async () => {
  let now = 0;
  const responses = [
    Response.json({ ...packet, reading: { state: "unknown", schedules: [], omitted: 1 } }),
    new Response(null, { status: 409 }), new Response(null, { status: 503 }),
  ];
  const model = new SensorSuspensionsRead(async () => responses.shift(), () => {}, () => now);
  await model.readSelection(entry, reference);
  assert.equal(model.state.rows.omitted, 1);
  now = 300000;
  model.reconcile(entry);
  assert.equal(model.state, null);
  for (const error of ["smart_lock_status_verification", "smart_lock_status_paused"]) {
    await model.readSelection(entry, reference);
    assert.equal(model.state.error, error);
    assert.equal(model.state.rows, null);
  }
});
