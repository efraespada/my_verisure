import assert from "node:assert/strict";
import test from "node:test";
import { KeyActivationFlow } from "./key-activation-flow.js";

const device = "a".repeat(32), id = "activation-flow";
const reviewField = () => ({name: "key_activation_confirm", type: "boolean"});
const phoneField = () => ({name: "phone_id", selector: {select: {options: [{value: "0", label: "••••18"}, {value: "1", label: "••••27"}]}}});
const codeField = () => ({name: "otp_code", selector: {text: {type: "password"}}});
const open = () => ({type: "form", handler: "my_verisure", flow_id: id});
const abort = reason => ({...open(), type: "abort", reason});
const form = (step = "disable", fields = [reviewField()]) => ({...open(), step_id: "key_activation_" + step,
  data_schema: fields, description_placeholders: {key_alias: JSON.stringify("Literal <key>")}, errors: {}});

function fixture(initial = form(), replies = []) {
  const calls = [];
  const opened = [];
  let time = 0;
  const client = new KeyActivationFlow(async (method, path, input) => {
    calls.push({method, path, input});
    if (method === "GET") return initial;
    if (method === "POST") return replies.shift();
    return {};
  }, () => {}, async (entry, selected) => { opened.push([entry, selected]); return open(); }, () => time);
  return {client, calls, opened, advance: () => { time += 300000; }};
}

test("disable is reviewed, asks for a masked phone before code, and accepts only its confirmed result", async () => {
  const {client, calls, opened} = fixture(form(), [form("phone", [phoneField()]), form("verify", [codeField()]), abort("key_activation_disabled")]);
  await client.start("entry", device);
  await client.start("entry", device);
  assert.deepEqual(opened, [["entry", device]]);
  assert.deepEqual([client.state.alias, client.state.active], ["Literal <key>", false]);
  await client.submit({key_activation_confirm: false});
  assert.equal(calls.length, 1);
  await client.submit({key_activation_confirm: true});
  assert.deepEqual(client.state.options, [["0", "••••18"], ["1", "••••27"]]);
  await client.submit({otp_code: "012345"});
  await client.submit({phone_id: "wrong"});
  assert.equal(calls.length, 2);
  await client.submit({phone_id: "0"});
  assert.equal(client.state.notice, "key_activation_sms_sent");
  await client.submit({otp_code: 123456});
  await client.submit({otp_code: "0123456"});
  assert.equal(calls.length, 3);
  await client.submit({otp_code: "012345"});
  assert.equal(client.state.notice, "key_activation_disabled");
  assert.equal(client.state.alias, null);
  assert.equal(calls.filter(call => call.method === "POST").length, 3);
});

test("enable finishes without an SMS, while mismatched or premature success does not confirm", async () => {
  for (const reason of ["key_activation_enabled", "key_activation_disabled", "key_activation_unavailable", "key_activation_unconfirmed"]) {
    const result = form("enable"); result.description_placeholders.key_alias = "null";
    const {client} = fixture(result, [abort(reason)]);
    await client.start("entry", device);
    await client.submit({key_activation_confirm: true});
    assert.equal(client.state.notice, reason === "key_activation_enabled" ? reason : "");
  }
  const {client} = fixture(abort("key_activation_enabled"));
  await client.start("entry", device);
  assert.equal(client.state.error, "key_activation_unconfirmed");
});

test("the legacy tracking step uses a separate phone and password form after activation", async () => {
  for (const withPrimaryCode of [true, false]) {
    const primary = withPrimaryCode ? [form("phone", [phoneField()]), form("verify", [codeField()])] : [];
    const {client, calls} = fixture(form("enable"), [...primary, form("tracking_phone", [phoneField()]),
      form("tracking_verify", [codeField()]), abort("key_activation_enabled")]);
    await client.start("entry", device);
    await client.submit({key_activation_confirm: true});
    if (withPrimaryCode) {
      await client.submit({phone_id: "0"});
      await client.submit({otp_code: "112233"});
    }
    assert.equal(client.state.step, "key_activation_tracking_phone");
    const before = calls.length;
    await client.submit({otp_code: "112233"});
    assert.equal(calls.length, before);
    await client.submit({phone_id: "1"});
    assert.equal(client.state.step, "key_activation_tracking_verify");
    assert.equal(client.state.notice, "key_activation_tracking_sms_sent");
    await client.submit({otp_code: "445566"});
    assert.equal(client.state.notice, "key_activation_enabled");
  }
});

