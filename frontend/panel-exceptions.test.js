import test from "node:test";
import assert from "node:assert/strict";
import { PanelExceptionsRead, panelExceptionsScope } from "./panel-exceptions.js";

const scope = "e".repeat(64);
const entry = { entry_id: "synthetic-entry", reason: null, panel_exceptions_scope: scope };
const alert = { kind: "low_battery", alias: "Synthetic alert", device_type: "MG" };
const reading = { state: "reported", alerts: [alert], incomplete: true, observed_at: 1000, expires_at: 1660 };
const response = value => Response.json({ entry_id: entry.entry_id, scope, reading: value });

test("admission and the existing poll's local no-store response", async () => {
  const calls = [];
  const model = new PanelExceptionsRead(async (...args) => { calls.push(args); return response(reading); },
    () => {}, () => 0, () => 1000);
  assert.equal(panelExceptionsScope(entry), scope);
  assert.equal(panelExceptionsScope({ ...entry, reason: "inventory_unavailable" }), scope);
  for (const invalid of [undefined, { ...entry, reason: "management_disabled" }, { ...entry, panel_exceptions_scope: "invalid" }]) {
    assert.equal(panelExceptionsScope(invalid), null);
    await model.read(invalid);
  }
  assert.equal(model.reading(), null);
  await model.read(entry);
  assert.deepEqual(model.reading(), reading);
  assert.deepEqual(calls, [["/api/my_verisure/panel_exceptions/synthetic-entry", {
    method: "POST", headers: { "X-My-Verisure-Scope": scope }, cache: "no-store", redirect: "error",
  }]]);
});

test("stale and unknown have no rows and expiry drops already opened private values", async () => {
  let wall = 1000;
  for (const result of [{ state: "stale" }, { state: "unknown" }, { ...reading, incomplete: false, alerts: [] },
    { ...reading, alerts: [{ kind: "unknown", alias: null, device_type: null }] }]) {
    const model = new PanelExceptionsRead(async () => response(result), () => {}, () => 0, () => wall);
    await model.read(entry);
    assert.deepEqual(model.reading(), result);
  }
  let updates = 0;
  const model = new PanelExceptionsRead(async () => response(reading), () => updates++, () => 0, () => wall);
  await model.read(entry);
  model.reconcile(entry);
  assert.equal(updates, 2);
  wall = 1660;
  assert.deepEqual(model.reading(), { state: "stale" });
  model.reconcile(entry);
  assert.equal(updates, 3);
  assert.deepEqual(model.state.rows, { state: "stale" });
  wall = 999;
  await model.read(entry);
  assert.deepEqual(model.state.rows, { state: "stale" });
  model.reconcile({ ...entry, panel_exceptions_scope: "d".repeat(64) });
  assert.equal(model.reading(), null);
});

test("reject malformed alert, age, or receipt data", async () => {
  for (const invalid of [null, { state: "new" }, { state: "unknown", alerts: [] },
    { ...reading, state: "unknown" }, { ...reading, alerts: null }, { ...reading, alerts: Array(129).fill(alert) },
    { ...reading, incomplete: 1 }, { ...reading, observed_at: null }, { ...reading, observed_at: -1 },
    { ...reading, expires_at: null }, { ...reading, expires_at: 253402300800 }, { ...reading, expires_at: 1000 },
    ...[{}, { ...alert, kind: "empty" }, { ...alert, alias: 1 }, { ...alert, alias: " " },
      { ...alert, alias: "a".repeat(129) }, { ...alert, alias: "test\u202e" },
      { ...alert, device_type: 1 }, { ...alert, device_type: "unusable" }].map(row => ({ ...reading, alerts: [row] }))]) {
    const model = new PanelExceptionsRead(async () => response(invalid), () => {}, () => 0, () => 1000);
    await model.read(entry);
    assert.equal(model.state.error, "panel_exceptions_unavailable");
    assert.equal(model.reading(), null);
  }
});
