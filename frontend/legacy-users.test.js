import assert from "node:assert/strict";
import { test } from "node:test";
import { LegacyUsers, legacyUsersScope } from "./legacy-users.js";

const scope = "a".repeat(64);
const selection = { entry_id: "synthetic", reason: null, legacy_users_scope: scope };
const response = { entry_id: "synthetic", scope, users: ["Synthetic <account>"], omitted: 1 };
const envelope = result => ({ status: 200, ok: true, json: async () => result });

test("scope requires an enabled known local entry and exact opaque reference", () => {
  assert.equal(legacyUsersScope(selection), scope);
  for (const invalid of [null, { reason: "stale" }, { ...selection, entry_id: 1 }, { ...selection, entry_id: "../other" },
    { ...selection, legacy_users_scope: 1 }, { ...selection, legacy_users_scope: "a" }]) assert.equal(legacyUsersScope(invalid), null);
});

test("one explicit read keeps literal labels private and clears on scope changes or expiry", async () => {
  let now = 0, calls = 0;
  const model = new LegacyUsers(async (path, request) => {
    calls++;
    assert.equal(path, "/api/my_verisure/legacy_users/synthetic");
    assert.deepEqual(request, { method: "POST", headers: { "X-My-Verisure-Scope": scope }, cache: "no-store", redirect: "error" });
    return envelope(response);
  }, () => {}, () => now);
  model.clear();
  model.reconcile(selection);
  await model.read(null);
  assert.equal(calls, 0);
  for (const changed of [{ ...selection, reason: "stale" }, { ...selection, legacy_users_scope: "b".repeat(64) }, { ...selection, entry_id: "other" }]) {
    await model.read(selection);
    model.reconcile(selection);
    assert.deepEqual(model.state.rows, { accounts: ["Synthetic <account>"], omitted: 1 });
    assert.notEqual(model.state.rows.accounts, response.users);
    model.reconcile(changed);
    assert.equal(model.state, null);
  }
  await model.read(selection);
  now = 300000;
  model.reconcile(selection);
  assert.equal(calls, 4);
  assert.equal(model.state, null);
});

test("untrusted responses and challenge codes cannot render a roster", async () => {
  for (const invalid of [null, { ...response, extra: "private" }, { ...response, entry_id: "wrong" },
    { ...response, scope: "wrong" }, { ...response, users: {} }, { ...response, omitted: 1.1 },
    { ...response, omitted: -1 }, { ...response, omitted: 256 }, { ...response, users: [true] },
    { ...response, users: [""] }, { ...response, users: ["a".repeat(255)] }, { ...response, users: ["duplicate", "duplicate"] }]) {
    const model = new LegacyUsers(async () => envelope(invalid), () => {});
    await model.read(selection);
    assert.equal(model.state.rows, null);
    assert.equal(model.state.error, "legacy_users_unavailable");
  }
  const challenge = new LegacyUsers(async () => new Response(null, { status: 409 }), () => {});
  await challenge.read(selection);
  assert.equal(challenge.state.error, "legacy_users_intervention");
  const blankFailure = new LegacyUsers(async () => new Response(null, { status: 404 }), () => {});
  await blankFailure.read(selection);
  assert.equal(blankFailure.state.error, "legacy_users_unavailable");
});

test("close, expiry and revoked requests cannot publish stale results", async () => {
  let clock = 0, sent = 0, resolve, reject;
  const model = new LegacyUsers(() => {
    sent++;
    return new Promise((ok, no) => { resolve = ok; reject = no; });
  }, () => {}, () => clock);
  let pending = model.read(selection);
  await model.read(selection);
  model.clear();
  resolve(envelope(response));
  await pending;
  assert.equal(sent, 1);
  assert.equal(model.state, null);
  pending = model.read(selection);
  model.reconcile(null);
  reject(Error("late failure"));
  await pending;
  assert.equal(model.state, null);
  pending = model.read(selection);
  clock = 300000;
  resolve(envelope(response));
  await pending;
  assert.equal(model.state, null);
});

test("scope or deadline loss while parsing the returned body erases it", async () => {
  let now = 0, parse, started;
  const model = new LegacyUsers(async () => ({ status: 200, ok: true, json: () => {
    started();
    return new Promise(resolve => { parse = resolve; });
  } }), () => {}, () => now);
  for (const expired of [false, true]) {
    const reading = new Promise(resolve => { started = resolve; });
    const pending = model.read(selection);
    await reading;
    if (expired) now = 300000;
    else model.clear();
    parse(response);
    await pending;
    assert.equal(model.state, null);
  }
});
