import assert from "node:assert/strict";
import { test } from "node:test";
import { ContractDocument, contractScope } from "./contract-document.js";

const scope = "d".repeat(64), reference = "1b".repeat(16);
const entry = { entry_id: "fixture", contract_scope: scope };
const choice = { entry_id: entry.entry_id, scope, reference, step: "phone", phones: { "0": "••••18", "1": "••••21" } };
const sent = { ...choice, step: "code", phones: {} };
const options = body => ({
  method: "POST", cache: "no-store", redirect: "error", headers: {
    "X-My-Verisure-Scope": scope, ...(body ? { "Content-Type": "application/json" } : {}),
  }, ...(body ? { body: JSON.stringify(body) } : {}),
});
const pdf = () => new Response(new Blob(["synthetic bytes"], { type: "application/pdf" }));
const accepted = reply => Response.json(reply, { status: 202 });
const live = () => true;
const gone = () => false;
const unexpectedSave = () => assert.fail("Unexpected document delivery");

test("the native panel action opens one explicit PDF request", async () => {
  const calls = [], saved = [];
  const model = new ContractDocument(async (...args) => { calls.push(args); return pdf(); }, () => {});
  assert.equal(contractScope(entry), scope);
  model.clear();
  await model.read({ ...entry, contract_scope: null }, live, unexpectedSave);
  await model.read(entry, gone, unexpectedSave);
  await model.submit(entry, "send", "1", live, unexpectedSave);
  assert.equal(calls.length, 0);
  await model.read(entry, live, (...args) => saved.push(args));
  assert.deepEqual(calls, [["/api/my_verisure/contract_document/fixture", options()]]);
  assert.equal(await saved[0][0].text(), "synthetic bytes");
  assert.equal(saved[0][1], "my-verisure-contract.pdf");
  assert.equal(model.state.notice, "contract_downloaded");
});

test("only explicit phone choice and acknowledged SMS can replay the selected read", async () => {
  const calls = [], saved = [];
  const save = (...args) => saved.push(args);
  let release;
  const model = new ContractDocument(async (path, request) => {
    assert.equal(path, "/api/my_verisure/contract_document/fixture");
    calls.push(request);
    if (calls.length === 1) return accepted(choice);
    if (calls.length === 2) return new Promise(resolve => { release = resolve; });
    return pdf();
  }, () => {});
  await model.read(entry, live, save);
  assert.deepEqual(model.state.phones, choice.phones);
  await model.read(entry, live, save);
  await model.submit(entry, "send", 1, live, save);
  await model.submit(entry, "send", "16", live, save);
  await model.submit(entry, "verify", "123456", live, save);
  assert.equal(model.state.error, "contract_input_invalid");
  await model.submit(entry, "send", "1", gone, save);
  assert.equal(calls.length, 1);
  assert.equal(saved.length, 0);
  const sending = model.submit(entry, "send", "1", live, save);
  await model.read(entry, live, save);
  await model.submit(entry, "send", "1", live, save);
  release(accepted(sent));
  await sending;
  assert.equal(model.state.step, "code");
  assert.deepEqual(model.state.phones, {});
  await model.submit(entry, "verify", 123456, live, save);
  await model.submit(entry, "verify", "not-a-code", live, save);
  assert.equal(calls.length, 2);
  await model.submit(entry, "verify", "123456", live, save);
  assert.deepEqual(calls, [options(), options({ action: "send", reference, value: "1" }),
    options({ action: "verify", reference, value: "123456" })]);
  assert.equal(model.state.reference, null);
  assert.equal(model.state.step, null);
  assert.equal(saved.length, 1);
  assert.equal(model.state.notice, "contract_downloaded");
  assert.ok(!JSON.stringify(model.state).includes("123456"));
});

