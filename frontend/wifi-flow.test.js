import { test } from "node:test";
import assert from "node:assert/strict";
import { WifiFlow } from "./wifi-flow.js";

const root = "config/config_entries/flow";
const values = { wifi_ssid: "Synthetic network", wifi_passphrase: "synthetic-passphrase", wifi_confirm: true };
const form = (step = "alarm_wifi", patch = {}) => ({ type: "form", handler: "my_verisure", flow_id: "owned", step_id: step, errors: {},
  data_schema: step === "wifi_status" ? [] : [{ name: "wifi_ssid" }, { name: "wifi_passphrase", selector: { text: { type: "password" } } }, { name: "wifi_confirm" }],
  ...(step === "wifi_status" ? { description_placeholders: { ssid: "Synthetic network" } } : {}), ...patch });
const menu = patch => ({ type: "menu", handler: "my_verisure", flow_id: "owned", step_id: "installation_management", menu_options: ["alarm_wifi", "wifi_status"], ...patch });
const abort = reason => ({ type: "abort", handler: "my_verisure", flow_id: "owned", reason });
const deferred = () => { let resolve, reject; const promise = new Promise((a, b) => { resolve = a; reject = b; }); return { promise, resolve, reject }; };
function fixture(replies = [menu(), form()]) {
  const calls = [], queue = [...replies];
  let now = 0, changes = 0;
  const controller = new WifiFlow(async (...args) => { calls.push(args); return args[0] === "DELETE" ? {} : queue.shift(); }, () => { changes++; }, () => now);
  return { controller, calls, queue, setTime: value => { now = value; }, changes: () => changes };
}

test("private Wi-Fi read/change use only the selected entry and owned REST flow", async () => {
  for (const mode of ["change", "read"]) {
    const f = fixture([menu(), form(mode === "read" ? "wifi_status" : "alarm_wifi"), abort("reconfigure_successful")]);
    await f.controller.start("entry-one", mode);
    assert.deepEqual(f.calls[0], ["POST", root, { handler: "my_verisure", entry_id: "entry-one" }]);
    assert.deepEqual(f.calls[1], ["POST", root + "/owned", { next_step_id: mode === "read" ? "wifi_status" : "alarm_wifi" }]);
    if (mode === "read") {
      assert.equal(f.controller.state.ssid, "Synthetic network");
      assert.equal(f.controller.state.notice, "wifi_read_received");
      await f.controller.submit(values);
      assert.equal(f.calls.length, 2);
      await f.controller.cancel();
    } else {
      await f.controller.submit(values);
      assert.equal(f.controller.state.notice, "wifi_confirmed");
      assert.equal(f.controller.state.entryId, null);
      assert.equal(f.calls[2][2], values);
    }
    assert(!JSON.stringify(f.controller.state).includes("synthetic-passphrase"));
    assert(f.changes() > 0);
  }
  const f = fixture([form("reconfigure"), abort("reconfigure_successful")]);
  await f.controller.start("entry-one", "change");
  await f.controller.submit(values);
  assert.equal(f.controller.state.notice, "wifi_confirmed");
  const defaultClock = new WifiFlow(async () => {}, () => {});
  assert(defaultClock.now() >= 0);
});

test("network names decode only the canonical native Markdown escaping", async () => {
  const f = fixture([menu(), form("wifi_status", { description_placeholders: { ssid: String.raw`\[test\]\(https://bad\.test\)` } })]);
  await f.controller.start("entry-one", "read");
  assert.equal(f.controller.state.ssid, "[test](https://bad.test)");
  await f.controller.cancel();
  assert.equal(f.controller.state.ssid, null);
  for (const name of [null, "x".repeat(257), "line\nbreak", "", "x".repeat(33), "_unescaped_", String.raw`bad\q`]) {
    const f = fixture([menu(), form("wifi_status", { description_placeholders: { ssid: name } })]);
    await f.controller.start("entry-one", "read");
    assert.equal(f.controller.state.error, "wifi_unconfirmed");
    assert.equal(f.controller.state.ssid, null);
  }
});

