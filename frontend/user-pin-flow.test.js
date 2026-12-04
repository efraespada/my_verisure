import assert from "node:assert/strict";
import test from "node:test";
import { UserPinFlow } from "./user-pin-flow.js";

const schema = step => step === "user_pin_view" ? [] : step === "user_pin_select" ? [{ name: "user_ref", selector: { select: { options: [{ value: "0", label: '1 · "SYNTHETIC"' }] } } }]
  : step === "user_pin_edit" ? ["pin_value", "pin_repeat"].map(name => ({ name, selector: { text: { type: "password" } } }))
  : step === "user_pin_review" ? [{ name: "pin_confirm", type: "boolean" }]
  : step.endsWith("_phone") ? [{ name: "phone_id", selector: { select: { options: [{ value: "0", label: "••••01" }] } } }]
  : [{ name: "otp_code", selector: { text: { type: "password" } } }];
const form = (step, errors = {}) => ({ handler: "my_verisure", flow_id: "owned", type: "form", step_id: step,
  errors, data_schema: schema(step), description_placeholders: step === "user_pin_view" ? { alias: '"SYNTHETIC"', role: '"OWNER"', has_pin: "true", app_access: "null", assignments: "0" }
    : step === "user_pin_review" ? { alias: '"SYNTHETIC"', duress: '"0429"' } : {} });
const menu = step => ({ handler: "my_verisure", flow_id: "owned", type: "menu", step_id: step,
  menu_options: step === "installation_management" ? ["user_pin"] : ["user_pin_read", "user_pin_change"] });
const abort = reason => ({ handler: "my_verisure", flow_id: "owned", type: "abort", reason });
function fixture(initial = "user_pin_select") {
  const replies = [menu("installation_management"), menu("user_pin"), form(initial)], calls = [], clock = { now: 0 };
  const flow = new UserPinFlow(async (...args) => {
    calls.push(structuredClone(args)); if (args[0] === "DELETE") return;
    const reply = replies.shift(); if (reply instanceof Error) throw reply;
    return typeof reply === "function" ? await reply() : reply;
  }, () => {}, () => clock.now);
  return { flow, replies, calls, clock };
}
const pin = { pin_value: "0427", pin_repeat: "0427" };

test("private user selection and details use REST without provider identities or PIN values", async () => {
  const { flow, replies, calls } = fixture(); await flow.start("entry-a", "read");
  assert.deepEqual(flow.state.options, [["0", '1 · "SYNTHETIC"']]);
  replies.push(form("user_pin_view")); await flow.submit({ user_ref: "0" });
  assert.deepEqual(flow.state.details, { alias: "SYNTHETIC", role: "OWNER", has_pin: true, app_access: null, assignments: 0 });
  assert.deepEqual(calls.at(-1)[2], { user_ref: "0" });
  replies.push(abort("user_pin_closed")); await flow.submit({});
  assert.equal(flow.state.details, null); assert.equal(flow.state.error, "");
});

test("the prepared change requires explicit review and clears PIN/duress before waiting", async () => {
  const { flow, replies } = fixture(); await flow.start("entry-a", "change");
  replies.push(form("user_pin_edit")); await flow.submit({ user_ref: "0" });
  replies.push(form("user_pin_review")); await flow.submit(pin);
  assert.deepEqual(flow.state.review, { alias: "SYNTHETIC", duress: "0429" });
  assert.ok(!JSON.stringify(flow.state).includes("0427"));
  let release; replies.push(() => new Promise(resolve => { release = resolve; }));
  const pending = flow.submit({ pin_confirm: true });
  assert.equal(flow.state.review, null); assert.equal(flow.state.step, null);
  release(abort("user_pin_operation_confirmed")); await pending;
  assert.equal(flow.state.notice, "user_pin_operation_confirmed");
});

