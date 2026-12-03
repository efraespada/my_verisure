import assert from "node:assert/strict";
import test from "node:test";
import { KeyAssignmentFlow } from "./key-assignment-flow.js";

const entry = "synthetic-entry", device = "1".repeat(32), user = "a".repeat(64);
const keyAlias = "Invented <key>", holder = "Invented <sender>", recipient = "Invented <reader>";
const open = () => ({ type: "form", handler: "my_verisure", flow_id: "assignment-flow" });
const abort = reason => ({ ...open(), type: "abort", reason });
const choice = (value, label) => ({ value, label });
const schema = {
  user: () => ({ name: "assignment_user", selector: { select: { options: [choice(user, recipient)] } } }),
  review: () => ({ name: "assignment_confirm", type: "boolean" }),
  phone: () => ({ name: "phone_id", selector: { select: { options: [choice("1", "••••18")] } } }),
  verify: () => ({ name: "otp_code", selector: { text: { type: "password" } } }),
};
const form = (step = "user", values = [keyAlias, holder, step === "review" ? recipient : null]) => ({
  ...open(), step_id: "key_assignment_" + step, data_schema: [schema[step]()],
  errors: {}, description_placeholders: { assignment: JSON.stringify(values) },
});

function fixture(first = form(), replies = []) {
  let time = 0;
  const requests = [], opens = [];
  const flow = new KeyAssignmentFlow(async (method, path, input) => {
    requests.push({ method, path, input });
    if (method === "GET") return first;
    if (method === "POST") return replies.shift();
  }, () => {}, async (targetEntry, targetDevice) => { opens.push([targetEntry, targetDevice]); return open(); }, () => time);
  return { flow, requests, opens, advance: () => { time += 300000; } };
}

test("explicit selection and confirmation open SMS before accepting one private code", async () => {
  const {flow, requests, opens} = fixture(form(), [form("review"), form("phone"), form("verify"), abort("key_assignment_saved")]);
  await flow.start(entry, device);
  assert.deepEqual(opens, [[entry, device]]);
  assert.equal(flow.state.alias, keyAlias);
  assert.equal(flow.state.previous, holder);
  await flow.submit({});
  await flow.submit({assignment_user: "other"});
  assert.equal(flow.state.error, "key_assignment_input_invalid");
  await flow.submit({assignment_user: user});
  assert.equal(flow.state.destination, recipient);
  await flow.submit({assignment_confirm: true}, {entry, generation: flow.generation, step: "old-step"});
  await flow.submit({assignment_confirm: false});
  await flow.submit({assignment_confirm: true, extra: true});
  assert.equal(requests.length, 2);
  await flow.submit({assignment_confirm: true});
  assert.deepEqual(flow.state.options, [["1", "••••18"]]);
  await flow.submit({otp_code: "012345"});
  await flow.submit({phone_id: "9"});
  assert.equal(flow.state.error, "key_assignment_input_invalid");
  await flow.submit({phone_id: "1"});
  assert.equal(flow.state.notice, "key_assignment_sms_sent");
  for (const bad of [{}, {otp_code: 12345}, {otp_code: "bad"}]) await flow.submit(bad);
  await flow.submit({otp_code: "012345"});
  assert.equal(flow.state.notice, "key_assignment_saved");
  assert.equal(flow.state.destination, null);
  assert.deepEqual(requests.map(request => request.input), [undefined, {assignment_user: user}, {assignment_confirm: true}, {phone_id: "1"}, {otp_code: "012345"}]);
});

test("only a confirmed review or proof may return saved and the reason stays bounded", async () => {
  for (const reason of ["key_assignment_saved", "key_assignment_no_users", "private provider text"]) {
    const {flow} = fixture(form("user", [keyAlias, null, null]), [form("review", [keyAlias, null, recipient]), abort(reason)]);
    await flow.start(entry, device);
    assert.equal(flow.state.previous, null);
    await flow.submit({assignment_user: user});
    await flow.submit({assignment_confirm: true});
    assert.equal(flow.state.notice, reason === "key_assignment_saved" ? reason : "");
    assert.equal(flow.state.error, reason === "key_assignment_saved" ? "" : reason === "key_assignment_no_users" ? reason : "key_assignment_unconfirmed");
  }
  const {flow} = fixture(abort("key_assignment_saved"));
  await flow.start(entry, device);
  assert.equal(flow.state.error, "key_assignment_unconfirmed");
});

