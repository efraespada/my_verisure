import { test } from "node:test";
import assert from "node:assert/strict";

async function historyFixture() {
  const calls = [], payload = { instance_id: "a".repeat(32), sources: {} };
  const selected = { entry_id: "one", reason: null, actions: ["list_activity", "list_inbox", "get_inbox_counts"], history: payload };
  let receipt = 0;
  const send = async message => {
    calls.push(message);
    if (message.type === "my_verisure/management/catalog") return structuredClone({ entries: [{ entry_id: "one" }], selected });
    const values = message.service_data;
    let source, result, query, previous, position;
    if (message.service === "list_activity") {
      source = "activity"; previous = values.cursor ? payload.sources.activity.value : null;
      query = previous ? { ...previous.query, offset: previous.offset + previous.limit } : Object.fromEntries(Object.entries(values).filter(([key]) => key !== "config_entry_id"));
      position = query.offset;
      result = { items: [{ reference: String(position + 1).repeat(64), title: "Synthetic activity", kind: 31, signal_type: 31, actor: null, source: null,
        device_name: null, occurred_at: null, has_media: false, incident_reported: false }], offset: position, limit: query.limit, more_possible: true };
    } else if (message.service === "list_inbox") {
      source = "inbox_" + values.category; query = { category: values.category, page: values.page }; position = query.page;
      result = { category: values.category, page: values.page, pages: 0, items: [] };
    } else {
      source = "counts"; query = {}; result = { categories: [], reported_unread: 0 };
    }
    const value = { ...result, query };
    if (source !== "counts") Object.assign(value, { items: [...previous?.items ?? [], ...result.items], capped: false,
      pages_read: [...previous?.pages_read ?? [], { position, observed_at: 1000, added: result.items.length }] });
    payload.sources[source] = { state: "confirmed", value, observed_at: 1000, receipt: ++receipt, next_cursor: source === "activity" ? "c".repeat(64) : null,
      last_confirmed: { value, observed_at: 1000 } };
    return { response: { ...result, observation: { instance_id: payload.instance_id, source, receipt } } };
  };
  const controller = new PanelController(send, () => {}, () => 0, () => 1000);
  await controller.select("one");
  return { controller, calls, selected, payload, send };
}

test("private history reads and continuation use one service each and local-only reconciliation", async () => {
  const { controller, calls, payload } = await historyFixture();
  assert.equal(controller.history().sources.length, 4);
  await controller.readHistory("activity", { limit: 1 });
  assert.equal(controller.state.notice, "history_read_received");
  await controller.readHistory("activity", { cursor: payload.sources.activity.next_cursor });
  assert.equal(controller.state.notice, "history_read_received");
  assert.equal(controller.history().sources[0].observation.current.value.items.length, 2);
  const original = structuredClone(payload.sources.activity);
  for (const source of ["inbox_ALARM", "inbox_EVENT", "counts"]) await controller.readHistory(source, {});
  assert.deepEqual(payload.sources.activity, original);
  assert.equal(controller.state.notice, "history_read_received");
  assert.equal(calls.filter(message => message.type === "call_service").length, 5);
  assert.equal(calls.filter(message => message.type === "my_verisure/management/catalog").length, 6);
  controller.dispose(); assert.equal(controller.state.selected, null);
});

test("invalid busy and disposed history reads do not dispatch or retain draft contents", async () => {
  const { controller, calls } = await historyFixture();
  await controller.readHistory("activity", { groups: ["PRIVATE"] });
  assert.equal(controller.state.error, "history_read_required");
  controller.state.loading = true; await controller.readHistory("counts", {});
  controller.state.loading = false; controller.state.busy = true; await controller.readHistory("counts", {});
  controller.state.busy = false; controller.dispose(); await controller.readHistory("counts", {});
  assert.equal(calls.length, 1); assert(!JSON.stringify(controller.state).includes("PRIVATE"));
});

for (const outcome of ["failure", "malformed", "revoked", "challenge"]) test(`private history ${outcome} stops without a retry`, async () => {
  const { controller, calls, selected } = await historyFixture();
  controller.send = async message => {
    calls.push(message);
    if (message.type === "my_verisure/management/catalog") {
      if (outcome === "revoked") selected.actions = [];
      return structuredClone({ entries: [{ entry_id: "one" }], selected });
    }
    if (outcome === "failure") throw Error("PRIVATE");
    return { response: outcome === "challenge" ? { outcome: "intervention_required" } : {} };
  };
  await controller.readHistory("counts", {});
  assert.equal(calls.filter(message => message.type === "call_service").length, 1);
  assert.equal(controller.state.busy, false);
  assert.equal(outcome === "challenge" ? controller.state.notice : controller.state.error, outcome === "challenge" ? "history_intervention_required" : "history_unconfirmed");
  assert(!JSON.stringify(controller.state).includes("PRIVATE"));
});

