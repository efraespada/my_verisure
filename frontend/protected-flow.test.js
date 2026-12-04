import { test } from "node:test";
import assert from "node:assert/strict";
import { KeyAliasFlow } from "./protected-flow.js";

const root = "config/config_entries/flow";
const form = (step_id, extra = {}) => ({
  type: "form", handler: "my_verisure", flow_id: "owned-flow", step_id,
  data_schema: {
    key_rename: [
      { name: "key_ref", type: "select", options: [["key-one", "Synthetic key"]] },
      { name: "key_alias", selector: { text: {} } },
      { name: "key_confirm", type: "boolean" },
    ],
    key_rename_phone: [{ name: "phone_id", type: "select", options: [["0", "••••08"], ["1", "••••19"]] }],
    key_rename_verify: [{ name: "otp_code", selector: { text: { type: "password" } } }],
  }[step_id],
  errors: {}, ...extra,
});
const menu = () => ({ type: "menu", handler: "my_verisure", flow_id: "owned-flow", step_id: "installation_management", menu_options: ["alarm_wifi", "key_rename"] });
const abort = (reason) => ({ type: "abort", handler: "my_verisure", flow_id: "owned-flow", reason });
const edit = { key_ref: "key-one", key_alias: "Synthetic alias", key_confirm: true };
const deferred = () => {
  let resolve, reject;
  const promise = new Promise((yes, no) => { resolve = yes; reject = no; });
  return { promise, resolve, reject };
};
function fixture(replies = [menu(), form("key_rename")]) {
  const calls = [];
  let time = 0;
  const flow = new KeyAliasFlow(async (...args) => {
    calls.push(args);
    if (args[0] === "DELETE") return {};
    const reply = replies.shift();
    if (reply instanceof Error) throw reply;
    return await reply;
  }, () => {}, () => time);
  return { flow, calls, replies, advance: (delta) => { time += delta; } };
}

test("the native card route accepts only its scoped singleton alias form", async () => {
  const child = "a".repeat(32);
  for (const variant of ["bad id", "unavailable", "read", "too many", "foreign", "cancel mid-read", "abort", "menu"]) {
    const calls = [];
    const paused = deferred();
    const backendOptions = [["key-one", "Synthetic key"], ["other", "Other key"]];
    const response = variant === "too many"
      ? form("key_rename", { data_schema: [{ name: "key_ref", options: backendOptions }, ...form("key_rename").data_schema.slice(1)] })
      : variant === "foreign" ? form("key_rename", { flow_id: "foreign-flow" }) : form("key_rename");
    const flow = new KeyAliasFlow(async (...args) => {
      calls.push(args);
      if (args[0] === "GET") return variant === "cancel mid-read" ? paused.promise : response;
      return abort("key_rename_successful");
    }, () => {}, () => 0, variant === "unavailable" ? null : async (...args) => {
      calls.push(args);
      if (variant === "abort") return abort("key_rename_unavailable");
      if (variant === "menu") return menu();
      return { type: "form", handler: "my_verisure", flow_id: "owned-flow" };
    });
    const starting = flow.start("entry-a", variant === "bad id" ? "../other" : child);
    if (variant === "cancel mid-read") {
      await new Promise(resolve => setImmediate(resolve));
      await flow.cancel();
      paused.resolve(response);
    }
    await starting;
    if (["bad id", "unavailable"].includes(variant)) assert.deepEqual(calls, []);
    else if (variant === "read") {
      assert.deepEqual(calls, [["entry-a", child], ["GET", root + "/owned-flow"]]);
      assert.equal(flow.state.deviceId, child);
      await flow.submit({ ...edit, key_ref: "foreign" });
      assert.equal(calls.length, 2);
      await flow.submit(edit);
      assert.equal(flow.state.notice, "protected_confirmed");
    } else assert.equal(flow.state.step, null);
  }
  const flow = new KeyAliasFlow(async () => null, () => {}, () => 0, () => {});
  await flow.start("entry-a", 4);
});

