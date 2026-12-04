import { test } from "node:test";
import assert from "node:assert/strict";
import { routineModel, routineIntent, routineConfirmed, weekdays, calendarDate } from "./routines.js";

const instance = "a".repeat(32), reference = "b".repeat(64), digest = "c".repeat(64);
const row = () => ({ description: "Synthetic [reminder]", active: false, action: "PARCIAL", repeat: true,
  prenotification: false, startDate: "2028-02-29", endDate: null, days: "1000010", time: "20:30",
  onFly: false, cancel: false, postpone: false, postponeTime: null, reminder_ref: reference, reminder_state: digest });
const observed = (value, receipt = 2) => ({ state: "confirmed", value, observed_at: 1000, receipt, last_confirmed: null });
export function selected() {
  return { entry_id: "one", reason: null, actions: ["list_routines", "set_routine_notifications", "rename_reminder", "set_reminder_active", "create_reminder", "delete_reminder", "activate_smart_routine", "set_program_active", "edit_program", "create_program", "delete_program", "set_reminder_schedule"],
    routine_sources: ["smart", "legacy", "protect_me", "door_lock"], routines: { instance_id: instance,
      sources: { legacy: observed({ items: [], legal: true }), protect_me: observed({ items: [row()], legal: true }) },
      notification_preference: observed(false), reminder_change: {} } };
}

test("each source preserves false, empty, dates and separately dated history", () => {
  const view = selected();
  const model = routineModel(view, 1000);
  assert.equal(model.sources.length, 4);
  assert.equal(model.preference.current.value, false);
  assert.deepEqual(model.sources.find(x => x.source === "legacy").observation.current.value, { items: [], legal: true });
  const reminder = model.sources.find(x => x.source === "protect_me").observation.current.value.items[0];
  assert.equal(reminder.active, false);
  assert.deepEqual(weekdays(reminder.days), [0, 5]);
  assert.equal(calendarDate("2028-02-29T00:00:00.000Z"), "2028-02-29");
  assert.equal(calendarDate("2027-02-29"), null);
  assert.equal(calendarDate("0000-01-01"), null);
  assert.equal(weekdays([]), null);
  assert.deepEqual(weekdays("0000000"), []);
  view.routines.sources.legacy.last_confirmed = { value: { items: [], legal: false }, observed_at: 900 };
  const expired = routineModel(view, 1300).sources.find(x => x.source === "legacy").observation;
  assert.equal(expired.state, "stale"); assert.equal(expired.current, null);
  assert.equal(expired.history.observed_at, 900);
});

test("explicit edits bind a current receipt, resource and expected state", () => {
  const view = selected();
  const read = routineIntent(view, "read", { source: "legacy" }, 1000);
  assert.deepEqual(read.values, { variant: "legacy" });
  const preference = routineIntent(view, "notify", { desired: true, expected: false, receipt: 2 }, 1000);
  assert.deepEqual(preference.values, { only_failures: true, expected: false });
  const rename = routineIntent(view, "rename", { reference, name: "New synthetic name", expected: digest, receipt: 2, confirm: true }, 1000);
  assert.deepEqual(rename.values, { reminder_ref: reference, name: "New synthetic name", expected: digest });
  const renamed = structuredClone(view);
  renamed.routines.reminder_change = observed({ reminder_ref: reference, name: "New synthetic name", changed: true, reminder_state: "d".repeat(64) }, 4);
  assert(routineConfirmed(renamed, rename, { name: "New synthetic name", changed: true, reminder_state: "d".repeat(64) }, 1000));
  assert(!routineConfirmed(view, preference, { notify_only_failures: true, changed: true }, 1000));
  view.routines.notification_preference = observed(true, 4);
  assert(routineConfirmed(view, preference, { notify_only_failures: true, changed: true }, 1000));
  assert(!routineConfirmed(view, read, { items: [] }, 1000));
  view.routines.sources.legacy = observed({ items: [], legal: true }, 5);
  assert(routineConfirmed(view, read, { items: [] }, 1000));
});

test("permission, consent, expiry and queued old forms cannot authorize edits", () => {
  const rename = { reference, name: "New", expected: digest, receipt: 2, confirm: true };
  for (const change of [v => v.reason = "management_disabled", v => v.actions = [], v => v.routine_sources = [],
    v => v.routines.sources.protect_me.value.legal = false,
    v => v.routines.sources.protect_me.value.items[0].reminder_state = "d".repeat(64),
    v => v.routines.sources.protect_me.receipt = 3]) {
    const view = selected(); change(view);
    assert.throws(() => routineIntent(view, "rename", rename, 1000));
  }
  assert.throws(() => routineIntent(selected(), "rename", { ...rename, confirm: false }, 1000));
  assert.throws(() => routineIntent(selected(), "rename", { ...rename, name: "PRIVATE\n" }, 1000));
  assert.throws(() => routineIntent(selected(), "rename", rename, 1300));
  assert.throws(() => routineIntent(selected(), "notify", { desired: true, expected: false, receipt: 1 }, 1000));
  assert.throws(() => routineIntent(selected(), "read", { source: "unknown" }, 1000));
});

