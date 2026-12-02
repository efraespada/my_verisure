import { test } from "node:test";
import assert from "node:assert/strict";
import { PanelController } from "./controller.js";

const device = {
  reference: "physical_demo",
  device_id: "ha-device",
  alias: "Example",
  actions: [
    "rename_device",
    "get_sensor_modes",
    "set_sensor_modes",
    "set_device_chime",
  ],
  settings: {},
};
const catalog = (id) => ({
  entries: [
    { entry_id: "one", title: "One", ready: true },
    { entry_id: "two", title: "Two", ready: true },
  ],
  selected: id
    ? { entry_id: id, reason: null, actions: ["get_comfort"], devices: [structuredClone(device)] }
    : null,
});

const weather = { devices: [], forecast: { currentTemp: 0, currentHum: 100 } };
async function comfortFixture() {
  const f = fixture();
  const original = f.controller.send;
  f.controller.send = async (msg) => {
    if (msg.type === "call_service" && msg.service === "get_comfort") {
      f.calls.push(msg);
      return { response: weather };
    }
    return original(msg);
  };
  await f.controller.select("one");
  return f;
}
test("Comfort reads use the explicit entry, normalize values and refresh only the local catalog", async () => {
  const { controller, calls } = await comfortFixture();
  await controller.readComfort();
  assert.deepEqual(calls[1], { type: "call_service", domain: "my_verisure", service: "get_comfort", service_data: { config_entry_id: "one" }, return_response: true });
  assert.equal(calls.length, 3);
  const observation = controller.comfortObservation();
  assert.equal(observation.state, "confirmed");
  assert.equal(observation.current.data.forecast.temperature, 0);
  assert(observation.current.observed_at > 0);
  assert.equal(observation.last_confirmed, null);
  assert.equal(controller.state.notice, "comfort_confirmed");
});
test("Comfort expiry and failed refresh preserve separately dated successful history", async () => {
  const { controller, calls } = await comfortFixture();
  let now = 0;
  controller.now = () => now;
  controller.wall = () => 1000;
  assert.equal(controller.comfortObservation().state, "unknown");
  await controller.readComfort();
  now = 299999;
  assert.equal(controller.comfortObservation().state, "confirmed");
  now = 300000;
  assert.equal(controller.comfortObservation().state, "stale");
  assert.equal(controller.comfortObservation().current, null);
  assert.equal(controller.comfortObservation().last_confirmed.observed_at, 1000);
  const original = controller.send;
  controller.send = async (msg) => { if (msg.type === "call_service") { calls.push(msg); throw Error("PRIVATE_BODY"); } return original(msg); };
  await controller.readComfort();
  assert.equal(controller.comfortObservation().state, "unconfirmed");
  assert.equal(controller.comfortObservation().last_confirmed.observed_at, 1000);
  assert.equal(controller.state.error, "comfort_unavailable");
  assert(!JSON.stringify(controller.state).includes("PRIVATE"));
  await controller.select("two");
  assert.equal(controller.comfortObservation().last_confirmed, null);
});
test("Comfort uses the public operation lock and prevents duplicate reads or selection changes", async () => {
  const { controller, calls } = await comfortFixture();
  const pending = deferred(), original = controller.send;
  controller.send = (msg) => msg.type === "call_service" ? (calls.push(msg), pending.promise) : original(msg);
  const task = controller.readComfort();
  assert.equal(controller.comfortObservation().state, "pending");
  await controller.readComfort();
  await controller.select("two");
  await controller.execute(device.reference, "rename_device", { alias: "Demo" });
  pending.resolve({ response: weather });
  await task;
  assert.equal(calls.filter(c=>c.type === "call_service").length, 1);
  assert.equal(controller.selection, "one");
});
test("Comfort permission, loading and disconnected guards issue no provider calls", async () => {
  const { controller, calls } = fixture();
  await controller.readComfort();
  await controller.select("one");
  controller.state.loading = true;
  await controller.readComfort();
  controller.state.loading = false;
  controller.state.selected.actions = [];
  await controller.readComfort();
  assert.equal(calls.length, 1);
  controller.dispose();
  await controller.readComfort();
  assert.equal(controller.comfortObservation().state, "unknown");
});
test("malformed Comfort capability projections cannot authorize a query", async () => {
  for (const change of [{ actions: "get_comfort" }, { actions: null }, { actions: {} }, { reason: undefined }, { reason: false }]) {
    const { controller, calls } = await comfortFixture();
    Object.assign(controller.state.selected, change);
    await controller.readComfort();
    assert.equal(calls.filter(c=>c.type === "call_service").length, 0);
    assert.equal(controller.comfortObservation().current, null);
  }
});
test("Comfort responses cannot publish after permission, selection or entry revocation", async () => {
  for (const mode of ["permission", "selection", "catalog_error"]) {
    const { controller } = await comfortFixture();
    const original = controller.send;
    controller.send = async (msg) => {
      if (msg.type === "my_verisure/management/catalog") {
        if (mode === "catalog_error") throw Error("PRIVATE");
        const result = catalog(msg.config_entry_id);
        if (mode === "permission") result.selected.reason = "management_disabled";
        return result;
      }
      const result = await original(msg);
      if (mode === "selection") controller.selection = "two";
      return result;
    };
    await controller.readComfort();
    assert.equal(controller.comfortObservation().current, null);
    assert.equal(controller.comfortObservation().last_confirmed, null);
  }
});
test("late Comfort successes and failures cannot reopen a disposed controller", async () => {
  for (const fail of [true, false]) {
    const { controller } = await comfortFixture();
    const pending = deferred(), original = controller.send;
    controller.send = (msg) => msg.type === "call_service" ? pending.promise : original(msg);
    const task = controller.readComfort();
    controller.dispose();
    if (fail) pending.reject(Error("PRIVATE")); else pending.resolve({ response: weather });
    await task;
    assert.equal(controller.comfortObservation().state, "unknown");
    assert.equal(controller.comfortObservation().current, null);
  }
});
test("malformed Comfort replies never become confirmed observations", async () => {
  for (const response of [undefined, null, [], {}, { outcome: "intervention_required" }]) {
    const { controller } = await comfortFixture();
    const original = controller.send;
    controller.send = (msg) => msg.type === "call_service" ? Promise.resolve(response === undefined ? undefined : { response }) : original(msg);
    await controller.readComfort();
    assert.equal(controller.comfortObservation().current, null);
    assert.equal(controller.state.error, "comfort_unavailable");
  }
});
const deferred = () => {
  let resolve, reject;
  const promise = new Promise((yes, no) => {
    resolve = yes;
    reject = no;
  });
  return { promise, resolve, reject };
};
function fixture() {
  const calls = [];
  const transport = async (msg) => {
    calls.push(msg);
    return msg.type === "call_service"
      ? {
          response:
            msg.service === "rename_device"
              ? { alias: msg.service_data.alias }
              : msg.service === "set_device_chime"
                ? { enabled: msg.service_data.enabled }
                : { partial_day: false, partial_night: true, total: true },
        }
      : catalog(msg.config_entry_id);
  };
  const controller = new PanelController(transport, () => {});
  return { controller, calls };
}

