import assert from "node:assert/strict";
import test from "node:test";
import { CodewordsFlow } from "./codewords-flow.js";

const change = { word_kind: "customer", word_value: "DELTA", word_repeat: "DELTA", word_confirm: true };
const schema = step => step === "codewords_view" ? [] : step === "codewords_change" ? [
  { name: "word_kind", selector: { select: { options: ["securitas", "customer", "coercion"] } } },
  { name: "word_value", selector: { text: { type: "password" } } },
  { name: "word_repeat", selector: { text: { type: "password" } } }, { name: "word_confirm" },
] : step.endsWith("_phone") ? [{ name: "phone_id", selector: { select: { options: [{ value: "0", label: "••••01" }] } } }]
  : [{ name: "otp_code", selector: { text: { type: "password" } } }];
const form = (step, errors = {}) => ({ handler: "my_verisure", flow_id: "owned", type: "form", step_id: step,
  errors, data_schema: schema(step), description_placeholders: step === "codewords_view" ? { securitas: '"ALPHA"', customer: '"BRAVO"', coercion: "—" } : {} });
const menu = step => ({ handler: "my_verisure", flow_id: "owned", type: "menu", step_id: step,
  menu_options: step === "installation_management" ? ["codewords"] : ["codewords_read", "codewords_change"] });
const abort = reason => ({ handler: "my_verisure", flow_id: "owned", type: "abort", reason });
function fixture(initial = "codewords_change") {
  const replies = [menu("installation_management"), menu("codewords"), form(initial)], calls = [], clock = { now: 0 };
  const flow = new CodewordsFlow(async (...args) => {
    calls.push(structuredClone(args)); if (args[0] === "DELETE") return;
    const reply = replies.shift(); if (reply instanceof Error) throw reply;
    return typeof reply === "function" ? await reply() : reply;
  }, () => {}, () => clock.now);
  return { flow, replies, calls, clock };
}

test("private read owns two menus and keeps literal words out of transport commands", async () => {
  const { flow, calls } = fixture("codewords_view"); await flow.start("entry-a", "read");
  assert.deepEqual(flow.state.words, { securitas: "ALPHA", customer: "BRAVO", coercion: null });
  assert.equal(calls.length, 3); assert.ok(!JSON.stringify(calls).includes("BRAVO"));
  await flow.cancel(); assert.equal(flow.state.words, null); assert.equal(calls.at(-1)[0], "DELETE");
});

test("a non-SMS edit succeeds only on the exact owned verified abort", async () => {
  const { flow, replies, calls } = fixture(); await flow.start("entry-a", "change");
  replies.push(abort("codewords_verified")); await flow.submit(change);
  assert.equal(flow.state.notice, "codewords_verified"); assert.equal(flow.state.entryId, null);
  assert.equal(calls.length, 4); assert.ok(!JSON.stringify(flow.state).includes("DELTA"));
});

test("write and readback SMS stay separate and clear code values", async () => {
  const { flow, replies } = fixture(); await flow.start("entry-a", "change");
  for (const [input, step] of [[change, "codewords_write_phone"], [{ phone_id: "0" }, "codewords_write_verify"],
    [{ otp_code: "012345" }, "codewords_readback_phone"], [{ phone_id: "0" }, "codewords_readback_verify"]]) {
    replies.push(form(step)); await flow.submit(input); assert.equal(flow.state.step, step);
    assert.ok(!JSON.stringify(flow.state).includes("012345"));
  }
  replies.push(abort("codewords_verified")); await flow.submit({ otp_code: "12345678" });
  assert.equal(flow.state.notice, "codewords_verified");
});

test("a nested preflight discards the entered code and returns to the earlier write SMS", async () => {
  const { flow, replies } = fixture(); await flow.start("entry-a", "change");
  for (const [value, step] of [[change, "codewords_write_phone"], [{ phone_id: "0" }, "codewords_write_verify"],
    [{ otp_code: "012345" }, "codewords_preflight_phone"], [{ phone_id: "0" }, "codewords_preflight_verify"],
    [{ otp_code: "123456" }, "codewords_write_resume"]]) {
    replies.push(form(step)); await flow.submit(value); assert.equal(flow.state.step, step);
  }
  assert.ok(!JSON.stringify(flow.state).includes("012345"));
  replies.push(abort("codewords_verified")); await flow.submit({ otp_code: "012345" });
  assert.equal(flow.state.notice, "codewords_verified");
});

test("initial and ordinary preflight queries support their own acknowledged SMS", async () => {
  for (const mode of ["read", "change"]) {
    const { flow, replies } = fixture("codewords_read_phone"); await flow.start("entry-a", mode);
    replies.push(form("codewords_read_verify")); await flow.submit({ phone_id: "0" });
    replies.push(form(mode === "read" ? "codewords_view" : "codewords_change")); await flow.submit({ otp_code: "012345" });
    if (mode === "read") { replies.push(abort("codewords_closed")); await flow.submit({}); assert.equal(flow.state.error, ""); }
    else {
      replies.push(form("codewords_preflight_phone")); await flow.submit(change);
      replies.push(form("codewords_preflight_verify")); await flow.submit({ phone_id: "0" });
      replies.push(abort("codewords_verified")); await flow.submit({ otp_code: "012345" });
      assert.equal(flow.state.notice, "codewords_verified");
    }
  }
});

