import assert from "node:assert/strict";
import { test } from "node:test";
import { SystemInformationRead, systemInformationScope } from "./system-information.js";

const scope = "a".repeat(64);
const selected = { entry_id: "synthetic", reason: null, system_information_scope: scope };
const information = { panel_type: "<b>FAST</b>", panel_version: null, installation_date: "13/02/2025" };
const result = { entry_id: selected.entry_id, scope, information };
const ok = value => ({ status: 200, ok: true, json: async () => value });

test("an explicit read returns the three scoped fields and expires the display", async () => {
  const calls = [];
  let now = 0;
  const read = new SystemInformationRead(async (...args) => { calls.push(args); return ok(result); }, () => {}, () => now);
  assert.equal(systemInformationScope(selected), scope);
  assert.equal(systemInformationScope({ ...selected, reason: "inventory_unavailable" }), scope);
  assert.equal(systemInformationScope({ ...selected, reason: "stale" }), null);
  assert.equal(systemInformationScope(), null);
  await read.read({ ...selected, reason: "stale" });
  assert.equal(calls.length, 0);
  await read.read(selected);
  assert.deepEqual(calls, [["/api/my_verisure/system_information/synthetic",
    { method: "POST", headers: { "X-My-Verisure-Scope": scope }, cache: "no-store", redirect: "error" }]]);
  assert.deepEqual(read.state.rows, information);
  assert.notEqual(read.state.rows, information);
  now = 300000;
  read.reconcile(selected);
  assert.equal(read.state, null);
});

test("unexpected personal fields and malformed text cannot enter the panel", async () => {
  for (const item of [null, {}, { ...information, address: "private" },
    ...[1, " ", "x".repeat(65), "line\nbreak"].map(panel_type => ({ ...information, panel_type })),
    { ...information, panel_version: "x".repeat(65) }, { ...information, installation_date: "x".repeat(33) }]) {
    const read = new SystemInformationRead(async () => ok({ ...result, information: item }), () => {});
    await read.read(selected);
    assert.equal(read.state.error, "system_information_unavailable");
    assert.equal(read.state.rows, null);
  }
});

test("verification, temporary limits and scope loss clear previously reported fields", async () => {
  for (const [status, error] of [[409, "verification"], [503, "paused"], [404, "unavailable"]]) {
    let packets = 0;
    const read = new SystemInformationRead(async () => ++packets === 1 ? ok(result) : new Response(null, { status }), () => {});
    await read.read(selected);
    await read.read(selected);
    assert.equal(packets, 2);
    assert.equal(read.state.rows, null);
    assert.equal(read.state.error, `system_information_${error}`);
  }
  let resolve;
  const read = new SystemInformationRead(() => new Promise(done => { resolve = done; }), () => {});
  const pending = read.read(selected);
  read.reconcile({ ...selected, system_information_scope: null });
  resolve(ok(result));
  await pending;
  assert.equal(read.state, null);
});
