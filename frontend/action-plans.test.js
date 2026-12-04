import assert from "node:assert/strict";
import { test } from "node:test";
import { ActionPlans, actionPlanScope } from "./action-plans.js";

const scope = "a".repeat(64);
const selected = { entry_id: "synthetic", reason: null, action_plan_scope: scope };
const vacation = { enabled: false, start_date: "2027-03-27", end_date: "2027-03-31", start_time: "01:40:00", end_time: null };
const overview = { general_present: true, vacation_present: true, vacation };
const result = { entry_id: selected.entry_id, scope, overview };
const ok = value => ({ status: 200, ok: true, json: async () => value });

test("action plans use one explicit scoped read and keep civil values", async () => {
  const calls = [];
  let now = 0;
  const model = new ActionPlans(async (...args) => { calls.push(args); return ok(result); }, () => {}, () => now);
  assert.equal(actionPlanScope(selected), scope);
  for (const invalid of [undefined, { ...selected, reason: "permissions" }, { ...selected, entry_id: "../other" },
    { ...selected, action_plan_scope: null }]) {
    assert.equal(actionPlanScope(invalid), null);
    await model.read(invalid);
  }
  assert.equal(calls.length, 0);
  await model.read(selected);
  assert.deepEqual(calls, [["/api/my_verisure/action_plan_overview/synthetic",
    { method: "POST", headers: { "X-My-Verisure-Scope": scope }, cache: "no-store", redirect: "error" }]]);
  assert.deepEqual(model.state.rows, { overview });
  assert.notEqual(model.state.rows.overview.vacation, vacation);
  now = 300000;
  model.reconcile(selected);
  assert.equal(model.state, null);
});

test("present without details, missing, and unknown recorded settings remain distinct", async () => {
  for (const value of [
    { ...overview, vacation: null },
    { general_present: false, vacation_present: false, vacation: null },
    { ...overview, vacation: { ...vacation, enabled: null, start_date: null, start_time: null, end_time: "23:10" } },
  ]) {
    const model = new ActionPlans(async () => ok({ ...result, overview: value }), () => {});
    await model.read(selected);
    assert.deepEqual(model.state.rows, { overview: value });
  }
});

test("malformed settings and extra private or target data are rejected", async () => {
  const problems = [undefined, { ...overview, general_present: 1 }, { ...overview, vacation_present: "false" },
    { ...overview, vacation_present: false }, { ...overview, planId: 15 },
    ...[{ enabled: 0 }, { start_date: false }, { start_date: "2027-02-29" }, { end_date: 1 },
      { end_date: "03-31-2027" }, { start_time: false }, { start_time: "24:00" },
      { end_time: true }, { end_time: "22:15:60" }, { contacts: ["excluded"] },
    ].map(fields => ({ ...overview, vacation: { ...vacation, ...fields } }))];
  for (const value of problems) {
    const model = new ActionPlans(async () => ok({ ...result, overview: value }), () => {});
    await model.read(selected);
    assert.equal(model.state.rows, null);
    assert.equal(model.state.error, "action_plans_unavailable");
  }
});

test("late, duplicated and challenged reads do not disclose the previous overview", async () => {
  let resolve;
  let calls = 0;
  const model = new ActionPlans(() => { calls++; return new Promise(done => { resolve = done; }); }, () => {});
  const pending = model.read(selected);
  await model.read(selected);
  assert.equal(calls, 1);
  model.reconcile({ ...selected, entry_id: "other" });
  resolve(ok(result));
  await pending;
  assert.equal(model.state, null);
  for (const [status, error] of [[409, "intervention"], [503, "paused"], [404, "unavailable"]]) {
    const next = model.read(selected);
    resolve(new Response(null, { status }));
    await next;
    assert.equal(model.state.rows, null);
    assert.equal(model.state.error, `action_plans_${error}`);
  }
  assert.equal(calls, 4);
});
