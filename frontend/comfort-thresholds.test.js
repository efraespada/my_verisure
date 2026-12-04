import { test } from "node:test";
import assert from "node:assert/strict";

import { ComfortThresholdRead, validComfortThresholds } from "./comfort-thresholds.js";
import { normalizeComfort } from "./comfort.js";

const scope = "b".repeat(64), target = "a".repeat(64), review = "c".repeat(32);
const selected = { entry_id: "one", comfort_scope: scope };
const settings = { temperature_min: 5, temperature_max: 35, humidity_min: 10, humidity_max: 80 };
const body = { entry_id: "one", scope, target, settings, review, changed: null };
const success = result => ({ ok: true, json: async () => result });

function fixture(replies) {
  const calls = [];
  const flow = new ComfortThresholdRead(async (...request) => {
    calls.push(request);
    return replies.shift();
  }, () => {}, () => 0);
  return { flow, calls };
}

test("the indoor projection offers only a well-formed opaque target", () => {
  const result = normalizeComfort({
    devices: [{ threshold_ref: target }, { threshold_ref: "invalid" }, { threshold_ref: true }, {}],
    forecast: null,
  });
  assert.deepEqual(result.devices.map(device => device.threshold), [target, undefined, undefined, undefined]);
});

test("review and a user save use the same target and send exactly the reviewed settings", async () => {
  const desired = { ...settings, humidity_min: 20 };
  const { flow, calls } = fixture([success(body), success({ ...body, settings: desired, review: null, changed: true })]);
  await flow.readDevice(selected, target);
  assert.equal(flow.state.rows.review, review);
  assert.equal(flow.canSave(), false);
  flow.edit(selected, review, "humidity_min", 20);
  assert.equal(flow.canSave(), true);
  await flow.save(selected, review);
  assert.deepEqual(calls.map(([path, options]) => [path, options.method, options.headers["X-My-Verisure-Scope"],
    options.headers["X-My-Verisure-Device"], options.headers["X-My-Verisure-Review"], options.body]), [
    ["/api/my_verisure/comfort_thresholds/one", "POST", scope, target, undefined, undefined],
    ["/api/my_verisure/comfort_thresholds/one", "PUT", scope, target, review, JSON.stringify(desired)],
  ]);
  assert.deepEqual(flow.state.rows.settings, desired);
  assert.equal(flow.state.rows.changed, true);
  assert.equal(flow.canSave(), false);
});

test("invalid inputs, stale review, same values and missing access stay local", async () => {
  const { flow, calls } = fixture([success(body)]);
  await flow.readDevice(selected, null);
  await flow.readDevice(selected, "malformed");
  await flow.readDevice({ entry_id: "one" }, target);
  flow.edit(selected, review, "temperature_min", 0);
  await flow.save(selected, review);
  assert.equal(calls.length, 0);
  await flow.readDevice(selected, target);
  flow.edit(selected, "d".repeat(32), "temperature_min", 0);
  flow.edit(selected, review, "device", 20);
  assert.equal(flow.state.draft, undefined);
  for (const [field, value] of [["temperature_min", NaN], ["temperature_min", -1], ["temperature_min", 0.1],
    ["temperature_min", 35], ["temperature_min", 5], ["humidity_max", 101], ["humidity_max", 10]]) {
    flow.edit(selected, review, field, value);
    assert.equal(flow.canSave(), false);
    await flow.save(selected, review);
  }
  flow.edit(selected, review, "humidity_max", 100);
  assert.equal(flow.canSave(), true);
  await flow.save(selected, "d".repeat(32));
  assert.equal(calls.length, 1);
  flow.reconcile({ ...selected, comfort_scope: "d".repeat(64) });
  assert.equal(flow.state, null);
  assert.equal(validComfortThresholds({ ...settings, humidity_min: false }), false);
});

test("malformed reviews and HTTP errors clear any editable result", async () => {
  for (const patch of [{ target: "f".repeat(64) }, { settings: {} }, { review: null }, { review: "bad" }, { changed: true }]) {
    const { flow } = fixture([success({ ...body, ...patch })]);
    await flow.readDevice(selected, target);
    assert.equal(flow.state.error, "comfort_thresholds_unavailable");
    assert.equal(flow.state.rows, null);
  }
  const statusToError = { 409: "comfort_verification", 412: "comfort_thresholds_reconcile",
    428: "comfort_thresholds_verify_result", 503: "comfort_paused", 404: "comfort_thresholds_unavailable" };
  for (const [status, error] of Object.entries(statusToError)) {
    const { flow, calls } = fixture([success(body), { ok: false, status: Number(status) }]);
    await flow.readDevice(selected, target);
    flow.edit(selected, review, "humidity_min", 20);
    await flow.save(selected, review);
    assert.equal(flow.state.error, error);
    assert.equal(flow.state.rows, null);
    await flow.save(selected, review);
    assert.equal(calls.length, 2);
  }
});

test("a write is confirmed only by the exact values and a consumed review", async () => {
  const desired = { ...settings, humidity_min: 20 };
  for (const patch of [{ review }, { changed: null }, { settings }, {}, { changed: false }]) {
    const { flow } = fixture([success(body), success({ ...body, review: null, changed: true, settings: desired, ...patch })]);
    await flow.readDevice(selected, target);
    flow.edit(selected, review, "humidity_min", 20);
    await flow.save(selected, review);
    const valid = Object.keys(patch).length === 0 || patch.changed === false;
    assert.equal(flow.state.error, valid ? "" : "comfort_thresholds_unavailable");
    assert.equal(flow.canSave(), false);
  }
});