for (const boundary of ["command", "refresh"]) test(`disposed history at ${boundary} does not publish late private data`, async () => {
  const { controller, send } = await historyFixture();
  let release, entered;
  const started = new Promise(resolve => entered = resolve);
  controller.send = message => {
    if ((boundary === "command") === (message.type === "call_service")) return new Promise(resolve => { release = () => resolve(send(message)); entered(); });
    return send(message);
  };
  const task = controller.readHistory("counts", {});
  await started;
  await controller.readHistory("counts", {});
  controller.dispose(); release(); await task;
  assert.equal(controller.state.selected, null);
});

test("queued history callbacks bind the clicked installation and runtime", async () => {
  const { controller, calls, payload } = await historyFixture();
  for (const scope of [{ entry: "other", instance: payload.instance_id }, { entry: "one", instance: "f".repeat(32) }])
    await controller.readHistory("counts", {}, scope);
  assert.equal(calls.length, 1);
  await controller.readHistory("counts", undefined, { entry: "one", instance: payload.instance_id });
  assert.equal(controller.state.notice, "history_read_received");
});

test("queued routine callbacks cannot use a matching preference from another installation", async () => {
  const { controller, calls, payload } = await routineFixture();
  await controller.manageRoutine("read", { source: "legacy" });
  const before = calls.length;
  for (const scope of [{ entry: "other", instance: payload.instance_id }, { entry: "one", instance: "f".repeat(32) }])
    await controller.manageRoutine("notify", { desired: true, expected: false, receipt: payload.notification_preference.receipt }, scope);
  assert.equal(calls.length, before);
  await controller.manageRoutine("notify", { desired: true, expected: false, receipt: payload.notification_preference.receipt }, { entry: "one", instance: payload.instance_id });
  assert.equal(controller.state.notice, "routine_saved");
});
import { PanelController } from "./controller.js";

const routineRow = { description: "Synthetic reminder", active: false, action: "PARCIAL", repeat: true, prenotification: false,
  startDate: "2028-02-29", endDate: null, days: "1000010", time: "20:30", onFly: false, cancel: false, postpone: false,
  postponeTime: null, reminder_ref: "a".repeat(64), reminder_state: "b".repeat(64) };
const routineCreation = { expected: "d".repeat(64), conditions: ["TOTAL", "PARCIAL"] };
const routineDeletion = { reminder_ref: routineRow.reminder_ref, expected: "e".repeat(64) };
const smartReview = { routine_ref: "e".repeat(64), routine_state: "f".repeat(64), active: false };
const weeklyProgram = { ...routineRow, action: "PERI", prenotification: true, program_ref: "e".repeat(64), program_state: "f".repeat(64) };
const weeklyProgramRoster = { state: "d".repeat(64), actions: ["PERI"] };
async function routineFixture() {
  const calls = [], payload = { instance_id: "a".repeat(32), sources: {}, notification_preference: {}, reminder_change: {}, smart_activation: {}, program_activation: {}, program_edit: {} };
  let sequence = 0;
  const observe = value => ({ state: "confirmed", value, observed_at: 1000, receipt: ++sequence, last_confirmed: null });
  const selected = id => ({ entries: [{ entry_id: "one", title: "One", ready: true }], selected: id ? {
    entry_id: id, reason: null, devices: [], actions: ["list_routines", "set_routine_notifications", "rename_reminder", "set_reminder_active", "set_reminder_schedule", "create_reminder", "delete_reminder", "activate_smart_routine", "set_program_active", "edit_program", "create_program", "delete_program"],
    routine_sources: ["smart", "legacy", "protect_me", "door_lock"], routines: structuredClone(payload),
  } : null });
  const send = async message => {
    calls.push(message);
    if (message.type === "my_verisure/management/catalog") return selected(message.config_entry_id);
    const values = message.service_data;
    if (message.service === "list_routines") {
      const source = values.variant;
      const items = { protect_me: [{ ...routineRow, deletion: routineDeletion }], legacy: [weeklyProgram] };
      const response = { items: items[source] ?? [], ...(["legacy", "protect_me"].includes(source) ? { legal: true } : {}) };
      if (source === "protect_me") response.creation = routineCreation;
      if (source === "legacy") response.program_roster = weeklyProgramRoster;
      if (source === "smart") Object.assign(response, { items: [{ active: false, smartRoutineType: "DAY", activation: smartReview }], legal: true });
      payload.sources[source] = observe(response);
      if (source === "legacy") { payload.notification_preference = observe(false); response.notify_only_failures = false; }
      return { response };
    }
    if (message.service === "set_routine_notifications") {
      payload.notification_preference = observe(values.only_failures);
      return { response: { notify_only_failures: values.only_failures, changed: true } };
    }
    if (message.service === "activate_smart_routine") {
      payload.sources.smart.state = "stale";
      const response = { ...smartReview, routine_state: "e".repeat(64), active: true, changed: true };
      payload.smart_activation = observe(response);
      return { response };
    }
    if (message.service === "set_program_active") {
      payload.sources.legacy.state = "stale";
      const response = { program_ref: values.program_ref, program_state: "b".repeat(64), active: values.active, changed: true };
      payload.program_activation = observe(response);
      return { response };
    }
    if (message.service === "edit_program") {
      payload.sources.legacy.state = "stale";
      const { config_entry_id, expected, ...definition } = values;
      const response = { ...definition, program_state: "b".repeat(64), changed: true };
      payload.program_edit = observe(response);
      return { response };
    }
    if (message.service === "create_program" || message.service === "delete_program") {
      payload.sources.legacy.state = "stale";
      if (message.service === "create_program") {
        const { expected, config_entry_id, ...definition } = values;
        const response = { ...definition, program_ref: "c".repeat(64), program_state: "b".repeat(64), active: false, created: true };
        payload.program_creation = observe(response);
        return { response };
      }
      const response = { program_ref: values.program_ref, program_state: values.expected, deleted: true, name: weeklyProgram.description };
      payload.program_deletion = observe(response);
      return { response };
    }
    payload.sources.protect_me.state = "stale";
    if (message.service === "delete_reminder") {
      const response = { deleted: true, reminder_ref: values.reminder_ref, deletion_state: values.expected, name: routineRow.description };
      payload.reminder_change = observe(response);
      return { response };
    }
    if (message.service === "create_reminder") {
      const { config_entry_id, expected, ...creation } = values;
      const response = { ...creation, created: true, active: false, reminder_ref: "e".repeat(64), reminder_state: "c".repeat(64) };
      payload.reminder_change = observe(response);
      return { response };
    }
    const change = message.service === "set_reminder_schedule"
      ? Object.fromEntries(["start_date", "end_date", "time", "days"].map(key => [key, values[key]]))
      : message.service === "set_reminder_active" ? { active: values.active } : { name: values.name };
    const response = { ...change, changed: true, reminder_state: "c".repeat(64) };
    payload.reminder_change = observe({ reminder_ref: values.reminder_ref, ...response });
    return { response };
  };
  const controller = new PanelController(send, () => {}, () => 0, () => 1000);
  await controller.select("one");
  return { controller, calls, payload, send, selected };
}