test("activation requires a current reviewed change and its matching boolean receipt", () => {
  const view = selected();
  const input = { reference, active: true, expected: digest, receipt: 2, confirm: true };
  const intent = routineIntent(view, "activation", input, 1000);
  assert.equal(intent.action, "set_reminder_active");
  assert.deepEqual(intent.values, { reminder_ref: reference, active: true, expected: digest });
  for (const patch of [{ active: 1 }, { active: false }, { expected: "bad" }, { receipt: 5 }, { confirm: false }])
    assert.throws(() => routineIntent(view, "activation", { ...input, ...patch }, 1000));
  const renewed = "d".repeat(64);
  const result = { active: true, changed: true, reminder_state: renewed };
  view.routines.reminder_change = observed({ reminder_ref: reference, ...result }, 4);
  assert(routineConfirmed(view, intent, result, 1000));
  assert(!routineConfirmed(view, intent, { ...result, active: false }, 1000));
  assert(!routineConfirmed(view, intent, { ...result, extra: "private" }, 1000));
  for (const invalid of [{ active: 1 }, { changed: 0 }, { reminder_state: "bad" }, { reminder_ref: "bad" }]) {
    view.routines.reminder_change = observed({ reminder_ref: reference, ...result, ...invalid }, 4);
    assert(!routineConfirmed(view, intent, result, 1000));
  }
  view.routines.reminder_change = observed({ reminder_ref: reference, name: null, changed: true, reminder_state: renewed }, 4);
  assert.equal(routineModel(view, 1000).change.current, null);
});

test("schedule edits validate dates, minute time and a nonempty weekday mask", () => {
  const view = selected();
  const fields = { start_date: "2028-02-29", end_date: null, time: "18:45", days: "1010000" };
  const input = { reference, expected: digest, receipt: 2, confirm: true, ...fields };
  const intent = routineIntent(view, "schedule", input, 1000);
  assert.equal(intent.action, "set_reminder_schedule");
  assert.deepEqual(intent.values, { reminder_ref: reference, expected: digest, ...fields });
  assert.equal(routineIntent(view, "schedule", { ...input, end_date: "2028-03-01" }, 1000).values.end_date, "2028-03-01");
  for (const invalid of [{ start_date: null }, { start_date: "2027-02-29" }, { start_date: "2028-02-29T00:00:00Z" },
    { end_date: undefined }, { end_date: "2028-02-29" }, { end_date: "2028-03-01T00:00:00Z" },
    { time: 1845 }, { time: "18:45:00" }, { days: "1234567" }, { days: "0000000" }])
    assert.throws(() => routineIntent(view, "schedule", { ...input, ...invalid }, 1000), /routine_invalid_schedule/);
  for (const invalid of [{ receipt: 1 }, { confirm: false }, { expected: "d".repeat(64) }])
    assert.throws(() => routineIntent(view, "schedule", { ...input, ...invalid }, 1000), /routine_refresh_required/);
  const result = { ...fields, changed: false, reminder_state: digest };
  view.routines.reminder_change = observed({ ...result, reminder_ref: reference }, 4);
  assert(routineConfirmed(view, intent, result, 1000));
  assert(!routineConfirmed(view, intent, { ...result, end_date: "2028-03-01" }, 1000));
  assert(!routineConfirmed(view, intent, result, 1300));
  for (const neighbor of [{ days: "0000000" }, { reminder_ref: "d".repeat(64) }]) {
    view.routines.reminder_change = observed({ ...result, reminder_ref: reference, ...neighbor }, 4);
    assert(!routineConfirmed(view, intent, result, 1000));
  }
  view.routines.reminder_change = observed({ name: "Different receipt", changed: false, reminder_state: digest, reminder_ref: reference }, 4);
  assert(!routineConfirmed(view, intent, result, 1000));
  view.actions.pop();
  assert.throws(() => routineIntent(view, "schedule", input, 1000), /routine_unavailable/);
});

const preview = { expected: "e".repeat(64), conditions: ["TOTAL", "PARCIAL"] };
const newReminder = { name: "New synthetic reminder", condition: "PARCIAL", start_date: "2028-02-29", end_date: null, time: "18:45", days: "0100000" };

