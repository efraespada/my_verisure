import assert from "node:assert/strict";
import { test } from "node:test";
import { InstallationAlias, installationAliasScope, validInstallationAlias } from "./installation-alias.js";

const scope = "a".repeat(64), review = "b".repeat(32);
const selected = { entry_id: "synthetic", reason: null, installation_alias_scope: scope };
const result = { entry_id: selected.entry_id, scope, alias: "Casa inventada", review, changed: null };
const ok = value => ({ status: 200, ok: true, json: async () => value });

test("the official UTF-16 limit is applied with printable, nonblank input", () => {
  for (const name of ["á".repeat(15), "🏡".repeat(7) + "A", " <b>Casa</b> "]) assert(validInstallationAlias(name));
  for (const invalid of [null, "", "  ", "á".repeat(16), "🏡".repeat(8), "\nCasa", "a\u200bb", "a\u00a0b"])
    assert(!validInstallationAlias(invalid));
});

test("the same scoped route reads and submits a literal Unicode alias once", async () => {
  const calls = [];
  const alias = "Ático 🏡";
  const model = new InstallationAlias(async (...args) => {
    calls.push(args);
    return ok(args[1].method === "POST" ? result : { ...result, alias, changed: true });
  }, () => {});
  assert.equal(installationAliasScope(selected), scope);
  assert.equal(installationAliasScope({ ...selected, reason: "permissions" }), null);
  model.edit(selected, alias);
  await model.save(selected, review);
  assert.equal(calls.length, 0);
  await model.read(selected);
  for (const invalid of [1, "x".repeat(16), "  ", result.alias]) {
    model.edit(selected, invalid);
    await model.save(selected, review);
  }
  model.edit(selected, alias);
  await model.save(selected, "old-review");
  assert.equal(calls.length, 1);
  await model.save(selected, review);
  assert.deepEqual(calls, [["/api/my_verisure/installation_alias/synthetic",
    { method: "POST", headers: { "X-My-Verisure-Scope": scope }, cache: "no-store", redirect: "error" }],
  ["/api/my_verisure/installation_alias/synthetic", { method: "PUT", headers: { "Content-Type": "application/json",
    "X-My-Verisure-Scope": scope, "X-My-Verisure-Review": review }, body: JSON.stringify({ alias }), cache: "no-store", redirect: "error" }]]);
  assert.equal(model.state.rows.alias, alias);
  assert.equal(model.state.rows.changed, true);
});

test("an unreported or long saved alias remains readable while stale or malformed reads are discarded", async () => {
  for (const alias of [null, "x".repeat(128)]) {
    let now = 0;
    const model = new InstallationAlias(async () => ok({ ...result, alias }), () => {}, () => now);
    await model.read(selected);
    assert.equal(model.state.rows.alias, alias);
    model.edit(selected, "Nuevo");
    now = 300000;
    await model.save(selected, review);
    assert.equal(model.state, null);
  }
  for (const invalid of [{ review: 1 }, { review: "bad" }, { alias: 3 }, { alias: "" }, { alias: "x".repeat(129) },
    { alias: "bad\nname" }, { changed: true }]) {
    const model = new InstallationAlias(async () => ok({ ...result, ...invalid }), () => {});
    await model.read(selected);
    assert.equal(model.state.error, "installation_alias_unavailable");
  }
});

test("only the exact readback confirms a saved alias and failure cannot replay the write", async () => {
  for (const [response, error] of [
    [ok(result), "unavailable"], [ok({ ...result, changed: true }), "unavailable"],
    ...[[409, "verification"], [412, "unconfirmed"], [428, "verify_result"], [503, "paused"]]
      .map(([status, name]) => [new Response(null, { status }), name]),
  ]) {
    let writes = 0;
    const model = new InstallationAlias(async (_, args) => {
      if (args.method === "POST") return ok(result);
      writes++;
      return response;
    }, () => {});
    await model.read(selected);
    model.edit(selected, "Nuevo");
    await model.save(selected, review);
    await model.save(selected, review);
    assert.equal(writes, 1);
    assert.equal(model.state.rows, null);
    assert.equal(model.state.error, `installation_alias_${error}`);
  }
});