test("reminder activation uses one service intent and refreshes the local confirmation", async () => {
  const { controller, calls, payload } = await routineFixture();
  await controller.manageRoutine("read", { source: "protect_me" });
  const input = { reference: routineRow.reminder_ref, active: true, expected: routineRow.reminder_state,
    receipt: payload.sources.protect_me.receipt, confirm: true };
  const start = calls.length;
  await controller.manageRoutine("activation", input);
  assert.deepEqual(calls.slice(start), [
    { type: "call_service", domain: "my_verisure", service: "set_reminder_active", return_response: true,
      service_data: { config_entry_id: "one", reminder_ref: input.reference, active: true, expected: input.expected } },
    { type: "my_verisure/management/catalog", config_entry_id: "one" },
  ]);
  assert.equal(controller.state.notice, "routine_saved");
  assert.equal(controller.routines().change.current.value.active, true);
  await controller.manageRoutine("activation", input);
  assert.equal(controller.state.error, "routine_refresh_required");
  assert.equal(calls.length, start + 2);
});

test("reminder schedule dispatches only after review and confirms on refresh", async () => {
  const { controller, calls, payload } = await routineFixture();
  await controller.manageRoutine("read", { source: "protect_me" });
  const fields = { start_date: "2028-02-29", end_date: null, time: "18:45", days: "1010000" };
  const input = { reference: routineRow.reminder_ref, expected: routineRow.reminder_state,
    receipt: payload.sources.protect_me.receipt, confirm: true, ...fields };
  const start = calls.length;
  await controller.manageRoutine("schedule", { ...input, days: "0000000" });
  assert.equal(controller.state.error, "routine_invalid_schedule");
  assert.equal(calls.length, start);
  await controller.manageRoutine("schedule", input);
  assert.deepEqual(calls.slice(start), [
    { type: "call_service", domain: "my_verisure", service: "set_reminder_schedule", return_response: true,
      service_data: { config_entry_id: "one", reminder_ref: input.reference, expected: input.expected, ...fields } },
    { type: "my_verisure/management/catalog", config_entry_id: "one" },
  ]);
  assert.equal(controller.state.notice, "routine_saved");
  assert.equal(controller.routines().change.current.value.time, "18:45");
});

test("reminder creation shares the verified roster and stops duplicate dispatch", async () => {
  const { controller, calls, payload } = await routineFixture();
  await controller.manageRoutine("read", { source: "protect_me" });
  const fields = { name: "New synthetic reminder", condition: "PARCIAL", start_date: "2028-02-29", end_date: null, time: "18:45", days: "0100000" };
  const input = { ...fields, expected: routineCreation.expected, receipt: payload.sources.protect_me.receipt, confirm: true };
  const start = calls.length;
  await controller.manageRoutine("create", { ...input, days: "1000000" });
  assert.equal(controller.state.error, "routine_invalid_creation");
  assert.equal(calls.length, start);
  await controller.manageRoutine("create", input);
  assert.deepEqual(calls.slice(start), [
    { type: "call_service", domain: "my_verisure", service: "create_reminder", return_response: true,
      service_data: { config_entry_id: "one", expected: input.expected, ...fields } },
    { type: "my_verisure/management/catalog", config_entry_id: "one" },
  ]);
  assert.equal(controller.state.notice, "routine_saved");
  assert.equal(controller.routines().change.current.value.created, true);
  await controller.manageRoutine("create", input);
  assert.equal(calls.length, start + 2);
});