test("invalid inputs retain no submitted PIN and use the PIN error namespace", async () => {
  const { flow, replies, calls } = fixture(); await flow.start("entry-a", "change");
  await flow.submit({ user_ref: "99" }); assert.equal(calls.length, 3);
  assert.equal(flow.state.error, "user_pin_input_invalid");
  replies.push(form("user_pin_edit")); await flow.submit({ user_ref: "0" });
  for (const value of [null, {}, { ...pin, pin_repeat: "other" }, { pin_value: "0000", pin_repeat: "0000" }, { ...pin, extra: true }]) await flow.submit(value);
  assert.equal(calls.length, 4); assert.ok(!JSON.stringify(flow.state).includes("0427"));
});

async function reviewFixture() {
  const f = fixture(); await f.flow.start("entry-a", "change");
  f.replies.push(form("user_pin_edit")); await f.flow.submit({ user_ref: "0" });
  f.replies.push(form("user_pin_review")); await f.flow.submit(pin);
  return f;
}

test("each challenge phase accepts only its acknowledged password continuation", async () => {
  for (const phase of ["preflight", "write", "status", "readback"]) {
    const { flow, replies } = await reviewFixture();
    replies.push(form(`user_pin_${phase}_phone`)); await flow.submit({ pin_confirm: true });
    assert.equal(flow.state.review, null);
    for (const bad of [null, {}, { phone_id: "8" }]) await flow.submit(bad);
    replies.push(form(`user_pin_${phase}_verify`)); await flow.submit({ phone_id: "0" });
    assert.equal(flow.state.notice, "user_pin_sms_sent");
    for (const bad of [{ otp_code: true }, { otp_code: "１２３４５６" }, { otp_code: "12345" }]) await flow.submit(bad);
    replies.push(abort("user_pin_operation_confirmed")); await flow.submit({ otp_code: "012345" });
    assert.equal(flow.state.notice, "user_pin_operation_confirmed");
    assert.ok(!JSON.stringify(flow.state).includes("012345"));
  }
});

test("nested preflight, resumed write, repeated status and readback remain distinct", async () => {
  const { flow, replies } = await reviewFixture();
  for (const [value, step] of [[{ pin_confirm: true }, "user_pin_write_phone"], [{ phone_id: "0" }, "user_pin_write_verify"],
    [{ otp_code: "012345" }, "user_pin_preflight_phone"], [{ phone_id: "0" }, "user_pin_preflight_verify"],
    [{ otp_code: "123456" }, "user_pin_write_resume"], [{ otp_code: "012345" }, "user_pin_status_phone"],
    [{ phone_id: "0" }, "user_pin_status_verify"], [{ otp_code: "234567" }, "user_pin_status_phone"],
    [{ phone_id: "0" }, "user_pin_status_verify"], [{ otp_code: "345678" }, "user_pin_readback_phone"],
    [{ phone_id: "0" }, "user_pin_readback_verify"]]) {
    replies.push(form(step)); await flow.submit(value); assert.equal(flow.state.step, step);
  }
  replies.push(abort("user_pin_operation_confirmed")); await flow.submit({ otp_code: "456789" });
  assert.equal(flow.state.notice, "user_pin_operation_confirmed");
});

test("initial read SMS, empty collections and safe error aborts clear private metadata", async () => {
  for (const next of [form("user_pin_select"), abort("user_pin_empty"), abort("user_pin_paused"), abort("unknown")]) {
    const { flow, replies } = fixture("user_pin_read_phone"); await flow.start("entry-a", "read");
    replies.push(form("user_pin_read_verify")); await flow.submit({ phone_id: "0" });
    replies.push(next); await flow.submit({ otp_code: "012345" });
    assert.equal(flow.state.notice, next.reason === "user_pin_empty" ? "user_pin_empty" : "");
    assert.equal(flow.state.error, next.reason === "user_pin_paused" ? "user_pin_paused" : next.reason === "unknown" ? "user_pin_unconfirmed" : "");
  }
  const { flow, replies } = fixture(); replies[2] = abort("user_pin_empty"); await flow.start("entry-a", "read");
  assert.equal(flow.state.notice, "user_pin_empty");
  const defaults = new UserPinFlow(async () => ({}), () => {}); await defaults.start("entry-default", "read");
  assert.equal(defaults.state.error, "user_pin_unconfirmed");
});