test("invalid starts, duplicate starts, pending writes and absent steps issue no extra request", async () => {
  const f = fixture();
  for (const id of [null, "", "x".repeat(129), "bad id"]) await f.controller.start(id, "change");
  await f.controller.start("entry-one", "PRIVATE");
  await f.controller.submit(values);
  assert.equal(f.calls.length, 0);
  await f.controller.start("entry-one", "change");
  await f.controller.start("entry-two", "read");
  const pending = deferred(), send = f.controller.request;
  f.controller.request = (...args) => args[0] === "POST" ? (f.calls.push(args), pending.promise) : send(...args);
  const first = f.controller.submit(values);
  await f.controller.submit(values);
  assert.equal(f.calls.length, 3);
  pending.resolve(abort("reconfigure_successful"));
  await first;
  await f.controller.dispose();
  await f.controller.start("entry-one", "change");
  await f.controller.submit(values);
  assert.equal(f.calls.length, 3);
});

test("typed, bounded credentials and explicit confirmation are checked before transport", async () => {
  const f = fixture([form()]);
  await f.controller.start("entry-one", "change");
  for (const value of [null, [], {}, { ...values, extra: true }, { ...values, wifi_confirm: false }, { ...values, wifi_ssid: " " },
    { ...values, wifi_ssid: true }, { ...values, wifi_ssid: "é".repeat(17) }, { ...values, wifi_passphrase: true },
    { ...values, wifi_passphrase: "short" }, { ...values, wifi_passphrase: "g".repeat(64) }, { ...values, wifi_passphrase: "not\nallowed" }]) {
    await f.controller.submit(value);
    assert.equal(f.controller.state.error, "wifi_input_invalid");
  }
  assert.equal(f.calls.length, 1);
  f.queue.push(abort("reconfigure_successful"));
  await f.controller.submit({ ...values, wifi_passphrase: "0a".repeat(32) });
  assert.equal(f.controller.state.notice, "wifi_confirmed");
});

test("server input errors retain only safe form metadata and the original deadline", async () => {
  const f = fixture([form(), form("alarm_wifi", { errors: { base: "PRIVATE_ERROR" } }), abort("reconfigure_successful")]);
  await f.controller.start("entry-one", "change");
  f.setTime(100000);
  await f.controller.submit(values);
  assert.equal(f.controller.state.error, "wifi_input_invalid");
  assert.equal(f.controller.deadline, 300000);
  assert(!JSON.stringify(f.controller.state).includes("PRIVATE"));
  await f.controller.submit(values);
  assert.equal(f.controller.state.notice, "wifi_confirmed");
});

test("only known Wi-Fi outcomes produce fixed messages; premature success is not confirmation", async () => {
  for (const [reason, expected] of [["management_disabled", "management_disabled"], ["management_unavailable", "wifi_unavailable"],
    ["wifi_installation_unavailable", "wifi_unavailable"], ["wifi_form_expired", "wifi_expired"], ["wifi_provider_blocked", "wifi_paused"],
    ["wifi_read_unconfirmed", "wifi_unconfirmed"], ["wifi_change_unconfirmed", "wifi_unconfirmed"], ["PRIVATE", "wifi_unconfirmed"], ["reconfigure_successful", "wifi_unconfirmed"]]) {
    const f = fixture([abort(reason)]);
    await f.controller.start("entry-one", "change");
    assert.equal(f.controller.state.error, expected);
    assert.equal(f.controller.state.notice, "");
    assert.equal(f.calls.length, 1);
  }
});

