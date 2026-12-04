import assert from "node:assert/strict";
import { test } from "node:test";
import { ConnectedCameraInventory, cameraInventoryScope } from "./connected-camera-inventory.js";

const scope = "a".repeat(64);
const selected = { entry_id: "synthetic", reason: null, camera_inventory_scope: scope };
const capabilities = { streaming: true, settings: false, gallery: null, snapshot: null, streaming_blocked: false };
const camera = { alias: "<b>Patio</b>", brand: "Samsung", model: "SYN1", capabilities };
const families = [
  { family: "samsung", cameras: [camera], omitted: 1 }, { family: "photo_detector", cameras: [], omitted: 0 },
  { family: "vc4", cameras: null, omitted: 0 }, { family: "verisure", cameras: [], omitted: 0 },
  { family: "arlo_linked", cameras: null, omitted: 0 }, { family: "arlo_installation", cameras: [], omitted: 0 },
];
const result = { entry_id: selected.entry_id, scope, families };
const ok = value => ({ status: 200, ok: true, json: async () => value });

test("one explicit scoped read preserves literal metadata and distinct unavailable families", async () => {
  const calls = [];
  let now = 0;
  const model = new ConnectedCameraInventory(async (...args) => { calls.push(args); return ok(result); }, () => {}, () => now);
  assert.equal(cameraInventoryScope(selected), scope);
  assert.equal(cameraInventoryScope({ ...selected, reason: "inventory_unavailable" }), scope);
  assert.equal(cameraInventoryScope({ ...selected, reason: "permissions" }), null);
  await model.read({ ...selected, reason: "permissions" });
  assert.equal(calls.length, 0);
  await model.read(selected);
  assert.deepEqual(calls, [["/api/my_verisure/connected_camera_inventory/synthetic",
    { method: "POST", headers: { "X-My-Verisure-Scope": scope }, cache: "no-store", redirect: "error" }]]);
  assert.deepEqual(model.state.rows, { families });
  assert.notEqual(model.state.rows.families[0].cameras[0].capabilities, capabilities);
  now = 300000;
  model.reconcile(selected);
  assert.equal(model.state, null);
});

test("impossible families, capabilities and extraneous data cannot enter the panel", async () => {
  const invalidFamilies = [null, [], [...families].reverse(), ...[
    null, { ...families[0], omitted: 1.5 }, { ...families[0], omitted: -1 }, { ...families[0], omitted: 65 },
    { ...families[0], cameras: null }, { ...families[0], cameras: 1 }, { ...families[0], cameras: Array(64).fill(camera) },
    ...[null, { ...camera, serial: "synthetic-private-excluded" }, { ...camera, alias: 1 }, { ...camera, alias: " " },
      { ...camera, brand: "long".repeat(33) }, { ...camera, model: "invalid\nname" },
      { ...camera, capabilities: {} }, { ...camera, capabilities: { ...capabilities, gallery: "yes" } },
    ].map(row => ({ ...families[0], cameras: [row] })),
  ].map(row => [row, ...families.slice(1)])];
  for (const value of invalidFamilies) {
    const model = new ConnectedCameraInventory(async () => ok({ ...result, families: value }), () => {});
    await model.read(selected);
    assert.equal(model.state.error, "camera_inventory_unavailable");
  }
  const unknown = new ConnectedCameraInventory(async () => ok({ ...result, families: [
    { ...families[0], cameras: [{ ...camera, model: null, brand: null, alias: null }] }, ...families.slice(1),
  ] }), () => {});
  await unknown.read(selected);
  assert.equal(unknown.state.rows.families[0].cameras[0].alias, null);
});

test("provider failures and late replies never display a previous roster", async () => {
  for (const [status, error] of [[409, "verification"], [503, "paused"], [404, "unavailable"]]) {
    let calls = 0;
    const model = new ConnectedCameraInventory(async () => ++calls === 1 ? ok(result) : new Response(null, { status }), () => {});
    await model.read(selected);
    await model.read(selected);
    assert.equal(calls, 2);
    assert.equal(model.state.rows, null);
    assert.equal(model.state.error, `camera_inventory_${error}`);
  }
  let resolve;
  const model = new ConnectedCameraInventory(() => new Promise(done => { resolve = done; }), () => {});
  const pending = model.read(selected);
  model.reconcile({ ...selected, camera_inventory_scope: null });
  resolve(ok(result));
  await pending;
  assert.equal(model.state, null);
});