test("creation previews are scoped to a current consented roster and entitled modes", () => {
  const view = selected();
  const source = view.routines.sources.protect_me.value;
  const projection = () => routineModel(view, 1000).sources.find(row => row.source === "protect_me").observation.current.value;
  for (const invalid of [null, { ...preview, extra: true }, { ...preview, expected: "x" }, { ...preview, conditions: "PARCIAL" },
    { ...preview, conditions: [] }, { ...preview, conditions: ["PARCIAL", "TOTAL"] }]) {
    source.creation = invalid;
    assert(!Object.hasOwn(projection(), "creation"));
  }
  source.creation = preview;
  assert.deepEqual(projection().creation, preview);
  source.legal = false;
  assert(!Object.hasOwn(projection(), "creation"));
  source.legal = true;
  source.creation = { ...preview, conditions: [...preview.conditions, "PERIMETRAL"] };
  const input = { ...newReminder, expected: preview.expected, receipt: 2, confirm: true, condition: "PERIMETRAL" };
  assert.equal(routineIntent(view, "create", input, 1000).values.condition, "PERIMETRAL");
  source.creation = preview;
  for (const patch of [{ condition: "PERIMETRAL" }, { name: "" }, { days: "1000000" }, { start_date: "invalid" }])
    assert.throws(() => routineIntent(view, "create", { ...input, condition: "PARCIAL", ...patch }, 1000), /routine_invalid_creation/);
  for (const patch of [{ expected: digest }, { receipt: 1 }, { confirm: false }])
    assert.throws(() => routineIntent(view, "create", { ...input, condition: "PARCIAL", ...patch }, 1000), /routine_refresh_required/);
  assert.throws(() => routineIntent(view, "create", input, 1300), /routine_refresh_required/);
});

test("creation success requires a matching scoped receipt and distinct provider identity", () => {
  const view = selected();
  view.routines.sources.protect_me.value.creation = preview;
  const intent = routineIntent(view, "create", { ...newReminder, expected: preview.expected, receipt: 2, confirm: true }, 1000);
  assert.equal(intent.action, "create_reminder");
  assert.deepEqual(intent.values, { ...newReminder, expected: preview.expected });
  const response = { ...newReminder, reminder_ref: "f".repeat(64), reminder_state: digest, created: true, active: false };
  assert(!routineConfirmed(view, intent, response, 1000));
  view.routines.reminder_change = observed({ name: "Neighbor", reminder_ref: reference, reminder_state: digest, changed: false }, 4);
  assert(!routineConfirmed(view, intent, response, 1000));
  view.routines.reminder_change = observed(response, intent.receipt || 1);
  assert(!routineConfirmed(view, { ...intent, receipt: 1 }, response, 1000));
  view.routines.reminder_change = observed(response, 4);
  assert(routineConfirmed(view, intent, response, 1000));
  assert(!routineConfirmed(view, { ...intent, values: { ...intent.values, time: "18:46" } }, response, 1000));
  for (const patch of [{ created: 1 }, { active: null }, { name: "" }, { condition: "unknown" }, { days: "0000001" },
    { reminder_ref: reference }, { active: true }, { unexpected: true }])
    assert(!routineConfirmed(view, intent, { ...response, ...patch }, 1000));
  assert(!routineConfirmed(view, intent, response, 1300));
});

const deletion = { reminder_ref: reference, expected: "e".repeat(64) };

const smartReview = { routine_ref: reference, routine_state: digest, active: false };
const smartRow = () => ({ active: false, smartRoutineType: "DAY", schedulerType: "SCHEDULER",
  schedulerInfo: { description: "Synthetic program", action: "24" }, activation: smartReview });

test("Smart Routine review is complete for one consented group with a single activation state", () => {
  const view = selected();
  const set = (items, legal = true) => view.routines.sources.smart = observed({ items, legal });
  const groups = () => routineModel(view, 1000).smartGroups;
  const row = smartRow();
  for (const patch of [{ activation: null }, { activation: { ...smartReview, routine_ref: null } },
    { activation: { ...smartReview, routine_state: "bad" } }, { activation: { ...smartReview, active: 0 } },
    { activation: { ...smartReview, extra: "PRIVATE" } }, { smartRoutineType: "USER" }, { active: true }]) {
    set([{ ...row, ...patch }]);
    assert.deepEqual(groups(), []);
  }
  set([row], false);
  assert.deepEqual(groups(), []);
  set([row, { ...row, schedulerInfo: { description: "Second synthetic program" } }]);
  assert.equal(groups()[0].items.length, 2);
  for (const conflict of [{ activation: { ...smartReview, routine_state: "e".repeat(64) } },
    { active: true, activation: { ...smartReview, active: true } }, { smartRoutineType: "NIGHT" }]) {
    set([row, { ...row, ...conflict }]);
    assert.deepEqual(groups(), []);
  }
});

