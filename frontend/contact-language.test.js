import assert from "node:assert/strict";
import { test } from "node:test";
import { ContactLanguage, contactLanguageScope } from "./contact-language.js";

const scope = "a".repeat(64), review = "b".repeat(32);
const selected = { entry_id: "synthetic", reason: null, contact_language_scope: scope };
const options = [{ id: "es", label: "Español" }, { id: "ca", label: "Català" }];
const channels = { email: "SOFT_VALIDATED", phone: "IN_PROGRESS" };
const result = { entry_id: selected.entry_id, scope, current: "es", options, channels, review, changed: null };
const ok = value => ({ status: 200, ok: true, json: async () => value });

test("one read and one explicitly confirmed change preserve the scoped wire", async () => {
  const calls = [];
  const model = new ContactLanguage(async (...args) => {
    calls.push(args);
    return ok(args[1].method === "POST" ? result : { ...result, current: "ca", changed: true });
  }, () => {});
  assert.equal(contactLanguageScope(selected), scope);
  assert.equal(contactLanguageScope({ ...selected, reason: "permissions" }), null);
  await model.save(selected, review);
  assert.equal(calls.length, 0);
  await model.read(selected);
  assert.deepEqual(model.state.rows.channels, channels);
  for (const invalid of ["unknown", "es"]) {
    model.choose(selected, invalid);
    await model.save(selected, review);
  }
  model.choose(selected, "ca");
  await model.save(selected, "z");
  assert.equal(calls.length, 1);
  await model.save(selected, review);
  assert.deepEqual(calls, [["/api/my_verisure/contact_language/synthetic",
    { method: "POST", headers: { "X-My-Verisure-Scope": scope }, cache: "no-store", redirect: "error" }],
  ["/api/my_verisure/contact_language/synthetic", { method: "PUT", headers: { "X-My-Verisure-Scope": scope,
    "X-My-Verisure-Review": review, "X-My-Verisure-Language": "ca" }, cache: "no-store", redirect: "error" }]]);
  assert.equal(model.state.rows.current, "ca");
  assert.equal(model.state.rows.changed, true);
});

test("unknown and expired reviews never offer a change", async () => {
  let now = 0, calls = 0;
  const model = new ContactLanguage(async () => { calls++; return ok(result); }, () => {}, () => now);
  await model.read(selected);
  model.choose(selected, "ca");
  now = 300000;
  await model.save(selected, review);
  assert.equal(calls, 1);
  assert.equal(model.state, null);
  const unknown = new ContactLanguage(async () => ok({ ...result, current: null, review: null }), () => {});
  await unknown.read(selected);
  unknown.choose(selected, "ca");
  assert.equal(unknown.state.choice, undefined);
});

test("unsafe or unexpected provider values fail closed", async () => {
  for (const invalid of [
    { review: 1 }, { review: "bad" }, { options: 1 }, { options: Array(41).fill(options[0]) },
    { current: "unsupported" }, { current: null }, { changed: true }, { options: [null] }, { options: [options[0], options[0]] },
    { channels: null }, { channels: { ...channels, email: "VERIFIED" } }, { channels: { ...channels, phone: 1 } },
    { channels: { ...channels, address: "synthetic-private-excluded" } },
    ...[{ id: 1 }, { id: "x:y" }, { label: 1 }, { label: " " }, { label: "a".repeat(81) }, { label: "bad\nname" }]
      .map(row => ({ options: [{ ...options[0], ...row }] })),
  ]) {
    const model = new ContactLanguage(async () => ok({ ...result, ...invalid }), () => {});
    await model.read(selected);
    assert.equal(model.state.error, "contact_language_unavailable");
  }
  for (const response of [{ ...result, changed: null }, { ...result, changed: true }]) {
    const model = new ContactLanguage(async (_, args) => ok(args.method === "POST" ? result : response), () => {});
    await model.read(selected);
    model.choose(selected, "ca");
    await model.save(selected, review);
    assert.equal(model.state.error, "contact_language_unavailable");
  }
});

test("an unavailable language does not hide known independent channel states", async () => {
  const model = new ContactLanguage(async () => ok({
    ...result, current: null, options: [], review: null, channels: { email: "FAILED", phone: null },
  }), () => {});
  await model.read(selected);
  assert.deepEqual(model.state.rows.channels, { email: "FAILED", phone: null });
  model.choose(selected, "es");
  assert.equal(model.state.choice, undefined);
});

test("readback verification, ambiguity and provider backoff require a new explicit review", async () => {
  for (const [status, error] of [[409, "verification"], [412, "unconfirmed"], [428, "verify_result"], [503, "paused"]]) {
    let writes = 0;
    const model = new ContactLanguage(async (_, args) => {
      if (args.method === "POST") return ok(result);
      writes++;
      return new Response(null, { status });
    }, () => {});
    await model.read(selected);
    model.choose(selected, "ca");
    await model.save(selected, review);
    await model.save(selected, review);
    assert.equal(writes, 1);
    assert.equal(model.state.rows, null);
    assert.equal(model.state.error, `contact_language_${error}`);
  }
});