test("private REST binds an explicit installation and opens only the alias menu", async () => {
  const { flow, calls } = fixture();
  await flow.start("installation-one");
  assert.deepEqual(calls, [["POST", root, { handler: "my_verisure", entry_id: "installation-one" }], ["POST", root + "/owned-flow", { next_step_id: "key_rename" }]]);
  assert.equal(flow.state.step, "key_rename");
  assert.deepEqual(flow.state.options, [["key-one", "Synthetic key"]]);
  assert.equal(flow.state.entryId, "installation-one");
  assert.equal(flow.state.busy, false);
});
test("SMS code is available only after an explicit destination and acknowledged send", async () => {
  const { flow, calls, replies } = fixture();
  await flow.start("one");
  replies.push(form("key_rename_phone"));
  await flow.submit(edit);
  assert.equal(flow.state.step, "key_rename_phone");
  assert.notEqual(flow.state.notice, "protected_sms_sent");
  replies.push(form("key_rename_verify"));
  await flow.submit({ phone_id: "0" });
  assert.equal(flow.state.notice, "protected_sms_sent");
  assert.equal(flow.state.step, "key_rename_verify");
  replies.push(abort("key_rename_successful"));
  await flow.submit({ otp_code: "012345" });
  assert.equal(flow.state.notice, "protected_confirmed");
  assert.equal(flow.state.entryId, null);
  assert(!JSON.stringify(flow.state).includes("012345"));
  assert(!JSON.stringify(flow.state).includes(edit.key_alias));
  assert.equal(calls.filter(([method]) => method === "POST").length, 5);
});
test("a non-SMS change still requires the backend readback success reason", async () => {
  const { flow, replies } = fixture([form("key_rename")]);
  await flow.start("one");
  replies.push(abort("key_rename_successful"));
  await flow.submit(edit);
  assert.equal(flow.state.notice, "protected_confirmed");
});
test("private input is bounded, explicit and allowlisted before transport", async () => {
  const { flow, calls, replies } = fixture();
  await flow.start("one");
  for (const values of [null, [], {}, { ...edit, extra: "secret" }, { ...edit, key_ref: "foreign" }, { ...edit, key_confirm: false }, { ...edit, key_alias: "" }, { ...edit, key_alias: " ".repeat(4) }, { ...edit, key_alias: "x".repeat(26) }, { ...edit, key_alias: 1 }]) {
    await flow.submit(values);
    assert.equal(flow.state.error, "protected_input_invalid");
  }
  assert.equal(calls.length, 2);
  replies.push(form("key_rename_phone"));
  await flow.submit(edit);
  await flow.submit({ phone_id: "unlisted" });
  await flow.submit({ phone_id: 0 });
  replies.push(form("key_rename_verify"));
  await flow.submit({ phone_id: "1" });
  for (const otp_code of ["", "12345", "1234567", "abcdef", 123456]) await flow.submit({ otp_code });
  assert.equal(calls.length, 4);
});
test("server validation errors retain only safe current form metadata", async () => {
  const { flow, replies } = fixture();
  await flow.start("one");
  replies.push(form("key_rename", { errors: { key_alias: "PRIVATE_ERROR" }, description_placeholders: { secret: "PRIVATE_BODY" } }));
  await flow.submit(edit);
  assert.equal(flow.state.error, "protected_input_invalid");
  assert.equal(flow.state.step, "key_rename");
  replies.push(form("key_rename_phone"), form("key_rename_verify"), form("key_rename_verify", { errors: { otp_code: "otp_invalid" } }));
  await flow.submit(edit);
  await flow.submit({ phone_id: "0" });
  await flow.submit({ otp_code: "654321" });
  assert.equal(flow.state.step, "key_rename_verify");
  assert.equal(flow.state.notice, "protected_sms_sent");
  assert(!JSON.stringify(flow.state).includes("PRIVATE"));
});
test("no send ACK means no code field, no resend and no automatic write replay", async () => {
  for (const reply of [new Error("PRIVATE_TOKEN"), abort("key_rename_sms_unconfirmed"), form("key_rename_verify", { flow_id: "foreign-flow" }), form("key_rename_phone")]) {
    const { flow, replies, calls } = fixture();
    await flow.start("one");
    replies.push(form("key_rename_phone"), reply);
    await flow.submit(edit);
    await flow.submit({ phone_id: "0" });
    assert.equal(flow.state.step, null);
    assert.equal(flow.state.notice, "");
    assert(flow.state.error);
    assert(!JSON.stringify(flow.state).includes("PRIVATE"));
    const count = calls.length;
    await flow.submit({ phone_id: "0" });
    assert.equal(calls.length, count);
    assert(calls.every(([, path]) => !path.includes("foreign-flow")));
  }
});
test("unexpected handlers, steps, schema, unmasked destinations and unsafe IDs fail closed", async () => {
  for (const result of [null, [], {}, menuWithMissingKey(), form("alarm_wifi"), form("key_rename", { handler: "other" }), form("key_rename", { flow_id: "../foreign" }), form("key_rename", { data_schema: [] }), form("key_rename", { data_schema: null }), form("key_rename", { data_schema: [{ name: "key_ref", options: [] }, { name: "key_alias" }, { name: "key_confirm" }] })]) {
    const { flow } = fixture([result]);
    await flow.start("one");
    assert.equal(flow.state.step, null);
    assert.equal(flow.state.notice, "");
    assert(flow.state.error);
  }
  for (const options of [[], [[0, "••••08"]], [["0", "600123456"]], [["0", "••••08"], ["0", "••••19"]], [["0", null]], [["0", "x".repeat(257)]], [null]]) {
    const { flow, replies } = fixture();
    await flow.start("one");
    replies.push(form("key_rename_phone", { data_schema: [{ name: "phone_id", options }] }));
    await flow.submit(edit);
    assert.equal(flow.state.step, null);
    assert(flow.state.error);
  }
});
function menuWithMissingKey() { return { ...menu(), menu_options: ["alarm_wifi"] }; }

