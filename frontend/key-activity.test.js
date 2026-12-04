import assert from "node:assert/strict";
import test from "node:test";
import { KeyActivity, keyActivityAllowed } from "./key-activity.js";

const scope = "a".repeat(64), device = "b".repeat(32), other = "c".repeat(32), entry = "synthetic-entry";
const selected = { entry_id: entry, reason: null, key_activity_view: scope, private_actions: ["key_activity"] };
const next = {offset: 30, cursor: "e".repeat(64)};
const row = {reference: "d".repeat(64), title: "Invented <literal>", kind: 41, signal_type: 41, occurred_at: "2026-03-01 09:00:00"};
const reply = (changes = {}) => ({entry_id: entry, device_id: device, scope, alias: "Invented key", offset: 0, items: [{...row}], unattributed: 2, next, ...changes});

test("explicit private read and continuation carry just HA scope and the provider-issued page handle", async () => {
  const messages = [];
  const view = new KeyActivity(async (path, request) => {
    messages.push([path, request]);
    return Response.json(JSON.parse(request.body).offset
      ? reply({offset: 30, next: null, items: [{reference: null, title: null, signal_type: "unknown", kind: 2, occurred_at: null}]}) : reply());
  }, () => {});
  assert.equal(view.state, null);
  for (const invalid of [null, {...selected, reason: "stale"}, {...selected, entry_id: 1}, {...selected, entry_id: "?"},
    {...selected, key_activity_view: undefined}, {...selected, private_actions: false}, {...selected, private_actions: []}]) {
    assert.equal(keyActivityAllowed(invalid), false);
    await view.read(invalid, device);
  }
  await view.read(selected, 1);
  await view.read(selected, "different");
  await view.read(selected, device, true);
  assert.deepEqual(messages, []);
  await view.read(selected, device);
  await view.read(selected, other, true);
  assert.deepEqual(view.state.result.items, [row]);
  await view.read(selected, device, true);
  await view.read(selected, device, true);
  assert.equal(view.state.result.offset, 30);
  assert.deepEqual(messages, [{}, next].map(page => [`/api/my_verisure/key_activity/${entry}/${device}`, {
    method: "POST", cache: "no-store", headers: { "Content-Type": "application/json", "X-My-Verisure-Scope": scope },
    body: JSON.stringify(page),
  }]));
});

test("mismatched entries, keys or record fields cannot publish private details", async () => {
  const invalid = [reply({other: true}), reply({entry_id: "other"}), reply({device_id: other}), reply({scope: "b".repeat(64)}),
    reply({offset: 30}), reply({alias: null}), reply({alias: " "}), reply({alias: "a".repeat(129)}), reply({alias: "line\nbreak"}),
    reply({items: null}), reply({items: Array(31).fill(row)}), reply({items: [{...row, actor: "raw"}]}), reply({items: [{...row, reference: "raw"}]}),
    reply({items: [{...row, title: 1}]}), reply({items: [{...row, kind: 501}]}), reply({items: [{...row, signal_type: -1}]}),
    reply({items: [{...row, signal_type: null, occurred_at: "a".repeat(65)}]}),
    reply({unattributed: -1}), reply({unattributed: 30}), reply({next: {offset: 30, cursor: next.cursor, extra: true}}),
    reply({next: {offset: 0, cursor: next.cursor}}), reply({next: {offset: 30, cursor: false}})];
  for (const response of invalid) {
    const view = new KeyActivity(async () => Response.json(response), () => {}, () => 10);
    await view.read(selected, device);
    assert.equal(view.state.error, "key_activity_unavailable");
    assert.equal(view.state.result, null);
  }
  const view = new KeyActivity(async (_, request) => Response.json(JSON.parse(request.body).offset
    ? reply({offset: 30, alias: "Changed name", next: null}) : reply()), () => {});
  await view.read(selected, device);
  await view.read(selected, device, true);
  assert.equal(view.state.error, "key_activity_unavailable");
  const edge = new KeyActivity(async () => Response.json(reply({offset: 9960, next: {offset: 9990, cursor: next.cursor}})), () => {});
  await edge.read(selected, device);
  assert.equal(edge.state.result, null);
});

test("expiry, a changed session and in-flight cancellation erase all result data", async () => {
  let now = 0;
  const view = new KeyActivity(async () => Response.json(reply()), () => {}, () => now);
  view.clear();
  for (const following of [null, {...selected, entry_id: "other"}, {...selected, key_activity_view: "f".repeat(64)}, selected]) {
    await view.read(selected, device);
    view.reconcile(selected);
    assert.ok(view.state.result);
    if (following === selected) now += 300000;
    view.reconcile(following);
    assert.equal(view.state, null);
  }
  for (const event of ["expire", "cancel", "failure", "needs_verification", "late_verification", "denied"]) {
    let resolve, reject, calls = 0;
    const pending = new KeyActivity(() => { calls++; return new Promise((ok, fail) => {resolve = ok; reject = fail;}); }, () => {}, () => now);
    const first = pending.read(selected, device);
    await pending.read(selected, device);
    assert.equal(calls, 1);
    if (event === "expire") { now += 300000; resolve(Response.json(reply())); }
    else if (event === "cancel") { pending.clear(); resolve(Response.json(reply())); }
    else if (event === "failure") { pending.clear(); reject(null); }
    else if (event === "denied") resolve(new Response(null, {status: 404}));
    else {
      if (event === "late_verification") pending.clear();
      resolve(new Response(null, {status: 409}));
    }
    await first;
    if (event === "needs_verification") assert.equal(pending.state.error, "key_activity_verification_required");
    else if (event === "denied") assert.equal(pending.state.error, "key_activity_unavailable");
    else assert.equal(pending.state, null);
  }
});
