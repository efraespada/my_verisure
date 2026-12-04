import { test } from "node:test";
import assert from "node:assert/strict";
import { InboxReadFlow } from "./inbox-read-flow.js";

const read = "inbox_mark_read", unread = "inbox_mark_unread";
const phone = "inbox_read_phone", verify = "inbox_read_verify";
const selection = { instance: "a".repeat(32), category: "EVENT", receipt: 1, reference: "b".repeat(64) };
const packet = (type, fields) => ({ type, handler: "my_verisure", flow_id: "inbox-flow", ...fields });
const options = [{ value: "0", label: "••••18" }, { value: "1", label: "••••1220" }];
const form = (step, overrides = {}) => packet("form", { step_id: step, errors: {},
  description_placeholders: { message: "Synthetic <message>", date: "provider date" },
  data_schema: [step === phone ? { name: "phone_id", selector: { select: { options } } }
    : step === verify ? { name: "otp_code", selector: { text: { type: "password" } } }
      : { name: "inbox_confirm", type: "boolean", default: false }], ...overrides });

function fixture(initial = form(read), defaultClock = false) {
  const calls = [], queue = [];
  let time = 0;
  const flow = new InboxReadFlow(async (method, url, values) => {
    calls.push([method, url, values]);
    if (method === "GET") return initial;
    if (method === "POST") return queue.shift();
  }, () => {}, async (id, selected) => { calls.push(["open", id, selected]); return packet("form"); },
  defaultClock ? undefined : () => time);
  return { flow, calls, queue, setTime: value => time = value };
}

test("the two directional reviews submit only an explicit confirmation", async () => {
  for (const step of [read, unread]) {
    const { flow, calls, queue } = fixture(form(step));
    await flow.start("fixture", selection);
    assert.equal(flow.state.step, step);
    assert.deepEqual(calls[0], ["open", "fixture", selection]);
    assert.equal(flow.state.message, "Synthetic <message>");
    for (const rejected of [null, { inbox_confirm: 1 }, { inbox_confirm: false }, { inbox_confirm: true, reference: "different" }]) {
      await flow.submit(rejected);
      assert.equal(flow.state.error, "inbox_read_input_invalid");
    }
    assert.equal(calls.length, 2);
    queue.push(form(step, { errors: { inbox_confirm: "required" } }));
    await flow.submit({ inbox_confirm: true });
    assert.equal(flow.state.error, "inbox_read_input_invalid");
    queue.push(packet("abort", { reason: "inbox_read_saved" }));
    await flow.submit({ inbox_confirm: true });
    assert.equal(flow.state.notice, "inbox_read_saved");
    assert.equal(flow.state.entryId, null);
  }
});

test("an acknowledged phone step gates the password form and exact scoped proof", async () => {
  const { flow, calls, queue } = fixture();
  await flow.start("fixture", selection);
  queue.push(form(phone), form(verify), packet("abort", { reason: "inbox_read_saved" }));
  await flow.submit({ inbox_confirm: true });
  assert.deepEqual(flow.state.options[0], ["0", "••••18"]);
  await flow.submit({ otp_code: "012345" });
  await flow.submit({ phone_id: "9" });
  assert.equal(flow.state.step, phone);
  await flow.submit({ phone_id: "0" });
  assert.equal(flow.state.notice, "inbox_read_sms_sent");
  assert.deepEqual(flow.state.options, []);
  await flow.submit({ phone_id: "0" });
  await flow.submit({ otp_code: 12345 });
  await flow.submit({ otp_code: "12345" });
  await flow.submit({ otp_code: "012345" });
  assert.equal(flow.state.notice, "inbox_read_saved");
  assert.equal(flow.state.message, "");
  assert.deepEqual(calls.filter(([method]) => method === "POST").map(([, , body]) => body),
    [{ inbox_confirm: true }, { phone_id: "0" }, { otp_code: "012345" }]);
});