test("a premature verify form never claims SMS delivery", async () => {
  const { flow, replies } = fixture();
  await flow.start("one");
  replies.push(form("key_rename_verify"));
  await flow.submit(edit);
  assert.equal(flow.state.step, null);
  assert.equal(flow.state.notice, "");
});
test("only known backend outcomes become fixed safe messages", async () => {
  for (const [reason, error] of [
    ["management_disabled", "management_disabled"], ["key_rename_expired", "protected_expired"],
    ["key_rename_provider_blocked", "protected_paused"], ["key_rename_unavailable", "protected_unavailable"],
    ["wifi_installation_unavailable", "protected_unavailable"], ["key_rename_unconfirmed", "protected_unconfirmed"],
    ["PRIVATE", "protected_unconfirmed"], ["key_rename_successful", "protected_unconfirmed"],
    ["__proto__", "protected_unconfirmed"], ["constructor", "protected_unconfirmed"],
  ]) {
    const { flow } = fixture([abort(reason)]);
    await flow.start("one");
    assert.equal(flow.state.error, error);
    assert.equal(flow.state.notice, "");
  }
});
test("duplicate starts and submissions do not compete for a flow or installation", async () => {
  const pending = deferred();
  const { flow, calls, replies } = fixture([pending.promise]);
  const start = flow.start("one");
  await flow.start("two");
  await flow.submit(edit);
  pending.resolve(form("key_rename"));
  await start;
  await flow.start("two");
  assert.equal(flow.state.entryId, "one");
  const sms = deferred();
  replies.push(sms.promise);
  const submit = flow.submit(edit);
  await flow.submit(edit);
  sms.resolve(form("key_rename_phone"));
  await submit;
  assert.equal(calls.length, 2);
});
test("cancel owns only its flow and late start/menu responses cannot reopen forms", async () => {
  for (const phase of ["start", "menu", "submit"]) {
    const pending = deferred();
    const replies = phase === "start" ? [pending.promise] : phase === "menu" ? [menu(), pending.promise] : [form("key_rename"), pending.promise];
    const { flow, calls } = fixture(replies);
    let task = flow.start("one");
    if (phase === "menu") while (calls.length < 2) await Promise.resolve();
    if (phase === "submit") { await task; task = flow.submit(edit); }
    await flow.cancel();
    pending.resolve(form(phase === "submit" ? "key_rename_phone" : "key_rename"));
    await task;
    assert.equal(flow.state.entryId, null);
    assert.equal(flow.state.step, null);
    assert.equal(calls.filter(([method]) => method === "DELETE").length, 1);
  }
});
test("disconnect clears private state and ignores late replies even when cleanup fails", async () => {
  const { flow, calls, replies } = fixture();
  await flow.start("one");
  const pending = deferred();
  replies.push(pending.promise);
  const submit = flow.submit(edit);
  const request = flow.request;
  flow.request = async (...args) => { if (args[0] === "DELETE") throw Error("PRIVATE_DELETE"); return request(...args); };
  await flow.dispose();
  pending.resolve(form("key_rename_phone"));
  await submit;
  await flow.start("two");
  await flow.tick();
  await flow.submit(edit);
  assert.equal(flow.state.entryId, null);
  assert.equal(flow.state.options.length, 0);
  assert.equal(calls.length, 3);
});
test("five-minute expiry clears the form and prevents a late code or mutation", async () => {
  const { flow, calls, advance } = fixture();
  await flow.tick();
  await flow.start("one");
  advance(299999);
  await flow.tick();
  assert.equal(flow.state.step, "key_rename");
  advance(1);
  await flow.submit(edit);
  assert.equal(flow.state.error, "protected_expired");
  assert.equal(flow.state.entryId, null);
  assert.equal(calls.length, 3);
  await flow.cancel();
});
test("invalid starts and unavailable submits cause no private request", async () => {
  const { flow, calls } = fixture();
  for (const entry of [null, "", 1, "x".repeat(129)]) await flow.start(entry);
  await flow.submit(edit);
  assert.equal(calls.length, 0);
});
test("expiry clock defaults to the monotonic browser clock", async () => {
  const flow = new KeyAliasFlow(async () => form("key_rename"), () => {});
  await flow.start("one");
  assert(flow.deadline >= performance.now());
  await flow.cancel();
});
test("late menu errors do not replace cancellation with an error", async () => {
  const pending = deferred();
  const { flow, calls } = fixture([menu(), pending.promise]);
  const task = flow.start("one");
  while (calls.length < 2) await Promise.resolve();
  await flow.cancel();
  pending.reject(Error("PRIVATE"));
  await task;
  assert.equal(flow.state.error, "");
});
test("same-step empty responses and non-private code fields are rejected", async () => {
  for (const result of [form("key_rename"), form("key_rename_phone", { data_schema: [{ name: "phone_id" }] })]) {
    const { flow, replies } = fixture();
    await flow.start("one");
    replies.push(result);
    await flow.submit(edit);
    assert.equal(flow.state.step, null);
  }
  for (const selector of [undefined, { text: {} }, { text: { type: "text" } }]) {
    const { flow, replies } = fixture();
    await flow.start("one");
    replies.push(form("key_rename_phone"), form("key_rename_verify", { data_schema: [{ name: "otp_code", selector }] }));
    await flow.submit(edit);
    await flow.submit({ phone_id: "0" });
    assert.equal(flow.state.step, null);
    assert.equal(flow.state.notice, "");
  }
});
test("missing errors on an otherwise valid form are optional metadata", async () => {
  const { flow } = fixture([form("key_rename", { errors: undefined })]);
  await flow.start("one");
  assert.equal(flow.state.error, "");
});