test("reminder deletion dispatches one reviewed service command and checks the named receipt", async () => {
  const { controller, calls, payload } = await routineFixture();
  await controller.manageRoutine("read", { source: "protect_me" });
  const input = { reference: routineDeletion.reminder_ref, expected: routineDeletion.expected,
    receipt: payload.sources.protect_me.receipt, confirm: true };
  const start = calls.length;
  await controller.manageRoutine("delete", { ...input, confirm: false });
  assert.equal(calls.length, start);
  await controller.manageRoutine("delete", input);
  assert.deepEqual(calls.slice(start), [
    { type: "call_service", domain: "my_verisure", service: "delete_reminder", return_response: true,
      service_data: { config_entry_id: "one", ...routineDeletion } },
    { type: "my_verisure/management/catalog", config_entry_id: "one" },
  ]);
  assert.equal(controller.state.notice, "routine_saved");
  assert.equal(controller.routines().change.current.value.name, routineRow.description);
  await controller.manageRoutine("delete", input);
  assert.equal(calls.length, start + 2);
});

test("Smart Routine activation dispatches once for a current reviewed group", async () => {
  const { controller, calls, payload } = await routineFixture();
  await controller.manageRoutine("read", { source: "smart" });
  const input = { reference: smartReview.routine_ref, expected: smartReview.routine_state, receipt: payload.sources.smart.receipt, confirm: true };
  const start = calls.length;
  await controller.manageRoutine("activate_smart", { ...input, confirm: false });
  assert.equal(calls.length, start);
  await controller.manageRoutine("activate_smart", input);
  assert.deepEqual(calls.slice(start), [
    { type: "call_service", domain: "my_verisure", service: "activate_smart_routine", return_response: true,
      service_data: { config_entry_id: "one", routine_ref: input.reference, expected: input.expected } },
    { type: "my_verisure/management/catalog", config_entry_id: "one" },
  ]);
  assert.equal(controller.state.notice, "routine_saved");
  assert.equal(controller.routines().smartActivation.current.value.active, true);
  await controller.manageRoutine("activate_smart", input);
  assert.equal(calls.length, start + 2);
});

test("weekly program activation uses one service and rejects duplicate submissions", async () => {
  const { controller, calls, payload } = await routineFixture();
  await controller.manageRoutine("read", { source: "legacy" });
  const input = { reference: weeklyProgram.program_ref, expected: weeklyProgram.program_state,
    receipt: payload.sources.legacy.receipt, confirm: true, active: true };
  const start = calls.length;
  await controller.manageRoutine("program_activation", { ...input, confirm: false });
  assert.equal(calls.length, start);
  await controller.manageRoutine("program_activation", input);
  assert.deepEqual(calls.slice(start), [
    { type: "call_service", domain: "my_verisure", service: "set_program_active", return_response: true,
      service_data: { config_entry_id: "one", program_ref: input.reference, expected: input.expected, active: true } },
    { type: "my_verisure/management/catalog", config_entry_id: "one" },
  ]);
  assert.equal(controller.state.notice, "routine_saved");
  assert.equal(controller.routines().programActivation.current.value.active, true);
  await controller.manageRoutine("program_activation", input);
  assert.equal(calls.length, start + 2);
});

test("weekly program editing sends one complete schedule and reconciles the result locally", async () => {
  const { controller, calls, payload } = await routineFixture();
  await controller.manageRoutine("read", { source: "legacy" });
  const definition = { name: "Edited synthetic program", start_date: "2028-03-01", end_date: null, time: "06:45", days: "1111111" };
  const input = { ...definition, reference: weeklyProgram.program_ref, expected: weeklyProgram.program_state,
    receipt: payload.sources.legacy.receipt, confirm: true };
  const start = calls.length;
  await controller.manageRoutine("edit_program", { ...input, confirm: false });
  assert.equal(calls.length, start);
  await controller.manageRoutine("edit_program", input);
  assert.deepEqual(calls.slice(start), [
    { type: "call_service", domain: "my_verisure", service: "edit_program", return_response: true,
      service_data: { config_entry_id: "one", program_ref: input.reference, expected: input.expected, ...definition } },
    { type: "my_verisure/management/catalog", config_entry_id: "one" },
  ]);
  assert.equal(controller.state.notice, "routine_saved");
  assert.equal(controller.routines().programEdit.current.value.time, definition.time);
  await controller.manageRoutine("edit_program", input);
  assert.equal(calls.length, start + 2);
});