test("corrupt steps, duplicate consent and unsafe phone metadata close the flow", async () => {
  const invalid = [
    form(verify), form(read, { type: "menu" }), form(read, { data_schema: {} }), form(read, { data_schema: [] }),
    form(read, { data_schema: [null] }), form(read, { data_schema: [{ name: "different", type: "boolean", default: false }] }),
    form(read, { data_schema: [{ name: "inbox_confirm", type: "string", default: false }] }),
    form(read, { data_schema: [{ name: "inbox_confirm", type: "boolean", default: true }] }),
    form(read, { description_placeholders: null }), form(read, { description_placeholders: { message: null, date: "date" } }),
    form(read, { description_placeholders: { message: "a".repeat(257), date: "date" } }),
    form(read, { description_placeholders: { message: "title", date: null } }),
    form(read, { description_placeholders: { message: "title", date: " " } }),
    form(read, { description_placeholders: { message: "title", date: "x".repeat(65) } }),
  ];
  for (const initial of invalid) {
    const { flow, calls } = fixture(initial);
    await flow.start("fixture", selection);
    assert.equal(flow.state.error, "inbox_read_unconfirmed");
    assert.equal(calls.at(-1)[0], "DELETE");
  }
  const badOptions = [null, [], Array(17).fill(options[0]), [null], [{ value: 0, label: "••••18" }],
    [{ value: "16", label: "••••18" }], [{ value: "0", label: 18 }], [{ value: "0", label: "+34 12345" }], [options[0], options[0]]];
  const badPhoneForms = [...badOptions.map(choices => form(phone, { data_schema: [{ name: "phone_id", selector: { select: { options: choices } } }] })),
    form(phone, { data_schema: [{ name: "wrong" }] }), form(read)];
  for (const reply of badPhoneForms) {
    const { flow, queue } = fixture();
    await flow.start("fixture", selection);
    queue.push(reply);
    await flow.submit({ inbox_confirm: true });
    assert.equal(flow.state.error, "inbox_read_unconfirmed");
  }
  for (const field of [{ name: "code" }, { name: "otp_code", selector: { text: { type: "text" } } }]) {
    const { flow, queue } = fixture();
    await flow.start("fixture", selection);
    queue.push(form(phone), form(verify, { data_schema: [field] }));
    await flow.submit({ inbox_confirm: true });
    await flow.submit({ phone_id: "0" });
    assert.equal(flow.state.error, "inbox_read_unconfirmed");
  }
});

test("expiry and revoked catalog grants clear the private review", async () => {
  let { flow, setTime, calls } = fixture();
  flow.reconcile(null);
  await flow.start("fixture", selection);
  flow.reconcile({ entry_id: "fixture", reason: null, private_actions: ["inbox_read_state"] });
  assert.equal(flow.state.step, read);
  setTime(300000);
  await flow.tick();
  assert.equal(flow.state.error, "inbox_read_expired");
  assert.equal(calls.at(-1)[0], "DELETE");
  for (const selected of [null, { entry_id: "fixture", reason: "management_disabled" }, { entry_id: "fixture", reason: null },
    { entry_id: "fixture", reason: null, private_actions: [] }]) {
    ({ flow } = fixture(form(read), true));
    await flow.start("fixture", selection);
    flow.reconcile(selected);
    assert.equal(flow.state.error, "inbox_read_unavailable");
  }
});

test("only a save response from an owned submit reports verified completion", async () => {
  for (const [reason, expected] of [["inbox_read_accepted", "inbox_read_accepted"], ["inbox_read_paused", "inbox_read_paused"],
    ["private unknown", "inbox_read_unconfirmed"]]) {
    const { flow, queue } = fixture();
    await flow.start("fixture", selection);
    queue.push(packet("abort", { reason }));
    await flow.submit({ inbox_confirm: true });
    assert.equal(flow.state.error, expected);
  }
  const { flow, queue } = fixture();
  await flow.start("fixture", selection);
  queue.push(form(phone), packet("abort", { reason: "inbox_read_saved" }));
  await flow.submit({ inbox_confirm: true });
  await flow.submit({ phone_id: "0" });
  assert.equal(flow.state.notice, "");
  assert.equal(flow.state.error, "inbox_read_unconfirmed");
});