test("entry selection is explicit and catalog refresh cannot mutate", async () => {
  const { controller, calls } = fixture();
  await controller.refresh();
  assert.equal(controller.state.selected, null);
  assert.equal(calls.length, 1);
  await controller.select("one");
  assert.equal(controller.state.selected.entry_id, "one");
  assert(calls.every((c) => c.type === "my_verisure/management/catalog"));
});
test("a command uses the selected catalog device and refreshes once after confirmation", async () => {
  const { controller, calls } = fixture();
  await controller.select("one");
  await controller.execute(device.reference, "set_sensor_modes", {
    partial_day: false,
  });
  assert.deepEqual(calls[1], {
    type: "call_service",
    domain: "my_verisure",
    service: "set_sensor_modes",
    service_data: { device_id: "ha-device", partial_day: false },
    return_response: true,
  });
  assert.equal(calls.length, 3);
  assert.equal(controller.state.error, "");
  assert.equal(controller.state.busy, false);
});
test("duplicate submissions and installation changes are blocked while a command waits", async () => {
  const { controller, calls } = fixture();
  await controller.select("one");
  const pending = deferred();
  const original = controller.send;
  controller.send = (msg) =>
    msg.type === "call_service"
      ? (calls.push(msg), pending.promise)
      : original(msg);
  const command = controller.execute(device.reference, "rename_device", {
    alias: "Demo",
  });
  await controller.execute(device.reference, "rename_device", {
    alias: "Other",
  });
  await controller.select("two");
  assert.equal(calls.filter((c) => c.type === "call_service").length, 1);
  assert.equal(controller.state.selected.entry_id, "one");
  pending.resolve({ response: { alias: "Demo" } });
  await command;
  assert.equal(controller.state.busy, false);
});
test("late catalog replies cannot change installation selection", async () => {
  const { controller } = fixture();
  const first = deferred();
  const second = deferred();
  controller.send = (msg) =>
    msg.config_entry_id === "one" ? first.promise : second.promise;
  const a = controller.select("one");
  const b = controller.select("two");
  second.resolve(catalog("two"));
  await b;
  first.resolve(catalog("one"));
  await a;
  assert.equal(controller.state.selected.entry_id, "two");
});
test("an error reconciles locally without replay or echoing private error content", async () => {
  const { controller, calls } = fixture();
  await controller.select("one");
  const original = controller.send;
  controller.send = (msg) => {
    if (msg.type === "call_service") {
      calls.push(msg);
      throw Error("PRIVATE_BODY");
    }
    return original(msg);
  };
  await controller.execute(device.reference, "rename_device", {
    alias: "Demo",
  });
  assert.equal(calls.filter((c) => c.type === "call_service").length, 1);
  assert.equal(calls.length, 3);
  assert(controller.state.error);
  assert(!JSON.stringify(controller.state).includes("PRIVATE_BODY"));
});
test("intervention is visible without sending SMS or replaying the service", async () => {
  const { controller, calls } = fixture();
  await controller.select("one");
  const original = controller.send;
  controller.send = (msg) =>
    msg.type === "call_service"
      ? (calls.push(msg),
        Promise.resolve({
          response: {
            outcome: "intervention_required",
            reason: "sms_verification_required",
            action: "rename_device",
          },
        }))
      : original(msg);
  await controller.execute(device.reference, "rename_device", {
    alias: "Demo",
  });
  assert.equal(controller.state.notice, "intervention_required");
  assert.equal(calls.length, 3);
});
test("denied, unknown, foreign or malformed commands never reach HA", async () => {
  const { controller, calls } = fixture();
  await controller.select("one");
  for (const [ref, action, values] of [
    [device.reference, "arm_away", {}],
    ["foreign", "rename_device", { alias: "Demo" }],
    [device.reference, "rename_device", { alias: "_bad" }],
    [device.reference, "set_device_chime", { enabled: 1 }],
    [device.reference, "set_sensor_modes", { total: false }],
    [device.reference, "get_sensor_modes", { code: "private" }],
  ])
    await controller.execute(ref, action, values);
  controller.state.selected.devices[0].actions = [];
  await controller.execute(device.reference, "rename_device", {
    alias: "Demo",
  });
  assert.equal(calls.length, 1);
});
test("failed or mismatched catalog responses clear old controls", async () => {
  const { controller } = fixture();
  await controller.select("one");
  controller.send = async () => catalog("two");
  await controller.refresh();
  assert.equal(controller.state.selected, null);
  assert(controller.state.error);
});
test("disconnect ignores late replies and accepts no more commands", async () => {
  const { controller, calls } = fixture();
  await controller.select("one");
  const reply = deferred();
  controller.send = () => reply.promise;
  const load = controller.refresh();
  controller.dispose();
  reply.resolve(catalog("one"));
  await load;
  await controller.execute(device.reference, "rename_device", {
    alias: "Demo",
  });
  assert.equal(calls.length, 1);
  assert.equal(controller.state.selected, null);
});
test("all four confirmed result shapes preserve false and null", async () => {
  const { controller } = fixture();
  await controller.select("one");
  for (const [action, values] of [
    ["rename_device", { alias: "Demo" }],
    ["set_device_chime", { enabled: false }],
    ["set_sensor_modes", { partial_night: true }],
    ["get_sensor_modes", {}],
  ]) {
    await controller.execute(device.reference, action, values);
    assert.equal(controller.state.error, "");
    assert.equal(
      controller.state.notice,
      action === "get_sensor_modes" ? "read_confirmed" : "confirmed",
    );
  }
});
test("acknowledgements, malformed and mismatched results are never displayed as confirmed", async () => {
  const { controller } = fixture();
  await controller.select("one");
  const original = controller.send;
  for (const response of [
    null,
    [],
    { referenceId: "ACK" },
    { alias: "Other" },
    { alias: "Demo", private: "excluded" },
  ]) {
    controller.send = (msg) =>
      msg.type === "call_service"
        ? Promise.resolve({ response })
        : original(msg);
    await controller.execute(device.reference, "rename_device", {
      alias: "Demo",
    });
    assert.equal(controller.state.error, "unconfirmed");
    assert.equal(controller.state.notice, "");
  }
});
test("empty selection and disconnected refresh issue no unintended requests", async () => {
  const { controller, calls } = fixture();
  await controller.select("");
  assert.equal(controller.state.selected, null);
  controller.dispose();
  await controller.refresh();
  assert.equal(calls.length, 1);
});
test("malformed public commands and results fail closed across all controls", async () => {
  const { controller, calls } = fixture();
  await controller.select("one");
  controller.state.selected.devices[0].actions.push("unsupported");
  for (const [action, values] of [
    ["unsupported", {}],
    ["rename_device", null],
    ["rename_device", []],
    ["set_sensor_modes", {}],
    ["set_sensor_modes", { partial_day: 1 }],
    ["set_device_chime", {}],
    ["rename_device", { alias: "   " }],
  ])
    await controller.execute(device.reference, action, values);
  assert.equal(calls.length, 1);
  const original = controller.send;
  for (const [action, values, response, expected] of [
    [
      "get_sensor_modes",
      {},
      { partial_day: null, partial_night: null, total: null },
      "",
    ],
    [
      "get_sensor_modes",
      {},
      { partial_day: false, partial_night: true, total: false },
      "unconfirmed",
    ],
    [
      "get_sensor_modes",
      {},
      { partial_day: "invalid", partial_night: true, total: true },
      "unconfirmed",
    ],
    [
      "get_sensor_modes",
      {},
      { partial_day: false, partial_night: true, other: true },
      "unconfirmed",
    ],
    [
      "set_sensor_modes",
      { partial_day: true },
      { partial_day: false, partial_night: true, total: true },
      "unconfirmed",
    ],
    ["set_device_chime", { enabled: true }, { enabled: false }, "unconfirmed"],
  ]) {
    controller.send = (msg) =>
      msg.type === "call_service"
        ? Promise.resolve({ response })
        : original(msg);
    await controller.execute(device.reference, action, values);
    assert.equal(controller.state.error, expected);
  }
});