test("Smart activation is bound to the reviewed group and a newer matching receipt", () => {
  const view = selected();
  const row = smartRow();
  view.routines.sources.smart = observed({ items: [row], legal: true });
  const input = { reference, expected: digest, receipt: 2, confirm: true };
  const intent = routineIntent(view, "activate_smart", input, 1000);
  assert.equal(intent.action, "activate_smart_routine");
  assert.deepEqual(intent.values, { routine_ref: reference, expected: digest });
  for (const patch of [{ reference: digest }, { expected: reference }, { receipt: 3 }, { confirm: false }])
    assert.throws(() => routineIntent(view, "activate_smart", { ...input, ...patch }, 1000), /routine_refresh_required/);
  assert.throws(() => routineIntent(view, "activate_smart", input, 1300), /routine_refresh_required/);
  view.routines.sources.smart.value.items = [{ ...row, active: true, activation: { ...smartReview, active: true } }];
  assert.throws(() => routineIntent(view, "activate_smart", input, 1000), /routine_refresh_required/);
  view.routines.sources.smart.value.items = [row];
  const result = { ...smartReview, active: true, changed: true, routine_state: "e".repeat(64) };
  assert(!routineConfirmed(view, intent, result, 1000));
  view.routines.smart_activation = observed(result, 1);
  assert(!routineConfirmed(view, { ...intent, receipt: 1 }, result, 1000));
  view.routines.smart_activation = observed({ ...result, routine_ref: "f".repeat(64) }, 4);
  assert(!routineConfirmed(view, intent, result, 1000));
  view.routines.smart_activation = observed({ ...result, changed: false }, 4);
  assert(!routineConfirmed(view, intent, result, 1000));
  view.routines.smart_activation = observed(result, 4);
  assert(routineConfirmed(view, intent, result, 1000));
  for (const patch of [{ active: false }, { changed: 0 }, { unexpected: true }, { routine_state: "f".repeat(64) }])
    assert(!routineConfirmed(view, intent, { ...result, ...patch }, 1000));
  view.actions = view.actions.filter(action => action !== "activate_smart_routine");
  assert.throws(() => routineIntent(view, "activate_smart", input, 1000), /routine_unavailable/);
  assert.equal(routineModel(view, 1000).smartActivation.current, null);
});

test("weekly programs require a unique supported schedule and a current review", () => {
  const view = selected();
  const source = view.routines.sources.legacy.value;
  const program = { ...row(), action: "ARMDAY", prenotification: true, program_ref: reference, program_state: digest };
  const output = () => routineModel(view, 1000).sources.find(item => item.source === "legacy").observation.current.value.items;
  for (const patch of [{ program_state: false }, { program_ref: "bad" }, { active: 0 }, { action: "ARM" }, { action: "DARM" },
    { action: "24" }, { postponeTime: [] }, { endDate: [] }, { prenotification: false }, { cancel: true }]) {
    source.items = [{ ...program, ...patch }];
    assert(!Object.hasOwn(output()[0], "program_ref"));
  }
  source.items = [program, { ...program, action: "ARM" }];
  assert(output().every(item => !Object.hasOwn(item, "program_ref")));
  source.items = [program];
  source.legal = false;
  assert(!Object.hasOwn(output()[0], "program_ref"));
  source.legal = true;
  const input = { reference, expected: digest, receipt: 2, confirm: true, active: true };
  for (const patch of [{ reference: digest }, { expected: reference }, { receipt: 3 }, { confirm: false }, { active: false }, { active: 1 }])
    assert.throws(() => routineIntent(view, "program_activation", { ...input, ...patch }, 1000), /routine_refresh_required/);
  assert.throws(() => routineIntent(view, "program_activation", input, 1300), /routine_refresh_required/);
  assert.deepEqual(routineIntent(view, "program_activation", input, 1000).values, { program_ref: reference, expected: digest, active: true });
  source.items = [{ ...program, active: true }];
  assert.equal(routineIntent(view, "program_activation", { ...input, active: false }, 1000).values.active, false);
  view.actions = view.actions.filter(action => action !== "set_program_active");
  assert.throws(() => routineIntent(view, "program_activation", { ...input, active: false }, 1000), /routine_unavailable/);
});

test("weekly-program success requires a matching newer observation and a changed digest", () => {
  const view = selected();
  view.routines.sources.legacy.value.items = [{ ...row(), active: true, action: "PERI", prenotification: true, program_ref: reference, program_state: digest }];
  const input = { reference, expected: digest, receipt: 2, confirm: true, active: false };
  const intent = routineIntent(view, "program_activation", input, 1000);
  const result = { program_ref: reference, program_state: "f".repeat(64), changed: true, active: false };
  assert(!routineConfirmed(view, intent, result, 1000));
  view.routines.program_activation = observed(result, 1);
  assert(!routineConfirmed(view, { ...intent, receipt: 1 }, result, 1000));
  for (const patch of [{ program_ref: "c".repeat(64) }, { active: true }, { changed: false }]) {
    view.routines.program_activation = observed({ ...result, ...patch }, 4);
    assert(!routineConfirmed(view, intent, result, 1000));
  }
  view.routines.program_activation = observed({ ...result, program_state: digest }, 4);
  assert(!routineConfirmed(view, intent, { ...result, program_state: digest }, 1000));
  view.routines.program_activation = observed(result, 4);
  for (const patch of [{ extra: true }, { program_ref: 0 }, { program_state: 0 }, { active: 0 }, { changed: 0 }, { program_state: "a".repeat(64) }])
    assert(!routineConfirmed(view, intent, { ...result, ...patch }, 1000));
  assert(routineConfirmed(view, intent, result, 1000));
  assert.equal(routineModel(view, 1300).programActivation.current, null);
});

