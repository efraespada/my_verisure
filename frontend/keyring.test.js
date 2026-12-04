import assert from "node:assert/strict";
import test from "node:test";
import { Keyring } from "./keyring.js";

const parent = "a".repeat(32), child = "b".repeat(32);
const selected = { entry_id: "entry-a", reason: null, actions: ["list_keys", "rename_key"] };
const inventory = () => ({ entry_id: "entry-a", keyring_id: parent, items: [
  { device_id: child, alias: "Invented <literal>", kind: "1", active: true, can_rename: true, can_change_activation: false, can_assign: false, can_read_activity: false,
    tracking: {controlled: true, email: false, push: true}, can_change_tracking: false },
  { device_id: null, alias: null, kind: null, active: null, can_rename: false, can_change_activation: false, can_assign: false, can_read_activity: false,
    tracking: {controlled: null, email: null, push: null}, can_change_tracking: false },
] });

test("keyring inventory is loaded explicitly, bound to an entry, and erased on expiry or permission loss", async () => {
  const calls = [];
  let time = 0;
  const view = new Keyring(async (...args) => { calls.push(args); return Response.json(inventory()); }, () => {}, () => time);
  await view.read(null);
  await view.read({ ...selected, actions: [] });
  assert.deepEqual(calls, []);
  for (const revoke of [{ ...selected, reason: "stale" }, { ...selected, entry_id: "other" }, null]) {
    await view.read(selected);
    assert.deepEqual(view.state.items, inventory().items);
    view.reconcile(selected);
    assert.equal(view.state.entry, selected.entry_id);
    view.reconcile(revoke);
    assert.equal(view.state, null);
  }
  await view.read(selected);
  time += 300000;
  view.reconcile(selected);
  assert.equal(view.state, null);
  assert.equal(calls.length, 4);
  assert.deepEqual(calls, Array(4).fill(["/api/my_verisure/keyring/entry-a", { method: "POST", cache: "no-store" }]));
});

test("ambiguous or malformed projection cannot offer a device action", async () => {
  const changes = [r => r.extra = true, r => r.entry_id = "other", r => r.keyring_id = "invalid",
    r => r.items = null, r => r.items = Array(257).fill({}), r => r.items[0].identity = "private",
    r => r.items[0].device_id = "invalid", r => r.items[1].device_id = child,
    r => r.items[0].device_id = parent, r => r.items[0].alias = false,
    r => r.items[0].alias = "a".repeat(257), r => r.items[0].kind = "unknown",
    r => r.items[0].active = 1, r => r.items[0].can_rename = "true", r => r.items[0].device_id = null,
    r => r.items[0].can_change_activation = "true", r => r.items[1].can_change_activation = true,
    r => Object.assign(r.items[0], {active: null, can_change_activation: true}),
    r => r.items[0].can_assign = "true", r => r.items[1].can_assign = true,
    r => Object.assign(r.items[0], {active: null, can_assign: true, can_read_activity: false}),
    r => r.items[0].tracking = null, r => r.items[0].tracking.push = "private", r => r.items[0].can_change_tracking = 1,
    r => r.items[1].can_change_tracking = true,
    r => Object.assign(r.items[0], {active: false, can_change_tracking: true}),
    r => Object.assign(r.items[0], {tracking: {...r.items[0].tracking, email: null}, can_change_tracking: true})];
  for (const change of changes) {
    const result = inventory();
    change(result);
    const view = new Keyring(async () => Response.json(result), () => {});
    await view.read(selected);
    assert.equal(view.state.error, true);
    assert.equal(view.state.items, null);
  }
});

test("a private read can remain available without any key write capability", async () => {
  const result = inventory();
  result.items[0].can_rename = false;
  result.items[0].can_change_activation = true;
  result.items[0].can_assign = true;
  result.items[0].can_read_activity = true;
  result.items[0].can_change_tracking = true;
  const view = new Keyring(async () => Response.json(result), () => {});
  await view.read({ ...selected, actions: ["list_keys"] });
  assert.deepEqual(view.state?.items, result.items);
  view.reconcile({ ...selected, actions: ["rename_key"] });
  assert.equal(view.state, null);
});

test("duplicate clicks, stale responses and error after cancellation cannot restore private data", async () => {
  for (const outcome of ["cancel", "reject", "expiry"]) {
    let resolve, reject, time = 0, calls = 0;
    const view = new Keyring(() => { calls++; return new Promise((ok, fail) => {resolve = ok; reject = fail;}); }, () => {}, () => time);
    const run = view.read(selected);
    await view.read(selected);
    assert.equal(calls, 1);
    if (outcome === "expiry") time = 300000;
    else view.clear();
    if (outcome === "reject") reject(new Error("private message"));
    else resolve(Response.json(inventory()));
    await run;
    assert.equal(view.state, null);
    view.clear();
  }
});

test("an unsuccessful private HTTP response never reads or displays its content", async () => {
  const view = new Keyring(async () => ({ ok: false, json: () => assert.fail("error body was read") }), () => {});
  await view.read(selected);
  assert.equal(view.state.error, true);
  assert.equal(view.state.items, null);
});
