import assert from "node:assert/strict";
import { test } from "node:test";
import { DoorbellRoutingRead, doorbellScope } from "./doorbell-routing.js";

const scope = "a".repeat(64), reference = "physical_" + "b".repeat(64);
const keypad = { family: "VV", active: true, reference, alias: "Synthetic <keypad>" };
const selected = { entry_id: "synthetic", reason: null, doorbell_scope: scope, devices: [keypad] };
const result = { entry_id: selected.entry_id, scope, routing: { keypads: [reference], unresolved: 1 }, received_at: 1700000000 };

test("reads only an explicitly selected installation and expires the matched result", async () => {
  assert.equal(doorbellScope(selected), scope);
  assert.equal(doorbellScope(), null);
  assert.equal(doorbellScope({ ...selected, reason: "stale" }), null);
  assert.equal(doorbellScope({ ...selected, doorbell_scope: "unknown" }), null);
  const calls = [];
  let now = 0;
  const read = new DoorbellRoutingRead(async (...args) => { calls.push(args); return Response.json(result); }, () => {}, () => now);
  await read.read({ ...selected, devices: null });
  assert.equal(calls.length, 0);
  await read.read({ ...selected, devices: [null, { ...keypad, family: "VK" }, { ...keypad, active: false },
    { ...keypad, reference: 13 }, { ...keypad, reference: "VV01" }, keypad] });
  assert.deepEqual(calls, [["/api/my_verisure/doorbell_routing/synthetic", {
    method: "POST", headers: { "X-My-Verisure-Scope": scope }, cache: "no-store", redirect: "error",
  }]]);
  assert.deepEqual(read.state.rows, { keypads: [keypad.alias], unresolved: 1, receivedAt: result.received_at });
  now = 300000;
  read.reconcile(selected);
  assert.equal(read.state, null);
});

test("known empty and unreported results remain distinct", async () => {
  for (const keypads of [[], null]) {
    const read = new DoorbellRoutingRead(async () => Response.json({ ...result, routing: { keypads, unresolved: 0 } }), () => {});
    await read.read(selected);
    assert.deepEqual(read.state.rows.keypads, keypads);
  }
});

test("rejects malformed or out-of-scope results", async () => {
  const invalidRoutes = [null, { keypads: [], unresolved: "0" }, { keypads: [], unresolved: -1 }, { keypads: [], unresolved: 65 },
    { keypads: null, unresolved: 1 }, { keypads: "VV21", unresolved: 0 }, { keypads: [reference], unresolved: 64 },
    { keypads: [reference, reference], unresolved: 0 }, { keypads: ["VV07"], unresolved: 0 }];
  const failures = [...invalidRoutes.map(routing => ({ routing })), ...["date", 0, 253402300800].map(received_at => ({ received_at }))];
  for (const wrong of failures) {
    const read = new DoorbellRoutingRead(async () => Response.json({ ...result, ...wrong }), () => {});
    await read.read(selected);
    assert.equal(read.state.error, "doorbell_unavailable");
    assert.equal(read.state.rows, null);
  }
});

test("one challenge or backoff ends the read and revocation suppresses late replies", async () => {
  for (const [status, error] of [[409, "verification"], [503, "paused"], [404, "unavailable"]]) {
    let packets = 0;
    const read = new DoorbellRoutingRead(async () => { packets++; return new Response(null, { status }); }, () => {});
    await read.read(selected);
    assert.equal(packets, 1);
    assert.equal(read.state.error, `doorbell_${error}`);
  }
  let resolve;
  const read = new DoorbellRoutingRead(() => new Promise(done => { resolve = done; }), () => {});
  const pending = read.read(selected);
  read.reconcile({ ...selected, doorbell_scope: null });
  resolve(Response.json(result));
  await pending;
  assert.equal(read.state, null);
});