test("weekly program edits accept only the reviewed definition and preserve a no-op after normalizing zero seconds", () => {
  const view = selected();
  const program = { ...row(), action: "ARMDAY", prenotification: true, program_ref: reference, program_state: digest, time: "20:30:00" };
  view.routines.sources.legacy.value.items = [program];
  const input = { reference, expected: digest, receipt: 2, confirm: true, name: program.description,
    start_date: "2028-02-29", end_date: null, time: "20:30", days: "1000010" };
  for (const patch of [{ reference: digest }, { receipt: 4 }, { confirm: false }])
    assert.throws(() => routineIntent(view, "edit_program", { ...input, ...patch }, 1000), /routine_refresh_required/);
  for (const patch of [{ name: " " }, { end_date: "2028-02-29" }, { time: "20:30:00" }, { days: "0000000" }])
    assert.throws(() => routineIntent(view, "edit_program", { ...input, ...patch }, 1000), /routine_invalid_schedule/);
  const intent = routineIntent(view, "edit_program", { ...input, active: true, action: "ARM" }, 1000);
  const { receipt, reference: ref, confirm, ...definition } = input;
  assert.deepEqual(intent.values, { program_ref: ref, ...definition });
  assert.equal(intent.changed, false);
  for (const patch of [{ name: "New name" }, { start_date: "2028-03-01" }, { end_date: "2028-04-04" }, { time: "21:15" }, { days: "0010110" }])
    assert.equal(routineIntent(view, "edit_program", { ...input, ...patch }, 1000).changed, true);
  program.time = "20:30";
  assert.equal(routineIntent(view, "edit_program", input, 1000).changed, false);
  view.actions = view.actions.filter(action => action !== "edit_program");
  assert.throws(() => routineIntent(view, "edit_program", input, 1000), /routine_unavailable/);
});

test("weekly program edit receipts verify all requested fields and the expected digest transition", () => {
  const view = selected();
  view.routines.sources.legacy.value.items = [{ ...row(), action: "PERI", prenotification: true, program_ref: reference, program_state: digest }];
  const input = { reference, expected: digest, receipt: 2, confirm: true, name: "New name",
    start_date: "2028-03-01", end_date: "2028-04-01", time: "18:40", days: "1000010" };
  const intent = routineIntent(view, "edit_program", input, 1000);
  const { expected, ...edited } = intent.values;
  const result = { ...edited, program_state: "f".repeat(64), changed: true };
  assert(!routineConfirmed(view, intent, result, 1000));
  view.routines.program_edit = observed(result, 1);
  assert(!routineConfirmed(view, { ...intent, receipt: 1 }, result, 1000));
  for (const patch of [{ program_state: digest }, { program_ref: "f".repeat(64) }, { changed: false }, { name: "Other name" }]) {
    view.routines.program_edit = observed({ ...result, ...patch }, 4);
    assert(!routineConfirmed(view, intent, { ...result, ...patch }, 1000));
  }
  view.routines.program_edit = observed(result, 4);
  for (const patch of [
    { extra: true }, { program_ref: 0 }, { program_state: 0 }, { changed: "yes" }, { name: "" }, { time: "24:00" }, { days: "1000001" },
  ]) assert(!routineConfirmed(view, intent, { ...result, ...patch }, 1000));
  assert(!routineConfirmed(view, intent, null, 1000));
  assert(routineConfirmed(view, intent, result, 1000));

  const noOp = { ...intent, changed: false };
  for (const program_state of [result.program_state, digest]) {
    const receipt = { ...result, program_state, changed: false };
    view.routines.program_edit = observed(receipt, 4);
    assert.equal(routineConfirmed(view, noOp, receipt, 1000), program_state === digest);
  }
  view.routine_sources = ["smart"];
  assert.equal(routineModel(view, 1000).programEdit.current, null);
});

const programRosterState = "d".repeat(64);
const programMembershipSelect = () => {
  const view = selected();
  const program = { ...row(), action: "PERI", prenotification: true, program_ref: reference, program_state: digest };
  view.routines.sources.legacy.value = { items: [program], legal: true,
    program_roster: { state: programRosterState, actions: ["ARMDAY", "PERI"] } };
  return view;
};
const creationInput = { roster: programRosterState, receipt: 2, confirm: true, name: "Synthetic program", mode: "PERI",
  start_date: "2028-03-01", end_date: null, time: "07:15", days: "0010110" };
const deletionInput = { roster: programRosterState, receipt: 2, confirm: true, reference, expected: digest };