test("weekly program membership requires a fresh review after each dispatched change", async () => {
  const { controller, calls, payload } = await routineFixture();
  await controller.manageRoutine("read", { source: "legacy" });
  const details = { name: "Synthetic creation", mode: "PERI", start_date: "2028-03-01",
    end_date: null, days: "0010000", time: "09:15" };
  const input = { ...details, receipt: payload.sources.legacy.receipt, confirm: true, roster: weeklyProgramRoster.state };
  const before = calls.length;
  await controller.manageRoutine("create_program", { ...input, confirm: false });
  assert.equal(calls.length, before);
  await controller.manageRoutine("create_program", input);
  assert.deepEqual(calls.slice(before), [
    { type: "call_service", domain: "my_verisure", service: "create_program", return_response: true,
      service_data: { config_entry_id: "one", expected: weeklyProgramRoster.state, ...details } },
    { type: "my_verisure/management/catalog", config_entry_id: "one" },
  ]);
  assert.equal(controller.routines().programCreation.current.value.active, false);
  await controller.manageRoutine("create_program", input);
  assert.equal(calls.length, before + 2);

  await controller.manageRoutine("read", { source: "legacy" });
  const remove = { receipt: payload.sources.legacy.receipt, confirm: true, roster: weeklyProgramRoster.state,
    reference: weeklyProgram.program_ref, expected: weeklyProgram.program_state };
  const second = calls.length;
  await controller.manageRoutine("delete_program", remove);
  assert.deepEqual(calls.slice(second), [
    { type: "call_service", domain: "my_verisure", service: "delete_program", return_response: true,
      service_data: { config_entry_id: "one", program_ref: remove.reference, expected: remove.expected, roster: remove.roster } },
    { type: "my_verisure/management/catalog", config_entry_id: "one" },
  ]);
  assert.equal(controller.state.notice, "routine_saved");
  assert.equal(controller.routines().programDeletion.current.value.name, weeklyProgram.description);
});

test("routine reads are explicit and edits use current shared receipts without extra provider reads", async () => {
  const { controller, calls, payload } = await routineFixture();
  assert.equal(controller.routines().sources.length, 4);
  assert.equal(calls.length, 1);
  for (const source of ["smart", "legacy", "protect_me", "door_lock"]) await controller.manageRoutine("read", { source });
  assert.equal(controller.state.notice, "routine_read_received");
  const before = structuredClone(payload.sources.legacy);
  await controller.manageRoutine("notify", { desired: true, expected: false, receipt: payload.notification_preference.receipt });
  assert.deepEqual(payload.sources.legacy, before);
  assert.equal(controller.state.notice, "routine_saved");
  await controller.manageRoutine("rename", { reference: routineRow.reminder_ref, name: "New name", expected: routineRow.reminder_state,
    receipt: payload.sources.protect_me.receipt, confirm: true });
  assert.equal(controller.state.notice, "routine_saved");
  assert.equal(payload.reminder_change.value.name, "New name");
  assert.equal(calls.filter(message => message.type === "call_service").length, 6);
  assert.equal(calls.filter(message => message.service === "list_routines").length, 4);
});

test("invalid, duplicate, unavailable and disposed routine work never dispatches", async () => {
  const { controller, calls } = await routineFixture();
  await controller.manageRoutine("rename", { name: "PRIVATE\n" });
  assert.equal(controller.state.error, "routine_refresh_required");
  controller.state.loading = true; await controller.manageRoutine("read", { source: "legacy" });
  controller.state.loading = false; controller.state.busy = true;
  await controller.manageRoutine("read", { source: "legacy" });
  controller.state.busy = false; controller.dispose();
  await controller.manageRoutine("read", { source: "legacy" });
  assert.equal(calls.length, 1);
  assert(!JSON.stringify(controller.state).includes("PRIVATE"));
});

for (const outcome of ["failure", "malformed", "revoked", "challenge"]) test(`routine ${outcome} ends without retry or optimistic data`, async () => {
  const { controller, calls, selected } = await routineFixture();
  controller.send = async message => {
    calls.push(message);
    if (message.type === "my_verisure/management/catalog") {
      const result = selected("one"); if (outcome === "revoked") result.selected.reason = "management_disabled";
      return result;
    }
    if (outcome === "failure") throw Error("PRIVATE");
    return { response: outcome === "challenge" ? { outcome: "intervention_required" } : { items: [] } };
  };
  await controller.manageRoutine("read", { source: "legacy" });
  assert.equal(controller.state.notice, outcome === "challenge" ? "routine_intervention_required" : "");
  assert.equal(controller.state.error, outcome === "challenge" ? "" : "routine_unconfirmed");
  assert.equal(calls.filter(message => message.type === "call_service").length, 1);
  assert(!JSON.stringify(controller.state).includes("PRIVATE"));
});