test("bad inputs, missing confirmation and wrong codes never dispatch", async () => {
  const { flow, calls, replies } = fixture(); await flow.start("entry-a", "change");
  for (const input of [null, [], {}, { ...change, extra: true }, { ...change, word_kind: "other" },
    { ...change, word_value: "áá" }, { ...change, word_repeat: "OTHER" }, { ...change, word_confirm: false }]) await flow.submit(input);
  assert.equal(calls.length, 3); assert.equal(flow.state.error, "codewords_input_invalid");
  replies.push(form("codewords_write_phone")); await flow.submit(change);
  await flow.submit({ phone_id: "8" }); assert.equal(calls.length, 4);
  replies.push(form("codewords_write_verify")); await flow.submit({ phone_id: "0" });
  for (const value of ["１２３４５６", true, "12345"]) await flow.submit({ otp_code: value });
  assert.equal(calls.length, 5);
});

test("failed or unverified aborts cannot borrow a confirmed result", async () => {
  for (const reason of ["codewords_readback_unconfirmed", "codewords_conflict", "codewords_paused", "other"]) {
    const { flow, replies } = fixture(); await flow.start("entry-a", "change"); replies.push(abort(reason)); await flow.submit(change);
    assert.equal(flow.state.notice, ""); assert.equal(flow.state.error, reason === "other" ? "codewords_unconfirmed" : reason);
  }
  const { flow } = fixture("codewords_view"); await flow.start("entry-a", "change");
  assert.equal(flow.state.error, "codewords_unconfirmed");
});

test("unexpected schema, foreign flow, unmasked destinations and out-of-order code never gain authority", async () => {
  for (const mutate of [r => r.handler = "other", r => r.flow_id = "foreign", r => r.type = "other",
    r => r.step_id = "codewords_write_verify", r => r.data_schema.push({ name: "token" }),
    r => r.data_schema.find(x => x.name === "word_value").selector.text.type = "text",
    r => r.data_schema.find(x => x.name === "word_kind").selector.select.options = ["other"]]) {
    const { flow, replies, calls } = fixture(); mutate(replies[2]); await flow.start("entry-a", "change");
    assert.equal(flow.state.error, "codewords_unconfirmed"); assert.equal(calls.at(-1)[0], "DELETE");
  }
  for (const options of [[], [{ value: "0", label: "+34000000001" }], [{ value: "0", label: "••••01" }, { value: "0", label: "••••02" }]]) {
    const { flow, replies } = fixture(); await flow.start("entry-a", "change");
    const reply = form("codewords_write_phone"); reply.data_schema[0].selector.select.options = options;
    replies.push(reply); await flow.submit(change); assert.equal(flow.state.error, "codewords_unconfirmed");
  }
});

