import assert from "node:assert/strict";
import test from "node:test";
import { KeyTrackingFlow } from "./key-tracking-flow.js";

const entry = "synthetic-entry", device = "1".repeat(32);
const alias = "Invented <key>";
const open = () => ({ type: "form", handler: "my_verisure", flow_id: "tracking-flow" });
const abort = reason => ({ ...open(), type: "abort", reason });
const bool = (name, value) => ({name, type:"boolean", default:value});
const reviewFields = (legacy, controlled) => [...(legacy ? [bool("controlled", controlled)] : []), bool("email", false), bool("push", true), bool("tracking_confirm", false)];
const phoneField = () => ({name: "phone_id", selector: {select: {options: [{value: "1", label: "••••18"}]}}});
const codeField = () => ({name: "otp_code", selector: {text: {type: "password"}}});
const form = (step = "review", legacy = true, controlled = true) => ({...open(), step_id: "key_tracking_" + step,
  data_schema: step === "review" ? reviewFields(legacy, controlled) : step.endsWith("phone") ? [phoneField()] : [codeField()],
  description_placeholders: {snapshot: JSON.stringify([alias, controlled, false, true])}, errors: {}});
const edit = { controlled: true, email: true, push: true, tracking_confirm: true };
const channelEdit = { email: true, push: true, tracking_confirm: true };

function fixture(first = form(), replies = []) {
  let time = 0;
  const requests = [], opens = [];
  const flow = new KeyTrackingFlow(async (method, path, input) => {
    requests.push({method, path, input});
    if (method === "GET") return first;
    if (method === "POST") return replies.shift();
  }, () => {}, async (targetEntry, id) => { opens.push([targetEntry, id]); return open(); }, () => time);
  return {flow, requests, opens, advance: () => {time += 300000;}};
}

test("primary and follow-up verification use distinct steps and exact one-stage inputs", async () => {
  const {flow, requests, opens} = fixture(form(), [form("phone"), form("verify"), form("followup_phone"), form("followup_verify"), abort("key_tracking_saved")]);
  await flow.start(entry, device);
  assert.deepEqual(opens, [[entry, device]]);
  assert.equal(flow.state.alias, alias);
  for (const invalid of [{}, {...edit, tracking_confirm:false}, {...edit, push:1}, {...edit, email:false}, {...edit, controlled:false}]) {
    await flow.submit(invalid);
    assert.equal(flow.state.error,"key_tracking_input_invalid");
  }
  await flow.submit(edit, {entry, generation:flow.generation, step:"old"});
  await flow.submit(edit);
  assert.equal(flow.state.primaryAccepted, false);
  await flow.submit({otp_code:"012345"});
  await flow.submit({phone_id:"3"});
  assert.deepEqual(flow.state.options, [["1","••••18"]]);
  await flow.submit({phone_id:"1"});
  assert.equal(flow.state.notice,"key_tracking_sms_sent");
  for (const invalid of [{},{otp_code:123456},{otp_code:"short"}]) await flow.submit(invalid);
  await flow.submit({otp_code:"012345"});
  assert.equal(flow.state.primaryAccepted, true);
  await flow.submit({phone_id:"1"});
  assert.equal(flow.state.notice,"key_tracking_followup_sms_sent");
  await flow.submit({otp_code:"098765"});
  assert.equal(flow.state.notice,"key_tracking_saved");
  assert.equal(flow.state.settings,null);
  assert.deepEqual(requests.map(call => call.input), [undefined, edit, {phone_id:"1"}, {otp_code:"012345"}, {phone_id:"1"}, {otp_code:"098765"}]);
});

test("partitioned edits keep the original tracking flag and success requires a submitted stage", async () => {
  const {flow} = fixture(form("review", false), [abort("key_tracking_saved")]);
  await flow.start(entry, device);
  assert.deepEqual(flow.state.editable,["email","push"]);
  await flow.submit(edit);
  assert.equal(flow.state.error,"key_tracking_input_invalid");
  await flow.submit(channelEdit);
  assert.equal(flow.state.notice,"key_tracking_saved");
  const before = fixture(abort("key_tracking_saved")).flow;
  await before.start(entry, device);
  assert.equal(before.state.error,"key_tracking_unconfirmed");
});