test("wrong phase and forged operation success never become a completion notice", async () => {
  for (const next of [abort("user_pin_operation_confirmed"), form("user_pin_edit"), { ...form("user_pin_view"), type: "other" },
    { ...form("user_pin_view"), data_schema: null }, form("user_pin_select"), form("unknown")]) {
    const { flow, replies } = fixture(); await flow.start("entry-a", "read"); replies.push(next); await flow.submit({ user_ref: "0" });
    assert.equal(flow.state.notice, ""); assert.equal(flow.state.error, "user_pin_unconfirmed");
  }
});

test("only bounded unambiguous user or masked phone options are accepted", async () => {
  for (const phone of [false, true]) {
    const step = phone ? "user_pin_read_phone" : "user_pin_select";
    const invalid = [null, [], Array(257).fill({ value: "0", label: "••••01" }), [{ value: 0, label: "••••01" }],
      [{ value: "00", label: "••••01" }], [{ value: "256", label: "••••01" }], [{ value: "0", label: true }],
      [{ value: "0", label: "x".repeat(1025) }], [{ value: "0", label: "bad\nlabel" }],
      [{ value: "0", label: "••••01", extra: true }], [{ value: "0", label: "••••01" }, { value: "0", label: "••••02" }],
      [{ value: "0", label: "••••01" }, { value: "1", label: "••••01" }]];
    if (phone) invalid.push([{ value: "16", label: "••••01" }], [{ value: "0", label: "0123456789" }]);
    for (const options of invalid) {
      const { flow, replies } = fixture(step); replies[2].data_schema[0].selector.select.options = options;
      await flow.start("entry-a", "read"); assert.equal(flow.state.error, "user_pin_unconfirmed");
    }
    const { flow, replies } = fixture(step); replies[2].data_schema = [];
    await flow.start("entry-a", "read"); assert.equal(flow.state.error, "user_pin_unconfirmed");
  }
});

test("malformed literal details, unknown values and assignment counts cannot be fabricated", async () => {
  const invalid = [d => { d.alias = true; }, d => { d.alias = '"' + "a".repeat(2048) + '"'; },
    d => { d.alias = '"a/b"'; }, d => { d.alias = '"' + "x".repeat(129) + '"'; }, d => { d.alias = '"line\\nfeed"'; },
    d => { d.role = "true"; }, d => { d.has_pin = '"true"'; }, d => { d.app_access = "0"; },
    d => { d.assignments = "0.5"; }, d => { d.assignments = "-1"; }, d => { d.assignments = "5"; }, d => { d.extra = "false"; }];
  for (const mutate of invalid) {
    const { flow, replies } = fixture(); await flow.start("entry-a", "read"); const next = form("user_pin_view");
    mutate(next.description_placeholders); replies.push(next); await flow.submit({ user_ref: "0" });
    assert.equal(flow.state.error, "user_pin_unconfirmed"); assert.equal(flow.state.details, null);
  }
  const { flow, replies } = fixture(); await flow.start("entry-a", "read"); const next = form("user_pin_view");
  Object.assign(next.description_placeholders, { alias: "null", role: '""', has_pin: "null", app_access: "false" });
  replies.push(next); await flow.submit({ user_ref: "0" });
  assert.deepEqual(flow.state.details, { alias: null, role: "", has_pin: null, app_access: false, assignments: 0 });
});

test("edit, review and code schemas fail closed without echoing secrets", async () => {
  for (const target of ["edit", "review", "code"]) {
    for (const invalid of ["names", "type", "shape", "literal"]) {
      const { flow, replies } = target === "code" ? await reviewFixture() : fixture();
      if (target !== "code") { await flow.start("entry-a", "change"); replies.push(form("user_pin_edit")); }
      let next, input;
      if (target === "edit") { next = replies.pop(); input = { user_ref: "0" }; }
      else if (target === "review") { await flow.submit({ user_ref: "0" }); next = form("user_pin_review"); input = pin; }
      else {
        replies.push(form("user_pin_write_phone")); await flow.submit({ pin_confirm: true }); next = form("user_pin_write_verify"); input = { phone_id: "0" };
      }
      if (invalid === "names") next.data_schema[0].name = "other";
      else if (invalid === "type") { if (target === "review") next.data_schema[0].type = "string"; else next.data_schema[0].selector.text.type = "text"; }
      else if (target === "review") next.description_placeholders = invalid === "shape" ? {} : { alias: '"SYNTHETIC"', duress: invalid === "literal" ? "false" : '"1"' };
      else next.data_schema = [{ name: "other" }];
      replies.push(next); await flow.submit(input); assert.equal(flow.state.error, "user_pin_unconfirmed");
    }
  }
});