test("malformed destination, recipient fields and form scope fail closed", async () => {
  const changes = [r => r.type = "menu", r => r.step_id = "wrong", r => r.data_schema = null, r => r.data_schema = [], r => r.data_schema = [null],
    r => delete r.description_placeholders, r => r.description_placeholders.assignment = "x".repeat(3501),
    r => r.description_placeholders.assignment = "true", r => r.description_placeholders.assignment = "[]",
    r => r.description_placeholders.assignment = JSON.stringify(["", holder, null]),
    r => r.description_placeholders.assignment = JSON.stringify(["x".repeat(301), holder, null]),
    r => r.description_placeholders.assignment = JSON.stringify([1, holder, null]),
    r => r.description_placeholders.assignment = JSON.stringify([keyAlias, 1, null]),
    r => r.description_placeholders.assignment = JSON.stringify([keyAlias, holder, recipient]),
    r => r.data_schema[0].name = "other", r => r.data_schema[0].selector = null,
    r => r.data_schema[0].selector.select.options = [], r => r.data_schema[0].selector.select.options = Array(257).fill(choice(user, recipient)),
    r => r.data_schema[0].selector.select.options[0].extra = "private", r => r.data_schema[0].selector.select.options[0].value = 1,
    r => r.data_schema[0].selector.select.options[0].value = "forged", r => r.data_schema[0].selector.select.options.push(choice(user, recipient)),
    r => r.data_schema[0].selector.select.options[0].label = null];
  for (const change of changes) {
    const state = form();
    change(state);
    const {flow, requests} = fixture(state);
    await flow.start(entry, device);
    assert.equal(flow.state.error, "key_assignment_unconfirmed");
    assert.equal(flow.state.alias, null);
    assert.deepEqual(requests.map(r => r.method), ["GET", "DELETE"]);
  }
  for (const changed of [form("review", ["Another key", holder, recipient]), form("review", [keyAlias, "Other holder", recipient]), form("review", [keyAlias, holder, "Wrong user"]), form("user")]) {
    const {flow} = fixture(form(), [changed]);
    await flow.start(entry, device);
    await flow.submit({assignment_user: user});
    assert.equal(flow.state.error, "key_assignment_unconfirmed");
  }
  for (const field of [{name: "wrong", type: "boolean"}, {name: "assignment_confirm", type: "text"}]) {
    const state = form("review"); state.data_schema = [field];
    const {flow} = fixture(form(), [state]);
    await flow.start(entry, device);
    await flow.submit({assignment_user: user});
    assert.equal(flow.state.error, "key_assignment_unconfirmed");
  }
});

test("invalid provider verification schemas cannot open a code field", async () => {
  for (const [phase, action] of [["phone", r => r.data_schema[0].selector.select.options[0].label = "000000"],
    ["phone", r => r.data_schema[0].selector.select.options[0].label = null],
    ["verify", r => r.data_schema[0].name = "different"], ["verify", r => r.data_schema[0].selector.text.type = "text"]]) {
    const bad = form(phase); action(bad);
    const replies = [form("review"), ...(phase === "phone" ? [bad] : [form("phone"), bad])];
    const {flow} = fixture(form(), replies);
    await flow.start(entry, device);
    await flow.submit({assignment_user: user});
    await flow.submit({assignment_confirm: true});
    if (phase === "verify") await flow.submit({phone_id: "1"});
    assert.equal(flow.state.error, "key_assignment_unconfirmed");
  }
});

test("private selection is erased on cancellation and expires before submit", async () => {
  const repeat = form(); repeat.errors = { assignment_user: "invalid" };
  const {flow, requests, advance} = fixture(form(), [repeat, form("review")]);
  await flow.start(entry, device);
  await flow.submit({assignment_user: user});
  assert.equal(flow.state.error, "key_assignment_input_invalid");
  await flow.submit({assignment_user: user});
  advance();
  await flow.submit({assignment_confirm: true});
  assert.equal(flow.state.error, "key_assignment_expired");
  assert.equal(flow.state.options.length, 0);
  assert.deepEqual(requests.map(r => r.method), ["GET", "POST", "POST", "DELETE"]);
});

test("the production clock is used for a targeted preview without a custom clock", async () => {
  const flow = new KeyAssignmentFlow(async () => form(), () => {}, async () => open());
  await flow.start(entry, device);
  assert.equal(flow.state.step, "key_assignment_user");
  assert.ok(flow.deadline > performance.now());
  await flow.cancel();
});