test("follow-up cancellation and expiry retain notice of the accepted primary change", async () => {
  for (const event of ["cancel", "expiry", "invalid", "partial"]) {
    const response = event === "invalid" ? form("phone") : event === "partial" ? abort("key_tracking_partial") : form("followup_verify");
    const {flow, advance, requests} = fixture(form(), [form("followup_phone"), response]);
    await flow.start(entry, device);
    await flow.submit(edit);
    assert.equal(flow.state.primaryAccepted,true);
    if (event === "cancel") await flow.cancel();
    else if (event === "expiry") { advance(); await flow.tick(); }
    else await flow.submit({phone_id:"1"});
    assert.equal(flow.state.error,"key_tracking_partial");
    assert.equal(flow.state.alias,null);
    if (event !== "partial") assert.equal(requests.at(-1).method,"DELETE");
  }
});

test("schema, values, fields and phases fail closed before private data is shown", async () => {
  const invalid = [r => r.type = "menu", r => r.step_id = "key_tracking_phone", r => r.data_schema = null,
    r => delete r.description_placeholders, r => r.description_placeholders.snapshot="a".repeat(1025),
    r => r.description_placeholders.snapshot="null", r => r.description_placeholders.snapshot="[]",
    r => r.description_placeholders.snapshot=JSON.stringify([1,true,false,true]),
    r => r.description_placeholders.snapshot=JSON.stringify(["",true,false,true]),
    r => r.description_placeholders.snapshot=JSON.stringify(["x".repeat(129),true,false,true]),
    r => r.description_placeholders.snapshot=JSON.stringify([alias,1,false,true]),
    r => {r.data_schema=reviewFields(false,false);r.description_placeholders.snapshot=JSON.stringify([alias,false,false,true]);},
    r => r.data_schema.pop(), r => r.data_schema = [], r => r.data_schema[0] = null,
    r => r.data_schema[0].name="unrelated", r => r.data_schema[0].type="text", r => r.data_schema[0].default=false,
    r => r.data_schema[1].name=r.data_schema[0].name];
  for (const change of invalid) {
    const response = form(); change(response);
    const {flow} = fixture(response);
    await flow.start(entry, device);
    assert.equal(flow.state.error,"key_tracking_unconfirmed");
    assert.equal(flow.state.alias,null);
  }
  const invalidPhones = [f => f.data_schema=[], f => f.data_schema=[null], f => f.data_schema[0].name="extra",
    f => f.data_schema[0].selector=null, f => f.data_schema[0].selector.select.options=[],
    f => f.data_schema[0].selector.select.options=Array(17).fill({}), f => f.data_schema[0].selector.select.options[0].extra=1,
    f => f.data_schema[0].selector.select.options[0].value=1, f => f.data_schema[0].selector.select.options[0].value="999",
    f => f.data_schema[0].selector.select.options.push({value:"1",label:"••••23"}),
    f => f.data_schema[0].selector.select.options[0].label=1, f => f.data_schema[0].selector.select.options[0].label="012345"];
  for (const change of invalidPhones) {
    const response=form("phone"); change(response);
    const {flow}=fixture(form(),[response]);
    await flow.start(entry, device);
    await flow.submit(edit);
    assert.equal(flow.state.error,"key_tracking_unconfirmed");
  }
  for (const field of [{name:"different",selector:{text:{type:"password"}}},{name:"otp_code",selector:{text:{type:"text"}}}]) {
    const response=form("verify");response.data_schema=[field];
    const {flow}=fixture(form(),[form("phone"),response]);
    await flow.start(entry, device);
    await flow.submit(edit);
    await flow.submit({phone_id:"1"});
    assert.equal(flow.state.error,"key_tracking_unconfirmed");
  }
});

test("rendering a validation error keeps the fixed review; a form repeating without errors closes", async () => {
  const repeated = form(); repeated.errors = {base:"invalid"};
  const {flow} = fixture(form(), [repeated, form()]);
  await flow.start(entry, device);
  await flow.submit({...edit, controlled:false, email:false});
  assert.equal(flow.state.step,"key_tracking_review");
  assert.equal(flow.state.error,"key_tracking_input_invalid");
  await flow.submit(edit);
  assert.equal(flow.state.error,"key_tracking_unconfirmed");
  const productionClock = new KeyTrackingFlow(async () => form("review", true, false), () => {}, async () => open());
  await productionClock.start(entry, device);
  assert.equal(productionClock.state.settings.controlled,false);
  await productionClock.cancel();
});