test("weekly membership actions must be bound to the reviewed roster and available modes", () => {
  const view = programMembershipSelect(), collection = view.routines.sources.legacy.value;
  const preview = { ...collection.program_roster };
  for (const candidate of [
    { ...preview, private: "data" }, { ...preview, state: null }, { ...preview, actions: "PERI" },
    { ...preview, actions: ["PERI", "PERI"] }, { ...preview, actions: ["ARM"] }, { ...preview, actions: ["PERI", "ARMDAY"] },
  ]) {
    collection.program_roster = candidate;
    assert.throws(() => routineIntent(view, "create_program", creationInput, 1000), /routine_refresh_required/);
  }
  collection.program_roster = preview;
  const { receipt, confirm, roster, ...fields } = creationInput;
  assert.deepEqual(routineIntent(view, "create_program", creationInput, 1000).values, { ...fields, expected: roster });
  assert.deepEqual(routineIntent(view, "delete_program", deletionInput, 1000).values, { roster, program_ref: reference, expected: digest });
  for (const patch of [{ roster: digest }, { receipt: 3 }, { confirm: false }])
    assert.throws(() => routineIntent(view, "create_program", { ...creationInput, ...patch }, 1000), /routine_refresh_required/);
  for (const patch of [{ name: "" }, { mode: "ARMNIGHT" }, { days: "1100000" }])
    assert.throws(() => routineIntent(view, "create_program", { ...creationInput, ...patch }, 1000), /routine_invalid_program_creation/);
  for (const patch of [{ reference: digest }, { expected: reference }])
    assert.throws(() => routineIntent(view, "delete_program", { ...deletionInput, ...patch }, 1000), /routine_refresh_required/);
  collection.legal = false;
  assert.throws(() => routineIntent(view, "delete_program", deletionInput, 1000), /routine_refresh_required/);
  collection.legal = true;
  assert.throws(() => routineIntent(view, "delete_program", deletionInput, 1300), /routine_refresh_required/);
  view.actions = view.actions.filter(action => action !== "delete_program");
  assert.throws(() => routineIntent(view, "delete_program", deletionInput, 1000), /routine_unavailable/);
});

test("creation and deletion require exact newer receipts from the same program and installation", () => {
  const view = programMembershipSelect();
  const create = routineIntent(view, "create_program", creationInput, 1000);
  const remove = routineIntent(view, "delete_program", deletionInput, 1000);
  const { expected, ...fields } = create.values;
  const created = { ...fields, program_ref: "f".repeat(64), program_state: digest, active: false, created: true };
  const deleted = { program_ref: reference, program_state: digest, name: row().description, deleted: true };
  assert(!routineConfirmed(view, create, created, 1000));
  assert(!routineConfirmed(view, remove, deleted, 1000));
  view.routines.program_creation = observed(created, 3);
  view.routines.program_deletion = observed(deleted, 4);
  assert(!routineConfirmed(view, { ...create, receipt: 3 }, created, 1000));
  assert(!routineConfirmed(view, { ...remove, receipt: 4 }, deleted, 1000));
  for (const patch of [
    { foreign: true }, { program_ref: null }, { program_state: null }, { created: 1 }, { active: 0 }, { name: "" },
    { mode: "ARM" }, { time: "25:00" }, { active: true },
  ]) assert(!routineConfirmed(view, create, { ...created, ...patch }, 1000));
  for (const patch of [{ foreign: true }, { deleted: 1 }, { name: "" }, { program_ref: null }, { program_state: null }, { name: "Other" }])
    assert(!routineConfirmed(view, remove, { ...deleted, ...patch }, 1000));
  view.routines.program_creation = observed({ ...created, name: "Other" }, 3);
  assert(!routineConfirmed(view, create, created, 1000));
  view.routines.program_deletion = observed({ ...deleted, program_ref: "f".repeat(64) }, 4);
  assert(!routineConfirmed(view, remove, deleted, 1000));
  view.routines.program_creation = observed(created, 3);
  view.routines.program_deletion = observed(deleted, 4);
  assert(routineConfirmed(view, create, created, 1000));
  assert(routineConfirmed(view, remove, deleted, 1000));
  view.routine_sources = ["protect_me"];
  assert.equal(routineModel(view, 1000).programCreation.current, null);
  assert.equal(routineModel(view, 1000).programDeletion.current, null);
});

test("deletion admits complete override rows but rejects unreviewable or non-unique targets", () => {
  const view = selected();
  const source = view.routines.sources.protect_me.value;
  const projected = () => routineModel(view, 1000).sources.find(row => row.source === "protect_me").observation.current.value.items;
  for (const patch of [{ deletion: null }, { deletion: { ...deletion, extra: true } }, { deletion: { ...deletion, expected: "bad" } },
    { deletion: { ...deletion, reminder_ref: 5 } }, { time: "25:59" }, { cancel: null }, { postponeTime: undefined }, { postponeTime: -1 },
    { postponeTime: 10 ** 12 + 1 }, { postponeTime: "unknown" }, { postponeTime: false }]) {
    source.items = [{ ...row(), deletion, ...patch }];
    assert(!Object.hasOwn(projected()[0], "deletion"));
  }
  for (const postponement of [null, 5, "21:30:01"]) {
    source.items = [{ ...row(), deletion, postpone: true, repeat: false, days: "0000000", postponeTime: postponement }];
    assert.deepEqual(projected()[0].deletion, deletion);
    assert(!Object.hasOwn(projected()[0], "reminder_state"));
  }
  source.legal = false;
  assert(!Object.hasOwn(projected()[0], "deletion"));
  source.legal = true;
  source.items.push({ ...row(), deletion });
  assert(projected().every(item => !Object.hasOwn(item, "deletion")));
});

