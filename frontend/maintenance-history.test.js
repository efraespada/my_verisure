import assert from "node:assert/strict";
import { test } from "node:test";
import { MaintenanceHistoryRead, maintenanceHistoryScope } from "./maintenance-history.js";

const scope = "a".repeat(64);
const selected = { entry_id: "fixture", reason: null, maintenance_history_scope: scope };
const visit = { number: 2, date: "02/12/2026", description: "<b>Fixture</b>", technician: "A. Example" };
const result = { entry_id: "fixture", scope, visits: [visit, { ...visit, number: null, technician: null }], omitted: 1 };
const response = body => ({ ok: true, json: async () => body });

test("one explicit read keeps private visit text until expiry", async () => {
  const calls = [];
  let now = 0;
  const model = new MaintenanceHistoryRead(async (...args) => { calls.push(args); return response(result); }, () => {}, () => now);
  assert.equal(maintenanceHistoryScope(selected), scope);
  assert.equal(maintenanceHistoryScope({ ...selected, reason: "inventory_unavailable" }), scope);
  assert.equal(maintenanceHistoryScope({ ...selected, reason: "disabled" }), null);
  assert.equal(maintenanceHistoryScope(), null);
  assert.equal(calls.length, 0);
  await model.read(selected);
  assert.deepEqual(calls, [["/api/my_verisure/maintenance_history/fixture", {
    method: "POST", headers: { "X-My-Verisure-Scope": scope }, cache: "no-store", redirect: "error",
  }]]);
  assert.deepEqual(model.state.rows, { visits: result.visits, omitted: 1 });
  now = 300000;
  model.reconcile(selected);
  assert.equal(model.state, null);
});

test("empty, malformed and partial histories stay distinct", async () => {
  const empty = new MaintenanceHistoryRead(async () => response({ ...result, visits: [], omitted: 0 }), () => {});
  await empty.read(selected);
  assert.deepEqual(empty.state.rows, { visits: [], omitted: 0 });
  for (const visits of [
    null, Array(256).fill(visit), [{ ...visit, contact: "extra" }],
    [{ number: null, date: null, description: null, technician: null }],
    ...["2", -1, 2147483648].map(number => [{ ...visit, number }]),
    ...[1, " ", "a".repeat(41), "a\tb"].map(date => [{ ...visit, date }]),
    [{ ...visit, description: "x".repeat(1001) }], [{ ...visit, technician: "x".repeat(129) }],
  ]) {
    const model = new MaintenanceHistoryRead(async () => response({ ...result, visits }), () => {});
    await model.read(selected);
    assert.equal(model.state.rows, null);
    assert.equal(model.state.error, "maintenance_history_unavailable");
  }
});

test("challenge, pause, scope loss and late results clear private observations", async () => {
  for (const [status, error] of [[409, "verification"], [503, "paused"], [404, "unavailable"]]) {
    const model = new MaintenanceHistoryRead(async () => new Response(null, { status }), () => {});
    await model.read(selected);
    assert.equal(model.state.rows, null);
    assert.equal(model.state.error, `maintenance_history_${error}`);
  }
  let resolve;
  const model = new MaintenanceHistoryRead(() => new Promise(done => { resolve = done; }), () => {});
  const attempt = model.read(selected);
  model.reconcile({ ...selected, maintenance_history_scope: null });
  resolve(response(result));
  await attempt;
  assert.equal(model.state, null);
});