test("confirmation, expiry, stale receipts and cancellation clear all private fields", async () => {
  const { flow, replies, calls, clock } = await reviewFixture();
  for (const invalid of [{}, { pin_confirm: false }, { pin_confirm: true, extra: true }]) await flow.submit(invalid);
  const expected = { entry: "other", generation: flow.generation, receipt: flow.state.receipt, step: flow.state.step };
  const before = calls.length; await flow.submit({ pin_confirm: true }, expected); assert.equal(calls.length, before);
  clock.now = 300000; await flow.submit({ pin_confirm: true });
  assert.equal(flow.state.error, "user_pin_expired"); assert.equal(flow.state.review, null);
  const late = fixture(); await late.flow.start("entry-a", "read"); let release;
  late.replies.push(() => new Promise(resolve => { release = resolve; })); const pending = late.flow.submit({ user_ref: "0" });
  await late.flow.dispose(); release(form("user_pin_view")); await pending;
  assert.equal(late.flow.state.details, null); assert.equal(late.flow.state.entryId, null);
});

test("server validation renews only the same receipt and a closed read cannot start another phase", async () => {
  const { flow, replies } = fixture(); await flow.start("entry-a", "change");
  replies.push(form("user_pin_edit")); await flow.submit({ user_ref: "0" });
  const receipt = flow.state.receipt;
  replies.push(form("user_pin_edit", { base: "PRIVATE" })); await flow.submit(pin);
  assert.equal(flow.state.error, "user_pin_input_invalid"); assert.ok(flow.state.receipt > receipt);
  assert.ok(!JSON.stringify(flow.state).includes("PRIVATE"));
  const read = fixture(); await read.flow.start("entry-a", "read");
  read.replies.push(form("user_pin_view")); await read.flow.submit({ user_ref: "0" });
  read.replies.push(form("user_pin_select")); await read.flow.submit({});
  assert.equal(read.flow.state.error, "user_pin_unconfirmed");
});

test("known catalog revocation clears a private form without querying the provider", async () => {
  for (const loss of ["reason", "entry", "actions", "read", "missing"]) {
    const { flow, calls } = fixture(); await flow.start("entry-a", "read");
    const valid = { entry_id: "entry-a", reason: null, private_actions: ["user_pin_read"] };
    await flow.reconcile(valid); assert.equal(flow.state.entryId, "entry-a");
    const changed = loss === "missing" ? null : { ...valid,
      ...(loss === "reason" ? { reason: "not_owner" } : loss === "entry" ? { entry_id: "other" }
        : loss === "actions" ? { private_actions: null } : { private_actions: [] }) };
    await flow.reconcile(changed);
    assert.equal(flow.state.entryId, null); assert.equal(flow.state.error, "user_pin_expired");
    assert.equal(calls.at(-1)[0], "DELETE");
    await flow.reconcile(null); assert.equal(calls.length, 4);
  }
});

test("startup failures and late replies never delete a foreign handler's flow", async () => {
  const first = fixture(); first.replies[0] = { ...menu("installation_management"), handler: "another_integration", flow_id: "foreign-flow" };
  await first.flow.start("entry-a", "read");
  assert.ok(!first.calls.some(([method]) => method === "DELETE"));
  let release;
  const late = fixture(); late.replies[0] = () => new Promise(resolve => { release = resolve; });
  const opening = late.flow.start("entry-a", "read"); await late.flow.cancel();
  release({ ...menu("installation_management"), handler: "another_integration", flow_id: "foreign-flow" }); await opening;
  assert.ok(!late.calls.some(([method]) => method === "DELETE"));
});