test("deletion intent binds the selected review and its named verified receipt", () => {
  const view = selected();
  view.routines.sources.protect_me.value.items = [{ ...row(), deletion }, row()];
  const input = { reference, expected: deletion.expected, receipt: 2, confirm: true };
  const intent = routineIntent(view, "delete", input, 1000);
  assert.equal(intent.action, "delete_reminder");
  assert.deepEqual(intent.values, deletion);
  assert.equal(intent.reviewedName, row().description);
  for (const patch of [{ reference: digest }, { expected: digest }, { receipt: 4 }, { confirm: false }])
    assert.throws(() => routineIntent(view, "delete", { ...input, ...patch }, 1000), /routine_refresh_required/);
  assert.throws(() => routineIntent(view, "delete", input, 1300), /routine_refresh_required/);
  const result = { deleted: true, name: row().description, reminder_ref: reference, deletion_state: deletion.expected };
  assert(!routineConfirmed(view, intent, result, 1000));
  view.routines.reminder_change = observed(result, 1);
  assert(!routineConfirmed(view, { ...intent, receipt: 1 }, result, 1000));
  view.routines.reminder_change = observed(result, 4);
  assert(routineConfirmed(view, intent, result, 1000));
  for (const patch of [{ deleted: 1 }, { name: "" }, { deletion_state: "bad" }, { deletion_state: digest },
    { name: "Different" }, { reminder_ref: digest }, { other: true }])
    assert(!routineConfirmed(view, intent, { ...result, ...patch }, 1000));
  view.routines.reminder_change = observed({ ...result, name: "Different" }, 4);
  assert(!routineConfirmed(view, intent, result, 1000));
  view.actions = view.actions.filter(action => action !== "delete_reminder");
  assert.throws(() => routineIntent(view, "delete", input, 1000), /routine_unavailable/);
});

test("malformed catalogs, scopes and clocks never create current authority", () => {
  for (const offered of [null, "legacy", ["unknown"], ["legacy", "legacy"], ["legacy", "smart", "protect_me", "door_lock", "extra"]]) {
    const view = selected(); view.routine_sources = offered;
    assert.deepEqual(routineModel(view, 1000).sources, []);
  }
  for (const view of [null, {}, { reason: null, actions: null }]) assert.deepEqual(routineModel(view, 1000).sources, []);
  for (const payload of [null, {}, { instance_id: "PRIVATE" }]) {
    const view = selected(); view.routines = payload;
    assert.equal(routineModel(view, 1000).preference.current, null);
    assert.equal(routineIntent(view, "read", { source: "legacy" }, 1000).receipt, 0);
  }
  for (const clock of [NaN, -1, true]) {
    assert.equal(routineModel(selected(), clock).preference.current, null);
    assert.throws(() => routineIntent(selected(), "read", { source: "legacy" }, clock));
  }
  for (const entry of [null, "", "bad entry", "x".repeat(129)]) {
    const view = selected(); view.entry_id = entry;
    assert.throws(() => routineIntent(view, "read", { source: "legacy" }, 1000));
  }
  assert.throws(() => routineIntent(selected(), "unsupported", {}, 1000));
  assert.throws(() => routineIntent(selected(), "read", null, 1000));
  assert.throws(() => routineIntent(selected(), "notify", { desired: 1 }, 1000));
});