for (const phase of ["command", "refresh"]) test(`disposal during routine ${phase} discards a late result`, async () => {
  const { controller, calls, selected } = await routineFixture();
  const pending = deferred(); let entered;
  const arrived = new Promise(resolve => entered = resolve);
  controller.send = async message => {
    calls.push(message);
    if ((phase === "command") === (message.type === "call_service")) { entered(); return pending.promise; }
    return { response: { items: [] } };
  };
  const task = controller.manageRoutine("read", { source: "legacy" });
  await arrived;
  await controller.manageRoutine("read", { source: "legacy" });
  controller.dispose(); pending.resolve(phase === "command" ? { response: { items: [] } } : selected("one"));
  await task;
  assert.equal(controller.state.selected, null);
});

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
    ? { entry_id: id, reason: null, actions: ["get_comfort"], comfort_scope: "c".repeat(64), devices: [structuredClone(device)] }
    : null,
});

test("native entry routes select an explicit local catalog without provider commands", async () => {
  const { controller, calls } = fixture();
  await controller.setRoute("?config_entry_id=two");
  assert.equal(controller.selection, "two");
  assert.equal(controller.state.selected.entry_id, "two");
  assert.deepEqual(calls, [{ type: "my_verisure/management/catalog", config_entry_id: "two" }]);
  await controller.setRoute("?config_entry_id=two");
  assert.equal(calls.length, 1);
  await controller.setRoute("?config_entry_id=one&wifi_passphrase=PRIVATE");
  assert.equal(controller.selection, null);
  assert.equal(controller.state.selected, null);
  assert.equal(controller.state.error, "catalog_unavailable");
  assert(!JSON.stringify(controller.state).includes("PRIVATE"));
});

test("route changes wait for public/private work and never retain operation inputs", async () => {
  const { controller, calls } = fixture();
  await controller.setRoute("?config_entry_id=one", true);
  assert.equal(calls.length, 0);
  await controller.flushRoute(true);
  controller.state.loading = true;
  await controller.flushRoute();
  controller.state.loading = false;
  controller.state.busy = true;
  await controller.flushRoute();
  controller.state.busy = false;
  await controller.flushRoute();
  assert.equal(controller.selection, "one");
  await controller.flushRoute();
  assert.equal(calls.length, 1);
  await controller.setRoute("?config_entry_id=two", true);
  await controller.setRoute("");
  await controller.flushRoute();
  assert.equal(controller.selection, "one");
  controller.dispose();
  await controller.setRoute("?config_entry_id=two");
  await controller.flushRoute();
  assert.equal(calls.length, 1);
});

test("invalid route reconciliation cannot publish after disposal", async () => {
  const { controller } = fixture();
  const pending = deferred();
  controller.send = () => pending.promise;
  const task = controller.setRoute("?config_entry_id=");
  controller.dispose();
  pending.resolve(catalog(null));
  await task;
  assert.equal(controller.state.selected, null);
  assert.equal(controller.state.error, "");
});

const delayRef = "panel_" + "a".repeat(64);
const delayProgram = { entry_time_total: 30, exit_time_total: 60, entry_time_partial: 45, exit_time_partial: 90 };
async function delayFixture(kind = "legacy") {
  const calls = [];
  const current = kind === "legacy" ? { ...delayProgram } : { entry_time: 30, exit_time: 60 };
  const observe = value => ({ state: "confirmed", value, source: "panel_configuration", observed_at: 1000, last_confirmed: null });
  let observed = false;
  const row = () => ({ reference: delayRef, kind, partition_id: "P1", mode_id: "M1", partition_name: "Synthetic partition", mode_label: "Synthetic mode",
    settings: Object.fromEntries(Object.entries(current).map(([field, value]) => [field, observe(value)])) });
  const controller = new PanelController(async msg => {
    calls.push(msg);
    if (msg.type !== "call_service") {
      const result = catalog(msg.config_entry_id);
      result.selected.actions.push("get_entry_exit_delays", "set_entry_exit_delays", "set_partition_delays");
      result.selected.delay_write_options = { entry: [30, 45, 60], exit: [60, 90, 120] };
      result.selected.panel_delays = { kind, read: observed ? observe(1) : {}, resources: observed ? [row()] : [] };
      return result;
    }
    observed = true;
    if (msg.service !== "get_entry_exit_delays") for (const field of Object.keys(current)) current[field] = msg.service_data[field] ?? current[field];
    return { response: kind === "legacy" ? { ...current, ...(msg.service === "get_entry_exit_delays" ? { write_options: {} } : {}) }
      : msg.service === "get_entry_exit_delays" ? { partitions: [] } : { partition_id: "P1", mode_id: "M1", ...current } };
  }, () => {}, () => 0, () => 1000);
  await controller.select("one");
  return { controller, calls, current };
}