test("literal private values require exact bounded escaping and preserve zero-length text", async () => {
  const escape = value => value.replace(/[\\`*_{}\[\]()#+\-.!<>|~:/]/g, ch => "\\" + ch);
  const { flow, replies } = fixture("codewords_view");
  replies[2].description_placeholders = { securitas: escape(JSON.stringify("<literal> https://example.invalid/")), customer: '""', coercion: '"—"' };
  await flow.start("entry-a", "read"); assert.equal(flow.state.words.customer, ""); assert.equal(flow.state.words.coercion, "—");
  assert.match(flow.state.words.securitas, /<literal>/);
  for (const value of [null, "BRAVO", '"line\\nbreak"', '"'+"x".repeat(129)+'"', '"<unescaped>"']) {
    const f = fixture("codewords_view"); f.replies[2].description_placeholders.customer = value;
    await f.flow.start("entry-a", "read"); assert.equal(f.flow.state.error, "codewords_unconfirmed");
  }
});

test("expiry, disconnect and late replies drop only the owned flow", async () => {
  const { flow, clock, calls } = fixture("codewords_view"); await flow.start("entry-a", "read");
  assert.equal(await flow.tick(), false); clock.now = 300000; assert.equal(await flow.tick(), true);
  assert.equal(flow.state.words, null); assert.equal(flow.state.error, "codewords_expired");
  await flow.dispose(); await flow.start("entry-b", "read"); assert.equal(calls.length, 4);
  const f = fixture(); let finish; f.replies[0] = () => new Promise(resolve => finish = resolve);
  const opening = f.flow.start("entry-a", "read"); await f.flow.cancel(); finish(menu("installation_management")); await opening;
  assert.equal(f.flow.state.entryId, null); assert.equal(f.calls.at(-1)[0], "DELETE");
});

test("duplicate submissions and cancellation cannot adopt late private results", async () => {
  const f = fixture(); await f.flow.start("entry-a", "change"); let finish;
  f.replies.push(() => new Promise(resolve => finish = resolve)); const saving = f.flow.submit(change);
  await f.flow.submit(change); assert.equal(f.calls.length, 4); await f.flow.cancel(); finish(abort("codewords_verified")); await saving;
  assert.equal(f.flow.state.notice, ""); assert.equal(f.flow.state.words, null);
});

test("queued callbacks bind entry, generation, phase and the exact local receipt", async () => {
  const f = fixture(); await f.flow.start("entry-a", "change");
  const scope = { entry: "entry-a", generation: f.flow.generation, receipt: f.flow.state.receipt, step: f.flow.state.step };
  for (const changeScope of [{ entry: "entry-b" }, { generation: 0 }, { receipt: 0 }, { step: "codewords_write_verify" }]) await f.flow.submit(change, { ...scope, ...changeScope });
  assert.equal(f.calls.length, 3);
  f.replies.push(abort("codewords_verified")); await f.flow.submit(change, scope);
  assert.equal(f.flow.state.notice, "codewords_verified");
});

test("invalid starts, menus, errors and owned cleanup failures never create a second intent", async () => {
  for (const [entry, mode] of [[null, "read"], ["", "read"], ["bad id", "read"], ["entry-a", "other"]]) {
    const f = fixture(); await f.flow.start(entry, mode); await f.flow.submit({}); assert.equal(f.calls.length, 0);
  }
  const f = fixture(); await f.flow.start("entry-a", "change"); await f.flow.start("entry-b", "read"); assert.equal(f.calls.length, 3);
  f.clock.now = 300000; await f.flow.submit(change); assert.equal(f.flow.state.error, "codewords_expired");
  for (const index of [0, 1]) for (const mutate of [r => r.type = "form", r => r.step_id = "other", r => r.menu_options = null, r => r.menu_options = []]) {
    const g = fixture(); mutate(g.replies[index]); await g.flow.start("entry-a", "change"); assert.equal(g.flow.state.error, "codewords_unconfirmed");
  }
  const g = fixture(); g.replies[0] = new Error("PRIVATE"); await g.flow.start("entry-a", "change"); assert.equal(g.flow.state.error, "codewords_unconfirmed");
  let count = 0;
  const closed = new CodewordsFlow(async method => { count++; if (method === "DELETE") throw Error("PRIVATE"); return menu("other"); }, () => {});
  await closed.start("entry-a", "change"); assert.equal(count, 2); await closed.cancel(); assert.equal(count, 2);
});

test("server validation repeats only the same private step, with no supplied values echoed", async () => {
  const f = fixture(); await f.flow.start("entry-a", "change");
  f.replies.push(form("codewords_change", { base: "invalid" })); await f.flow.submit(change);
  assert.equal(f.flow.state.error, "codewords_input_invalid"); assert.ok(!JSON.stringify(f.flow.state).includes("DELTA"));
  f.replies.push(form("codewords_change")); await f.flow.submit(change); assert.equal(f.flow.state.error, "codewords_unconfirmed");
  const g = fixture(); await g.flow.start("entry-a", "change"); g.replies.push(new Error("PRIVATE")); await g.flow.submit(change);
  assert.equal(g.flow.state.error, "codewords_unconfirmed");
});

test("a cancellation during either menu cannot adopt a late form", async () => {
  for (const stage of [1, 2]) {
    const f = fixture(); let finish;
    f.replies[stage] = () => new Promise(resolve => finish = resolve);
    const opening = f.flow.start("entry-a", "change");
    while (!finish) await Promise.resolve();
    await f.flow.cancel(); finish(stage === 1 ? menu("codewords") : form("codewords_change")); await opening;
    assert.equal(f.flow.state.entryId, null);
  }
});

test("view fields, code selectors and transitions after a read fail closed", async () => {
  for (const mutate of [r => r.errors = { base: "invalid" }, r => r.data_schema.push({ name: "token" }), r => r.description_placeholders = {}]) {
    const f = fixture("codewords_view"); mutate(f.replies[2]); await f.flow.start("entry-a", "read");
    assert.equal(f.flow.state.error, "codewords_unconfirmed");
  }
  const f = fixture("codewords_view"); await f.flow.start("entry-a", "read");
  f.replies.push(form("codewords_change")); await f.flow.submit({}); assert.equal(f.flow.state.error, "codewords_unconfirmed");
  const g = fixture("codewords_read_phone"); await g.flow.start("entry-a", "read");
  const reply = form("codewords_read_verify"); reply.data_schema[0].selector.text.type = "text";
  g.replies.push(reply); await g.flow.submit({ phone_id: "0" }); assert.equal(g.flow.state.error, "codewords_unconfirmed");
});