test("collection schemas keep unknown values bounded without reflecting private fields", () => {
  for (const data of [null, {}, { items: null }, { items: [null] }, { items: Array(257).fill({}) }]) {
    const view = selected(); view.routines.sources.legacy = observed(data);
    assert.equal(routineModel(view, 1000).sources.find(x => x.source === "legacy").observation.state, "unknown");
  }
  const view = selected();
  view.routines.sources.smart = observed({ items: [{ smartRoutineType: "DAY", active: 0, token: "PRIVATE",
    schedulerInfo: { description: "<literal>", repeat: "bad", days: [0, false, null, {}, Infinity, "MON"], postponeTime: 0,
      time: "PRIVATE\n", schedulerInfo: { token: "PRIVATE" } }, reminderInfo: null }, { days: Array(8).fill(0) }] });
  const rows = routineModel(view, 1000).sources.find(x => x.source === "smart").observation.current.value.items;
  assert.deepEqual(rows[0], { smartRoutineType: "DAY", active: null,
    schedulerInfo: { description: "<literal>", repeat: null, days: [0, false, null, null, null, "MON"], postponeTime: 0, time: null }, reminderInfo: null });
  assert.deepEqual(rows[1], { days: null });
  assert(!JSON.stringify(rows).includes("PRIVATE"));
  for (const current of [observed(0), observed(false, 0), { ...observed(false), state: "garbage" }, { ...observed(false), observed_at: 1061 }]) {
    view.routines.notification_preference = current;
    assert.equal(routineModel(view, 1000).preference.current, null);
  }
  view.routines.notification_preference = { ...observed(false), state: "unconfirmed", last_confirmed: { value: false, observed_at: 900 } };
  assert.equal(routineModel(view, 1000).preference.history.value, false);
  view.routines.notification_preference.last_confirmed.observed_at = NaN;
  assert.equal(routineModel(view, 1000).preference.history, null);
  for (const date of [null, "", "2028-00-01", "2028-13-01", "2028-01-00", "2028-04-31", "2100-02-29"]) assert.equal(calendarDate(date), null);
  assert.equal(calendarDate("2000-02-29"), "2000-02-29");
  assert.equal(calendarDate("1900-02-28"), "1900-02-28");
});

test("unsupported definitions, absent consent and duplicate references stay read-only", () => {
  for (const change of [{ active: 0 }, { action: "UNKNOWN" }, { description: "" }, { description: "x".repeat(129) },
    { repeat: false }, { prenotification: true }, { postpone: true }, { postponeTime: 0 }, { time: "25:00" },
    { days: "0000000" }, { days: null }, { startDate: "bad" }, { endDate: "2028-02-28" }, { reminder_ref: "bad" }, { reminder_state: null }]) {
    const view = selected(); Object.assign(view.routines.sources.protect_me.value.items[0], change);
    const item = routineModel(view, 1000).sources.find(x => x.source === "protect_me").observation.current.value.items[0];
    assert(!Object.hasOwn(item, "reminder_ref"));
  }
  for (const legal of [false, null, "true"]) {
    const view = selected(); view.routines.sources.protect_me.value.legal = legal;
    assert(!Object.hasOwn(routineModel(view, 1000).sources.find(x => x.source === "protect_me").observation.current.value.items[0], "reminder_ref"));
  }
  const view = selected(); view.routines.sources.protect_me.value.items.push(row());
  assert(routineModel(view, 1000).sources.find(x => x.source === "protect_me").observation.current.value.items.every(row => !row.reminder_ref));
  const other = selected(); other.routines.sources.protect_me.value.items[0].endDate = "2028-03-01";
  assert(routineModel(other, 1000).sources.find(x => x.source === "protect_me").observation.current.value.items[0].reminder_ref);
});

test("late or malformed results cannot borrow a different publication or runtime", () => {
  const view = selected(), intent = routineIntent(view, "notify", { desired: true, expected: false, receipt: 2 }, 1000);
  for (const result of [null, [], {}, { notify_only_failures: true, changed: 1 }, { notify_only_failures: true, changed: true, private: "PRIVATE" }])
    assert(!routineConfirmed(view, intent, result, 1000));
  const updated = selected(); updated.routines.notification_preference = observed(true, 4);
  assert(!routineConfirmed(updated, intent, { notify_only_failures: true, changed: 1 }, 1000));
  assert(!routineConfirmed(updated, intent, { notify_only_failures: true, changed: true, extra: 1 }, 1000));
  updated.entry_id = "other";
  assert(!routineConfirmed(updated, intent, {}, 1000));
  assert(!routineConfirmed(view, null, {}, 1000));
  updated.entry_id = "one"; updated.routines.instance_id = "b".repeat(32);
  assert(!routineConfirmed(updated, intent, { notify_only_failures: true, changed: true }, 1000));
  const read = routineIntent(view, "read", { source: "legacy" }, 1000);
  updated.routines.sources.legacy = observed({ items: [] }, 1);
  assert(routineConfirmed(updated, read, { items: [] }, 1000));
  assert(!routineConfirmed(updated, read, { items: [], secret: "PRIVATE" }, 1000));
  updated.routines.instance_id = "bad";
  assert(!routineConfirmed(updated, read, { items: [] }, 1000));
  view.actions.push("unsupported");
  assert(!routineConfirmed(view, { ...intent, action: "unsupported" }, {}, 1000));
  const rename = routineIntent(view, "rename", { reference, name: "New", expected: digest, receipt: 2, confirm: true }, 1000);
  assert(!routineConfirmed(view, rename, {}, 1000));
  view.routines.reminder_change = observed({ reminder_ref: reference, name: "New", changed: false, reminder_state: digest }, 4);
  assert(routineConfirmed(view, rename, { name: "New", changed: false, reminder_state: digest }, 1000));
  assert(!routineConfirmed(view, rename, { name: "Other", changed: false, reminder_state: digest }, 1000));
  view.routines.reminder_change.value.extra = "PRIVATE";
  assert.equal(routineModel(view, 1000).change.current, null);
});