test("panel times use one explicit scoped read and one local reconciliation, then exact baseline edits", async () => {
  for (const kind of ["legacy", "partitioned"]) {
    const { controller, calls } = await delayFixture(kind);
    assert.equal(controller.panelDelays().resources.length, 0);
    await controller.readPanelDelays();
    assert.equal(controller.state.notice, "read_confirmed");
    assert.equal(calls.length, 3);
    assert.deepEqual(calls[1].service_data, { config_entry_id: "one" });
    const expected = kind === "legacy" ? delayProgram : { entry_time: 30, exit_time: 60 };
    await controller.editPanelDelay(delayRef, kind === "legacy" ? "entry_time_total" : "entry_time", "60", expected);
    assert.equal(controller.state.notice, "confirmed");
    assert.equal(calls.length, 5);
    assert.deepEqual(calls[3].service_data.expected, expected);
    assert.equal(calls[3].service_data.config_entry_id, "one");
    assert.equal(controller.panelDelays().resources[0].settings[kind === "legacy" ? "entry_time_total" : "entry_time"].value, 60);
  }
});

test("panel time guards reject denied, stale and incomplete changes without dispatch", async () => {
  const { controller, calls } = fixture();
  await controller.readPanelDelays();
  await controller.editPanelDelay(delayRef, "entry_time_total", "60", delayProgram);
  await controller.select("one");
  await controller.readPanelDelays();
  await controller.editPanelDelay(delayRef, "entry_time_total", "60", delayProgram);
  assert.equal(calls.length, 1);
  controller.state.loading = true;
  await controller.readPanelDelays();
  await controller.editPanelDelay(delayRef, "entry_time_total", "60", delayProgram);
  controller.state.loading = false;
  controller.dispose();
  await controller.readPanelDelays();
  await controller.editPanelDelay(delayRef, "entry_time_total", "60", delayProgram);
  assert.equal(calls.length, 1);
});

test("panel times share the public lock with edits, other reads and installation selection", async () => {
  const { controller, calls } = await delayFixture();
  const pending = deferred(), send = controller.send;
  controller.send = msg => msg.type === "call_service" ? (calls.push(msg), pending.promise) : send(msg);
  const task = controller.readPanelDelays();
  await controller.readPanelDelays();
  await controller.editPanelDelay(delayRef, "entry_time_total", "60", delayProgram);
  await controller.readComfort();
  await controller.select("two");
  assert.equal(controller.state.busy, true);
  pending.resolve({ response: {} });
  await task;
  assert.equal(calls.filter(msg => msg.type === "call_service").length, 1);
  assert.equal(controller.selection, "one");
  assert.equal(controller.state.error, "unconfirmed");
});

test("failed, malformed and challenged delay operations never replay or send SMS", async () => {
  for (const finish of ["failure", "malformed", "missing", "challenge", "scope", "denied"]) {
    const { controller, calls } = await delayFixture();
    const send = controller.send;
    controller.send = async msg => {
      if (msg.type !== "call_service") {
        const result = await send(msg);
        if (finish === "scope") result.selected.entry_id = "other";
        if (finish === "denied") result.selected.actions = [];
        return result;
      }
      calls.push(msg);
      if (finish === "failure") throw Error("PRIVATE");
      return finish === "missing" ? undefined : { response: finish === "challenge" ? { outcome: "intervention_required" } : {} };
    };
    await controller.readPanelDelays();
    assert.equal(calls.filter(msg => msg.type === "call_service").length, 1);
    assert.equal(calls.length, 3);
    assert.equal(controller.state.busy, false);
    assert.equal(controller.state.notice, finish === "challenge" ? "intervention_required" : "");
    assert.equal(controller.state.error, finish === "challenge" ? "" : "unconfirmed");
    assert(!JSON.stringify(controller.state).includes("PRIVATE"));
  }
});

test("late delay responses cannot publish after disposal or installation replacement", async () => {
  for (const when of ["service", "catalog", "selection"]) {
    const { controller, calls } = await delayFixture();
    const send = controller.send, pending = deferred(), entered = deferred();
    controller.send = msg => {
      if (msg.type === (when === "catalog" ? "my_verisure/management/catalog" : "call_service")) {
        calls.push(msg); entered.resolve(); return pending.promise;
      }
      return send(msg);
    };
    const task = controller.readPanelDelays();
    await entered.promise;
    if (when === "selection") controller.selection = "two";
    else controller.dispose();
    pending.resolve(when === "catalog" ? catalog("one") : { response: {} });
    await task;
    assert.notEqual(controller.state.notice, "read_confirmed");
  }
});

