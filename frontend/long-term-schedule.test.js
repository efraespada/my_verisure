import assert from "node:assert/strict";
import { test } from "node:test";
import { LongTermSchedule, longTermScheduleScope } from "./long-term-schedule.js";

const scope = "a".repeat(64);
const selected = { entry_id: "synthetic", reason: null, long_term_schedule_scope: scope };
const schedule = { start_date: "2027-03-27", end_date: "2027-03-31", start_time: "01:40",
  end_time: "22:15", interior: "ARM_NIGHT", exterior: "ARM_PERIMETER" };
const result = { entry_id: "synthetic", scope, schedule };
const ok = value => ({ status: 200, ok: true, json: async () => value });

test("one explicit private schedule read preserves provider wall-clock values", async () => {
  const calls = [];
  let now = 0;
  const model = new LongTermSchedule(async (...args) => { calls.push(args); return ok(result); }, () => {}, () => now);
  assert.equal(longTermScheduleScope(selected), scope);
  for (const invalid of [{ ...selected, reason: "permissions" }, { ...selected, entry_id: "../other" },
    { ...selected, long_term_schedule_scope: null }]) {
    assert.equal(longTermScheduleScope(invalid), null);
    await model.read(invalid);
  }
  assert.equal(calls.length, 0);
  await model.read(selected);
  assert.deepEqual(calls, [["/api/my_verisure/long_term_schedule/synthetic",
    { method: "POST", headers: { "X-My-Verisure-Scope": scope }, cache: "no-store", redirect: "error" }]]);
  assert.deepEqual(model.state.rows, { schedule });
  assert.notEqual(model.state.rows.schedule, schedule);
  now = 299999;
  model.reconcile(selected);
  assert(model.state);
  now = 300000;
  model.reconcile(selected);
  assert.equal(model.state, null);
});

test("an empty period and unspecified modes remain distinguishable", async () => {
  for (const value of [
    { ...result, schedule: null },
    { ...result, schedule: { ...schedule, interior: "UNKNOWN", exterior: null } },
    { ...result, schedule: { ...schedule, interior: null, exterior: "DISARM_PERIMETER" } },
  ]) {
    const model = new LongTermSchedule(async () => ok(value), () => {});
    await model.read(selected);
    assert.deepEqual(model.state.rows, { schedule: value.schedule });
    assert.equal(model.state.error, "");
  }
});

test("malformed fields, unreviewed dates and extra contact data cannot become a period", async () => {
  for (const response of [
    { ...result, contacts: ["Excluded"] }, { ...result, scope: "b".repeat(64) }, { ...result, entry_id: "foreign" },
    ...[
      { start_date: 1 }, { start_date: "2027-02-29" }, { end_date: null }, { end_date: "31-03-2027" },
      { start_time: false }, { start_time: "24:00" }, { end_time: false }, { end_time: "22:15:00" },
      { end_date: "2027-03-27", end_time: "01:39" }, { interior: "RAW_PRIVATE_MODE" }, { exterior: "ARM_TOTAL" },
      { id: "excluded" },
    ].map(fields => ({ ...result, schedule: { ...schedule, ...fields } })),
  ]) {
    const model = new LongTermSchedule(async () => ok(response), () => {});
    await model.read(selected);
    assert.equal(model.state.rows, null);
    assert.equal(model.state.error, "long_term_schedule_unavailable");
  }
});

test("pauses and verification terminate in a private status without retrying", async () => {
  const failures = { 409: "intervention", 503: "paused", 404: "unavailable" };
  for (const [status, reason] of Object.entries(failures)) {
    let calls = 0;
    const model = new LongTermSchedule(async () => {
      calls++;
      return new Response(null, { status: Number(status) });
    }, () => {});
    await model.read(selected);
    assert.equal(calls, 1);
    assert.equal(model.state.rows, null);
    assert.equal(model.state.error, "long_term_schedule_" + reason);
  }
});

test("a late private response cannot publish after the installation scope changes", async () => {
  let resolve;
  const model = new LongTermSchedule(() => new Promise(done => { resolve = done; }), () => {});
  const pending = model.read(selected);
  model.reconcile({ ...selected, long_term_schedule_scope: "b".repeat(64) });
  resolve(ok(result));
  await pending;
  assert.equal(model.state, null);
});