test("tracking errors are partial and success cannot arrive at the phone step", async () => {
  for (const reason of ["key_activation_enabled", "key_activation_tracking_unconfirmed"]) {
    const {client} = fixture(form("enable"), [form("tracking_phone", [phoneField()]), abort(reason)]);
    await client.start("entry", device);
    await client.submit({key_activation_confirm: true});
    await client.submit({phone_id: "1"});
    assert.equal(client.state.notice, "");
    assert.equal(client.state.error, reason === "key_activation_tracking_unconfirmed" ? reason : "key_activation_unconfirmed");
  }
});

test("target and form shape gates do not use unscoped or forged input", async () => {
  const invalid = [
    result => {result.type = "menu";}, result => {result.step_id = "other";},
    result => {result.data_schema = {};}, result => {result.data_schema.push(reviewField());},
    result => {result.data_schema[0].name = "other";}, result => {result.data_schema[0].type = "string";},
    result => {delete result.description_placeholders;}, result => {result.description_placeholders.key_alias = "a".repeat(769);},
    result => {result.description_placeholders.key_alias = "[]";}, result => {result.description_placeholders.key_alias = JSON.stringify("b".repeat(257));},
  ];
  const unused = fixture();
  for (const args of [["entry", null], ["entry", "wrong"], ["bad entry", device]]) await unused.client.start(...args);
  assert.equal(unused.opened.length, 0);
  for (const mutate of invalid) {
    const result = form(); mutate(result);
    const {client, calls} = fixture(result);
    await client.start("entry", device);
    assert.equal(client.state.error, "key_activation_unconfirmed");
    assert.deepEqual(calls.map(call => call.method), ["GET", "DELETE"]);
  }
});

test("bad phone schemas and non-private code fields close the form", async () => {
  for (const mutate of [f => {f.name = "wrong";}, f => {delete f.selector;}, f => {f.selector.select.options = [];},
    f => {f.selector.select.options = Array(17).fill({value: "0", label: "••••18"});},
    f => {f.selector.select.options = [null];}, f => {f.selector.select.options[0].value = 0;},
    f => {f.selector.select.options[0].value = "16";}, f => {f.selector.select.options[1].value = "0";},
    f => {f.selector.select.options[0].label = 18;}, f => {f.selector.select.options[0].label = "000000018";}]) {
    const field = phoneField(); mutate(field);
    const {client} = fixture(form(), [form("phone", [field])]);
    await client.start("entry", device);
    await client.submit({key_activation_confirm: true});
    assert.equal(client.state.error, "key_activation_unconfirmed");
  }
  for (const field of [{name: "wrong"}, {name: "otp_code", selector: {text: {type: "text"}}}]) {
    const {client} = fixture(form(), [form("phone", [phoneField()]), form("verify", [field])]);
    await client.start("entry", device);
    await client.submit({key_activation_confirm: true});
    await client.submit({phone_id: "0"});
    assert.equal(client.state.error, "key_activation_unconfirmed");
  }
});

test("only documented form transitions and validation errors can keep the review open", async () => {
  const retry = form(); retry.errors = {base: "retry"};
  const {client} = fixture(form(), [retry, form()]);
  await client.start("entry", device);
  await client.submit({key_activation_confirm: true});
  assert.equal(client.state.error, "key_activation_input_invalid");
  await client.submit({key_activation_confirm: true});
  assert.equal(client.state.error, "key_activation_unconfirmed");
});

test("expiry or disposal before targeted start or read finishes cannot reopen it", async () => {
  for (const mode of ["open", "foreign", "read", "form"]) {
    let unblock, ready;
    const started = new Promise(resolve => { ready = resolve; });
    const wait = new Promise(resolve => { unblock = resolve; });
    const closed = [];
    const client = new KeyActivationFlow(async (method, path) => {
      if (method === "DELETE") { closed.push(path); return {}; }
      ready(); return wait;
    }, () => {}, async () => { if (mode === "read") return open(); ready(); return wait; });
    const pending = client.start("entry", device);
    await started;
    await client.dispose();
    unblock(mode === "open" ? open() : mode === "foreign" ? {...open(), handler: "foreign"} : form());
    await pending;
    await client.start("entry", device);
    assert.equal(client.state.entryId, null);
    assert.equal(closed.length, mode === "foreign" ? 0 : 1);
  }
  const elapsed = fixture();
  await elapsed.client.start("entry", device);
  elapsed.advance(); await elapsed.client.tick();
  assert.equal(elapsed.client.state.error, "key_activation_expired");
});