test("the client admits only a matching receipt and uniquely masked phone choices", async () => {
  for (const invalid of [
    { ...choice, number: "private" }, { ...choice, entry_id: "other" }, { ...choice, scope: "wrong" },
    { ...choice, reference: 1 }, { ...choice, reference: "wrong" }, { ...choice, phones: [] },
    { ...choice, step: "code" }, { ...choice, phones: {} },
    { ...choice, phones: Object.fromEntries(Array.from({ length: 17 }, (_, i) => [i, "••••" + (10 + i)])) },
    { ...choice, phones: { "1": "••••18" } }, { ...choice, phones: { "0": 123 } },
    { ...choice, phones: { "0": "123456789" } }, { ...choice, phones: { "0": "••••18", "1": "••••18" } },
  ]) {
    const model = new ContractDocument(async () => accepted(invalid), () => {});
    await model.read(entry, live, unexpectedSave);
    assert.equal(model.state.reference, null);
    assert.equal(model.state.error, "contract_unavailable");
  }
  for (const reply of [choice, { ...sent, reference: "a".repeat(32) }, { ...sent, phones: choice.phones }]) {
    const calls = [];
    const model = new ContractDocument(async (_path, request) => {
      calls.push(request);
      return queue[calls.length - 1]();
    }, () => {});
    const queue = [() => accepted(choice), () => accepted(reply), () => new Response(null, { status: 204 })];
    await model.read(entry, live, unexpectedSave);
    await model.submit(entry, "send", "1", live, unexpectedSave);
    assert.equal(model.state.error, "contract_unavailable");
    assert.deepEqual(calls[2], options({ action: "cancel", reference }));
  }
});

test("an empty, unavailable, interrupted or invalid attachment never reaches downloads", async () => {
  for (const [result, field, reason] of [
    [() => new Response(null, { status: 204 }), "notice", "contract_empty"],
    [() => new Response(null, { status: 409 }), "error", "contract_intervention"],
    [() => new Response(null, { status: 503 }), "error", "contract_paused"],
    [() => new Response(null, { status: 404 }), "error", "contract_unavailable"],
    [() => new Response("html"), "error", "contract_unavailable"],
    [() => new Response(new Blob([], { type: "application/pdf" })), "error", "contract_unavailable"],
    [() => new Response(new Blob([new Uint8Array(8 * 1024 * 1024 + 1)], { type: "application/pdf" })), "error", "contract_unavailable"],
  ]) {
    const model = new ContractDocument(async () => result(), () => {});
    await model.read(entry, live, unexpectedSave);
    assert.equal(model.state[field], reason);
    assert.equal(model.state.pending, false);
  }
  for (const unexpected of [pdf(), new Response(null, { status: 204 })]) {
    const model = new ContractDocument(async (_path, request) => request.body ? unexpected : accepted(choice), () => {});
    await model.read(entry, live, unexpectedSave);
    await model.submit(entry, "send", "1", live, unexpectedSave);
    assert.equal(model.state.error, "contract_unavailable");
  }
});

test("closing and scope changes clear the private result and cancel only its own lease", async () => {
  for (const end of ["close", "entry", "scope", "expiry"]) {
    let now = 0;
    const calls = [];
    const model = new ContractDocument(async (_path, request) => {
      calls.push(request);
      if (request.body) throw Error("local shutdown");
      return accepted(choice);
    }, () => {}, () => now);
    await model.read(entry, live, unexpectedSave);
    model.reconcile(entry);
    if (end === "close") model.clear();
    if (end === "entry") model.reconcile({ ...entry, entry_id: "other" });
    if (end === "scope") model.reconcile(null);
    if (end === "expiry") { now = 300000; model.reconcile(entry); }
    assert.equal(model.state, null);
    assert.deepEqual(calls, [options(), options({ action: "cancel", reference })]);
  }
});

test("delayed responses after navigation or expiry cannot publish phones or bytes", async () => {
  for (const outcome of ["latePhone", "latePdf", "lateError", "duringBlob", "expiry"]) {
    let finish, fail, current = true, now = 0;
    const calls = [];
    const model = new ContractDocument(async (_path, request) => {
      calls.push(request);
      if (request.body) return new Response(null, { status: 204 });
      return new Promise((resolve, reject) => { finish = resolve; fail = reject; });
    }, () => {}, () => now);
    const pending = model.read(entry, () => current, unexpectedSave);
    if (outcome === "latePhone") {
      model.clear();
      finish(accepted(choice));
    } else if (outcome === "latePdf") {
      current = false;
      finish(pdf());
    } else if (outcome === "lateError") {
      current = false;
      fail(Error("local shutdown"));
    } else if (outcome === "expiry") {
      now = 300000;
      finish(pdf());
    } else {
      finish({ status: 200, headers: pdf().headers, blob: async () => { current = false; return pdf().blob(); } });
    }
    await pending;
    assert.equal(model.state, null);
    assert.deepEqual(calls, outcome === "latePhone" ? [options(), options({ action: "cancel", reference })] : [options()]);
  }
});
