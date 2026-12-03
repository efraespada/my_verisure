import assert from "node:assert/strict";
import { test } from "node:test";
import { IncidentHistory, incidentHistoryScope } from "./incident-history.js";

const scope = "b".repeat(64);
const entry = { entry_id: "fixture", reason: null, incident_history_scope: scope };
const reply = { entry_id: "fixture", scope, incidents: [{ date: 1790000000, open: false }, { date: null, open: null }], omitted: 1 };
const ok = result => ({ status: 200, ok: true, json: async () => result });

test("the roster is requested once for the exact entry and has a volatile lifetime", async () => {
  let now = 0, calls = 0;
  const model = new IncidentHistory(async (path, request) => {
    calls++;
    assert.equal(path, "/api/my_verisure/incident_history/fixture");
    assert.deepEqual(request, { method: "POST", headers: { "X-My-Verisure-Scope": scope }, cache: "no-store", redirect: "error" });
    return ok(reply);
  }, () => {}, () => now);
  assert.equal(incidentHistoryScope(entry), scope);
  assert.equal(incidentHistoryScope({ ...entry, reason: "inventory_unavailable" }), scope);
  await model.read({ ...entry, incident_history_scope: null });
  assert.equal(calls, 0);
  await model.read(entry);
  assert.deepEqual(model.state.rows, { incidents: reply.incidents, omitted: 1 });
  assert.notEqual(model.state.rows.incidents[0], reply.incidents[0]);
  now += 300000;
  model.reconcile(entry);
  assert.equal(model.state, null);
  assert.equal(calls, 1);
});

test("unknown values display explicitly and no arbitrary fields can enter the roster", async () => {
  for (const incidents of [null, Array(256).fill(reply.incidents[0]), [null], [{ date: 1, open: false, number: "private" }],
    [{ date: "1790000000", open: true }], [{ date: 0, open: true }], [{ date: 253402300800, open: true }],
    [{ date: 1790000000, open: "false" }]]) {
    const model = new IncidentHistory(async () => ok({ ...reply, incidents }), () => {});
    await model.read(entry);
    assert.equal(model.state.rows, null);
    assert.equal(model.state.error, "incidents_unavailable");
  }
});

test("a challenge and provider pause are explicit terminal results without replay", async () => {
  for (const [status, error] of [[409, "incidents_intervention"], [503, "incidents_paused"]]) {
    let calls = 0;
    const model = new IncidentHistory(async () => {
      calls++;
      return new Response(null, { status });
    }, () => {});
    await model.read(entry);
    assert.equal(calls, 1);
    assert.equal(model.state.rows, null);
    assert.equal(model.state.error, error);
  }
});