test("foreign handlers, IDs, menus, schemas and private fields fail closed without adopting another flow", async () => {
  for (const response of [null, [], { ...form(), handler: "foreign" }, { ...form(), flow_id: "bad id" }, menu({ step_id: "other" }),
    menu({ menu_options: [] }), menu({ menu_options: null }), form("key_rename_verify"), form("alarm_wifi", { data_schema: null }),
    form("alarm_wifi", { data_schema: [] }), form("alarm_wifi", { data_schema: [{ name: "wifi_ssid" }, { name: "wifi_passphrase" }, { name: "wifi_confirm" }] })]) {
    const f = fixture([response]);
    await f.controller.start("entry-one", "change");
    assert.equal(f.controller.state.error, "wifi_unconfirmed");
    assert.equal(f.controller.state.entryId, null);
  }
  for (const response of [form("wifi_status"), form("alarm_wifi", { flow_id: "foreign" }), form(), { ...form(), type: "external" }]) {
    const f = fixture([form(), response]);
    await f.controller.start("entry-one", "change");
    await f.controller.submit(values);
    assert.equal(f.controller.state.error, "wifi_unconfirmed");
    assert.equal(f.calls.at(-1)[1], root + "/owned");
  }
  const f = fixture([menu(), form("reconfigure"), form("alarm_wifi", { errors: { base: true } })]);
  await f.controller.start("entry-one", "change");
  await f.controller.submit(values);
  assert.equal(f.controller.state.error, "wifi_unconfirmed");
});

test("private read accepts only its exact empty form and bounded named placeholder", async () => {
  for (const patch of [{ step_id: "alarm_wifi" }, { data_schema: [{ name: "PRIVATE" }] }, { errors: { base: true } },
    { description_placeholders: null }, { description_placeholders: { ssid: "test", secret: "PRIVATE" } }]) {
    const f = fixture([menu(), form("wifi_status", patch)]);
    await f.controller.start("entry-one", "read");
    assert.equal(f.controller.state.error, "wifi_unconfirmed");
  }
});

test("cancel and disconnect discard names and own only their flow, including late start replies", async () => {
  const f = fixture(), pending = deferred(), send = f.controller.request;
  f.controller.request = (...args) => args[1] === root ? pending.promise : send(...args);
  const start = f.controller.start("entry-one", "read");
  await f.controller.cancel();
  pending.resolve(menu());
  await start;
  assert.deepEqual(f.calls, [["DELETE", root + "/owned"]]);
  const g = fixture([menu()]), second = deferred(), original = g.controller.request;
  g.controller.request = (...args) => args[2]?.next_step_id ? second.promise : original(...args);
  const task = g.controller.start("entry-one", "read");
  await Promise.resolve();
  await g.controller.dispose();
  second.resolve(form("wifi_status"));
  await task;
  assert.equal(g.controller.state.ssid, null);
  assert.equal(g.controller.state.entryId, null);
});

test("request/deletion failures and late submitted responses cannot replay or publish credentials", async () => {
  const f = fixture([form()]);
  await f.controller.start("entry-one", "change");
  const pending = deferred();
  f.controller.request = (...args) => args[0] === "DELETE" ? Promise.reject(Error("PRIVATE")) : pending.promise;
  const task = f.controller.submit(values);
  await f.controller.dispose();
  pending.resolve(abort("reconfigure_successful"));
  await task;
  assert.equal(f.controller.state.notice, "");
  assert.equal(f.controller.state.entryId, null);
  const g = fixture([form()]);
  await g.controller.start("entry-one", "change");
  g.controller.request = async () => { throw Error("PRIVATE"); };
  await g.controller.submit(values);
  assert.equal(g.controller.state.error, "wifi_unconfirmed");
  const h = fixture(); h.controller.request = g.controller.request;
  await h.controller.start("entry-one", "read");
  assert.equal(h.controller.state.error, "wifi_unconfirmed");
});

test("five-minute expiry clears private observations and blocks a late save", async () => {
  const f = fixture([form()]);
  assert.equal(await f.controller.tick(), false);
  await f.controller.start("entry-one", "change");
  f.setTime(299999);
  assert.equal(await f.controller.tick(), false);
  f.setTime(300000);
  await f.controller.submit(values);
  assert.equal(f.controller.state.error, "wifi_expired");
  assert.equal(f.calls.length, 2);
  const g = fixture([menu(), form("wifi_status")]);
  await g.controller.start("entry-one", "read");
  g.setTime(300000);
  assert.equal(await g.controller.tick(), true);
  assert.equal(g.controller.state.ssid, null);
});