const weather = { devices: [], forecast: { currentTemp: 0, currentHum: 100 } };
const comfortBinding = "c".repeat(64);
const comfortHttp = (body = weather) => ({ ok: true, json: async () => ({ entry_id: "one", scope: comfortBinding, ...body }) });
async function comfortFixture() {
  const f = fixture();
  f.reads = [];
  f.controller.fetchAuth = async (...request) => { f.reads.push(request); return comfortHttp(); };
  await f.controller.select("one");
  return f;
}
test("Comfort uses a single private read and refreshes only the local catalog", async () => {
  const { controller, calls, reads } = await comfortFixture();
  await controller.readComfort();
  assert.deepEqual(reads, [["/api/my_verisure/comfort/one", { method: "POST", cache: "no-store", redirect: "error",
    headers: { "X-My-Verisure-Scope": comfortBinding } }]]);
  assert.equal(calls.length, 2);
  assert(calls.every(message => message.type === "my_verisure/management/catalog"));
  const observation = controller.comfortObservation();
  assert.equal(observation.state, "confirmed");
  assert.equal(observation.current.data.forecast.temperature, 0);
  assert(observation.current.observed_at > 0);
  assert.equal(observation.last_confirmed, null);
  assert.equal(controller.state.notice, "comfort_confirmed");
});
test("Comfort expiry and failed refresh preserve separately dated successful history", async () => {
  const { controller } = await comfortFixture();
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
  controller.fetchAuth = async () => { throw Error("PRIVATE_BODY"); };
  await controller.readComfort();
  assert.equal(controller.comfortObservation().state, "unconfirmed");
  assert.equal(controller.comfortObservation().last_confirmed.observed_at, 1000);
  assert.equal(controller.state.error, "comfort_unavailable");
  assert(!JSON.stringify(controller.state).includes("PRIVATE"));
  await controller.select("two");
  assert.equal(controller.comfortObservation().last_confirmed, null);
});
test("Comfort uses the operation lock and prevents duplicate reads or selection changes", async () => {
  const { controller, reads } = await comfortFixture();
  const pending = deferred();
  controller.fetchAuth = (...request) => { reads.push(request); return pending.promise; };
  const task = controller.readComfort();
  assert.equal(controller.comfortObservation().state, "pending");
  await controller.readComfort();
  await controller.select("two");
  await controller.execute(device.reference, "rename_device", { alias: "Demo" });
  pending.resolve(comfortHttp());
  await task;
  assert.equal(reads.length, 1);
  assert.equal(controller.selection, "one");
});
test("Comfort permission, loading and disconnected guards issue no private calls", async () => {
  const { controller, reads } = await comfortFixture();
  controller.state.loading = true;
  await controller.readComfort();
  controller.state.loading = false;
  controller.state.selected.comfort_scope = null;
  await controller.readComfort();
  controller.dispose();
  await controller.readComfort();
  assert.equal(reads.length, 0);
  assert.equal(controller.comfortObservation().state, "unknown");
});
test("Comfort scope must be a complete entry and binding", async () => {
  for (const change of [{ comfort_scope: undefined }, { comfort_scope: "bad" }, { entry_id: false }]) {
    const { controller, reads } = await comfortFixture();
    Object.assign(controller.state.selected, change);
    await controller.readComfort();
    assert.equal(reads.length, 0);
    assert.equal(controller.comfortObservation().current, null);
  }
});
test("Comfort responses cannot publish after permission, session or entry revocation", async () => {
  for (const mode of ["permission", "session", "selection", "catalog_error"]) {
    const { controller } = await comfortFixture();
    controller.send = async (msg) => {
      if (mode === "catalog_error") throw Error("PRIVATE");
      const result = catalog(msg.config_entry_id);
      if (mode === "permission") result.selected.comfort_scope = null;
      if (mode === "session") result.selected.comfort_scope = "d".repeat(64);
      return result;
    };
    controller.fetchAuth = async () => {
      if (mode === "selection") controller.selection = "two";
      return comfortHttp();
    };
    await controller.readComfort();
    assert.equal(controller.comfortObservation().current, null);
    assert.equal(controller.comfortObservation().last_confirmed, null);
  }
});
test("late Comfort successes and failures cannot reopen a closed private view", async () => {
  for (const fail of [true, false]) {
    for (const disconnect of [true, false]) {
      const { controller } = await comfortFixture();
      const pending = deferred();
      controller.fetchAuth = () => pending.promise;
      const task = controller.readComfort();
      if (disconnect) controller.dispose(); else controller.clearComfort();
      if (fail) pending.reject(Error("PRIVATE")); else pending.resolve(comfortHttp());
      await task;
      assert.equal(controller.comfortObservation().state, "unknown");
      assert.equal(controller.comfortObservation().current, null);
    }
  }
});
test("Comfort rejects unrelated or malformed private data and stops for verification or a pause", async () => {
  const cases = [
    [{ ok: true, json: async () => ({}) }, "comfort_unavailable"],
    [comfortHttp({ ...weather, scope: "d".repeat(64) }), "comfort_unavailable"],
    [comfortHttp({ ...weather, entry_id: "two" }), "comfort_unavailable"],
    [comfortHttp({ forecast: null, devices: null }), "comfort_unavailable"],
    ...[[409, "comfort_verification"], [503, "comfort_paused"], [404, "comfort_unavailable"]]
      .map(([status, error]) => [{ ok: false, status }, error]),
  ];
  for (const [response, error] of cases) {
    const { controller, calls } = await comfortFixture();
    let requests = 0;
    controller.fetchAuth = async () => { requests++; return response; };
    await controller.readComfort();
    assert.equal(controller.comfortObservation().current, null);
    assert.equal(controller.state.error, error);
    assert.equal(requests, 1);
    assert(calls.every(message => message.type === "my_verisure/management/catalog"));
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
