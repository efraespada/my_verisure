// Bounded presentation and explicit edits; HA owns provider authority/readback.
const record = value => value !== null && typeof value === "object" && !Array.isArray(value);
const epoch = value => typeof value === "number" && Number.isFinite(value) && value >= 0;
const receipt = value => Number.isSafeInteger(value) && value > 0;
const digest = value => typeof value === "string" && /^[a-f0-9]{64}$/.test(value);
const text = value => typeof value === "string" && [...value].length <= 128 && !/[\p{C}\p{Z}]/u.test(value.replaceAll(" ", "")) ? value : null;
const name = value => text(value) !== null && !!value.trim();
const sources = ["smart", "legacy", "protect_me", "door_lock"];
const flags = ["active", "repeat", "prenotification", "onFly", "cancel", "postpone"];
const strings = ["description", "startDate", "endDate", "time", "alarmType", "action", "smartRoutineType", "schedulerType"];
const allowed = (selected, action) => selected?.reason === null && Array.isArray(selected.actions) && selected.actions.includes(action);
const scalar = value => typeof value === "boolean" || value === null || typeof value === "number" && Number.isFinite(value) && Math.abs(value) <= 1e12 ? value : text(value);
const scheduleFields = ["start_date", "end_date", "time", "days"];
const creationFields = ["name", "condition", ...scheduleFields];
const programEditFields = ["name", ...scheduleFields];
const programCreationFields = [...programEditFields, "mode"];
const reminderConditions = ["TOTAL", "PARCIAL", "PERIMETRAL"];
const legacyProgramActions = ["ARMDAY", "ARMNIGHT", "PERI"];
const providerClock = /^(?:[01][0-9]|2[0-3]):[0-5][0-9](?::[0-5][0-9])?$/;
const reminderEdits = new Map([
  ["rename_reminder", ["name"]],
  ["set_reminder_active", ["active"]],
  ["set_reminder_schedule", scheduleFields],
]);

export function weekdays(value) {
  return typeof value === "string" && /^[01]{7}$/.test(value) ? [...value].flatMap((bit, index) => bit === "1" ? [index] : []) : null;
}
export function calendarDate(value) {
  if (typeof value !== "string") return null;
  const match = /^(\d{4})-(\d{2})-(\d{2})(?:T00:00:00(?:\.000)?Z)?$/.exec(value);
  if (!match) return null;
  const [, year, month, day] = match.map(Number), leap = year % 4 === 0 && (year % 100 !== 0 || year % 400 === 0);
  const lengths = [31, leap ? 29 : 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31];
  return year > 0 && month >= 1 && month <= 12 && day > 0 && day <= lengths[month - 1] ? value.slice(0, 10) : null;
}
function schedule(value) {
  const { start_date, end_date, time, days } = value;
  if (typeof start_date !== "string" || calendarDate(start_date) !== start_date
    || end_date !== null && (calendarDate(end_date) !== end_date || end_date <= start_date)
    || typeof time !== "string" || !/^(?:[01][0-9]|2[0-3]):[0-5][0-9]$/.test(time)
    || !(weekdays(days)?.length > 0)) return null;
  return { start_date, end_date, time, days };
}
function creationSchedule(value) {
  const parsed = schedule(value);
  if (!parsed) return null;
  const day = new Date(parsed.start_date + "T00:00:00Z").getUTCDay();
  return parsed.days[(day + 6) % 7] === "1" ? parsed : null;
}
function creationPreview(value) {
  if (!record(value) || Object.keys(value).sort().join() !== "conditions,expected" || !digest(value.expected)
    || !Array.isArray(value.conditions) || ![2, 3].includes(value.conditions.length)
    || !reminderConditions.slice(0, value.conditions.length).every((mode, index) => mode === value.conditions[index])) return null;
  return { expected: value.expected, conditions: [...value.conditions] };
}
function reviewedSchedule(row, actions) {
  const start = calendarDate(row.startDate), end = calendarDate(row.endDate);
  return name(row.description) && actions.includes(row.action)
    && typeof row.time === "string" && providerClock.test(row.time) && weekdays(row.days) !== null
    && start !== null && (row.endDate === null || end !== null && end >= start);
}
function eligible(row, actions, prealert) {
  return reviewedSchedule(row, actions) && typeof row.active === "boolean" && row.repeat === true
    && row.prenotification === prealert && ["onFly", "cancel", "postpone"].every(key => row[key] === false)
    && row.postponeTime === null && row.days.includes("1");
}
function deletionPreview(value) {
  return record(value) && Object.keys(value).sort().join() === "expected,reminder_ref"
    && digest(value.expected) && digest(value.reminder_ref);
}
function deletionEligible(row) {
  const postponement = row.postponeTime;
  return reviewedSchedule(row, reminderConditions) && flags.every(key => typeof row[key] === "boolean")
    && (postponement === null || Number.isSafeInteger(postponement) && postponement >= 0 && postponement <= 1e12
      || typeof postponement === "string" && providerClock.test(postponement));
}
function smartReview(value, confirmation = false) {
  if (!record(value) || !digest(value.routine_ref) || !digest(value.routine_state)) return null;
  const keys = Object.keys(value).sort().join();
  if (confirmation)
    return keys === "active,changed,routine_ref,routine_state" && value.active === true && typeof value.changed === "boolean" ? { ...value } : null;
  return keys === "active,routine_ref,routine_state" && typeof value.active === "boolean" ? { ...value } : null;
}
function programResult(value) {
  return record(value) && Object.keys(value).sort().join() === "active,changed,program_ref,program_state"
    && digest(value.program_ref) && digest(value.program_state) && typeof value.active === "boolean"
    && typeof value.changed === "boolean" ? { ...value } : null;
}
function programEditResult(value) {
  return record(value) && Object.keys(value).sort().join() === "changed,days,end_date,name,program_ref,program_state,start_date,time"
    && digest(value.program_ref) && digest(value.program_state) && typeof value.changed === "boolean"
    && name(value.name) && schedule(value) !== null ? { ...value } : null;
}
function programRoster(value) {
  if (!record(value) || Object.keys(value).sort().join() !== "actions,state" || !digest(value.state) || !Array.isArray(value.actions)) return null;
  const actions = legacyProgramActions.filter(mode => value.actions.includes(mode));
  if (actions.length !== value.actions.length || !actions.every((mode, index) => mode === value.actions[index])) return null;
  return { state: value.state, actions };
}
function programCreationResult(value) {
  return record(value) && Object.keys(value).sort().join() === "active,created,days,end_date,mode,name,program_ref,program_state,start_date,time"
    && digest(value.program_ref) && digest(value.program_state) && value.created === true && typeof value.active === "boolean"
    && name(value.name) && legacyProgramActions.includes(value.mode) && creationSchedule(value) ? { ...value } : null;
}
function programDeletionResult(value) {
  return record(value) && Object.keys(value).sort().join() === "deleted,name,program_ref,program_state"
    && value.deleted === true && name(value.name) && digest(value.program_ref) && digest(value.program_state) ? { ...value } : null;
}
function smartGroups(items) {
  const groups = new Map();
  for (const row of items) {
    if (!row.activation) continue;
    const { routine_ref, routine_state, active } = row.activation;
    if (!groups.has(routine_ref)) groups.set(routine_ref, { routine_ref, routine_state, active, type: row.smartRoutineType, items: [] });
    groups.get(routine_ref).items.push(row);
  }
  return [...groups.values()].filter(group => group.items.every(row => row.activation.routine_state === group.routine_state
    && row.activation.active === group.active && row.smartRoutineType === group.type));
}
function cleanRow(row, nested = false) {
  const result = {};
  for (const key of strings) if (Object.hasOwn(row, key)) result[key] = text(row[key]);
  for (const key of flags) if (Object.hasOwn(row, key)) result[key] = typeof row[key] === "boolean" ? row[key] : null;
  for (const key of ["days", "postponeTime"]) if (Object.hasOwn(row, key)) {
    const value = row[key];
    result[key] = key === "days" && Array.isArray(value) && value.length <= 7 ? value.map(scalar) : scalar(value);
  }
  if (!nested) for (const key of ["schedulerInfo", "reminderInfo"]) if (Object.hasOwn(row, key))
    result[key] = record(row[key]) ? cleanRow(row[key], true) : null;
  return result;
}
function collection(value, source) {
  if (!record(value) || !Array.isArray(value.items) || value.items.length > 256 || value.items.some(row => !record(row))) return null;
  const counts = new Map();
  const programs = new Map();
  const deletions = new Map();
  for (const row of value.items) {
    if (digest(row.reminder_ref)) counts.set(row.reminder_ref, (counts.get(row.reminder_ref) ?? 0) + 1);
    if (digest(row.program_ref)) programs.set(row.program_ref, (programs.get(row.program_ref) ?? 0) + 1);
    if (deletionPreview(row.deletion)) {
      const { reminder_ref } = row.deletion;
      deletions.set(reminder_ref, (deletions.get(reminder_ref) ?? 0) + 1);
    }
  }
  const legal = typeof value.legal === "boolean" ? value.legal : null;
  const items = value.items.map(row => {
    const cleaned = cleanRow(row);
    if (source === "legacy" && legal === true && programs.get(row.program_ref) === 1 && digest(row.program_state) && eligible(row, legacyProgramActions, true))
      Object.assign(cleaned, { program_ref: row.program_ref, program_state: row.program_state });
    if (source === "protect_me" && legal === true && digest(row.reminder_ref) && digest(row.reminder_state) && counts.get(row.reminder_ref) === 1 && eligible(cleaned, reminderConditions, false))
      Object.assign(cleaned, { reminder_ref: row.reminder_ref, reminder_state: row.reminder_state });
    if (source === "protect_me" && legal === true && deletionPreview(row.deletion) && deletions.get(row.deletion.reminder_ref) === 1 && deletionEligible(row))
      cleaned.deletion = { ...row.deletion };
    if (source === "smart" && legal === true && ["DAY", "NIGHT"].includes(cleaned.smartRoutineType)) {
      const review = smartReview(row.activation);
      if (review && review.active === cleaned.active) cleaned.activation = review;
    }
    return cleaned;
  });
  const creation = source === "protect_me" && legal === true ? creationPreview(value.creation) : null;
  const roster = source === "legacy" && legal === true ? programRoster(value.program_roster) : null;
  const hasConsent = ["legacy", "protect_me"].includes(source) || source === "smart" && Object.hasOwn(value, "legal");
  return { items, ...(hasConsent ? { legal } : {}), ...(creation ? { creation } : {}), ...(roster ? { program_roster: roster } : {}) };
}
function change(value) {
  if (!record(value) || !digest(value.reminder_ref)) return null;
  const keys = Object.keys(value).sort().join();
  if (keys === "deleted,deletion_state,name,reminder_ref")
    return value.deleted === true && digest(value.deletion_state) && name(value.name) ? { ...value } : null;
  if (!digest(value.reminder_state)) return null;
  if (keys === "active,condition,created,days,end_date,name,reminder_ref,reminder_state,start_date,time") {
    return value.created === true && typeof value.active === "boolean" && name(value.name)
      && reminderConditions.includes(value.condition) && creationSchedule(value) ? { ...value } : null;
  }
  if (typeof value.changed !== "boolean") return null;
  if (keys === "changed,name,reminder_ref,reminder_state" && name(value.name)) return { ...value };
  if (keys === "active,changed,reminder_ref,reminder_state" && typeof value.active === "boolean") return { ...value };
  if (keys === "changed,days,end_date,reminder_ref,reminder_state,start_date,time" && schedule(value)) return { ...value };
  return null;
}
function observation(value, parse, now) {
  const empty = { state: "unknown", current: null, history: null };
  if (!record(value) || !epoch(now)) return empty;
  let state = ["unknown", "pending", "confirmed", "unconfirmed", "stale"].includes(value.state) ? value.state : "unknown";
  const data = parse(value.value);
  if (state === "confirmed") {
    if (!epoch(value.observed_at) || now < value.observed_at - 60 || now >= value.observed_at + 300) state = "stale";
    else if (data === null || !receipt(value.receipt)) state = "unknown";
  }
  const prior = value.last_confirmed, previous = record(prior) ? parse(prior.value) : null;
  return { state, current: state === "confirmed" ? { value: data, observed_at: value.observed_at, receipt: value.receipt } : null,
    history: state !== "confirmed" && record(prior) && previous !== null && epoch(prior.observed_at) && prior.observed_at <= now + 60 ? { value: previous, observed_at: prior.observed_at } : null };
}
export function routineModel(selected, now) {
  const offered = selected?.routine_sources;
  const permitted = allowed(selected, "list_routines") && Array.isArray(offered) && offered.length <= 4 && offered.every(source => sources.includes(source)) && new Set(offered).size === offered.length ? offered : [];
  const payload = record(selected?.routines) ? selected.routines : {};
  const instance = typeof payload.instance_id === "string" && /^[a-f0-9]{32}$/.test(payload.instance_id) ? payload.instance_id : null;
  const model = { instance, sources: permitted.map(source => ({ source, observation: observation(payload.sources?.[source], value => collection(value, source), now) })),
    preference: observation(permitted.includes("legacy") ? payload.notification_preference : null, value => typeof value === "boolean" ? value : null, now),
    change: observation(permitted.includes("protect_me") ? payload.reminder_change : null, change, now),
    smartActivation: observation(permitted.includes("smart") && allowed(selected, "activate_smart_routine") ? payload.smart_activation : null,
      value => smartReview(value, true), now), smartGroups: [],
    programActivation: observation(permitted.includes("legacy") && allowed(selected, "set_program_active") ? payload.program_activation : null, programResult, now),
    programEdit: observation(permitted.includes("legacy") && allowed(selected, "edit_program") ? payload.program_edit : null, programEditResult, now),
    programCreation: observation(permitted.includes("legacy") && allowed(selected, "create_program") ? payload.program_creation : null, programCreationResult, now),
    programDeletion: observation(permitted.includes("legacy") && allowed(selected, "delete_program") ? payload.program_deletion : null, programDeletionResult, now) };
  if (!instance) {
    for (const row of model.sources) row.observation = { state: "unknown", current: null, history: null };
    model.preference = model.change = model.smartActivation = model.programActivation = model.programEdit =
      model.programCreation = model.programDeletion = { state: "unknown", current: null, history: null };
  }
  const smart = model.sources.find(row => row.source === "smart")?.observation.current;
  if (smart) model.smartGroups = smartGroups(smart.value.items);
  return model;
}
export function routineIntent(selected, operation, input, now) {
  const model = routineModel(selected, now);
  if (!epoch(now) || typeof selected?.entry_id !== "string" || !/^[A-Za-z0-9_-]{1,128}$/.test(selected.entry_id) || !record(input)) throw Error("routine_unavailable");
  let action, source, values, previous, reviewedName, changed;
  if (operation === "read") {
    source = input.source; action = "list_routines";
    previous = model.sources.find(row => row.source === source)?.observation.current;
    values = { variant: source };
  } else if (operation === "notify") {
    source = "legacy"; action = "set_routine_notifications"; previous = model.preference.current;
    if (typeof input.desired !== "boolean" || !previous || previous.value !== input.expected || previous.receipt !== input.receipt) throw Error("routine_refresh_required");
    values = { only_failures: input.desired, expected: input.expected };
  } else if (operation === "activate_smart") {
    source = "smart"; action = "activate_smart_routine";
    const roster = model.sources.find(row => row.source === source)?.observation.current;
    if (!roster || roster.receipt !== input.receipt || input.confirm !== true) throw Error("routine_refresh_required");
    const group = model.smartGroups.find(item => item.routine_ref === input.reference && item.routine_state === input.expected);
    if (!group || group.active) throw Error("routine_refresh_required");
    values = { routine_ref: input.reference, expected: input.expected };
    previous = model.smartActivation.current;
  } else if (operation === "program_activation" || operation === "edit_program") {
    source = "legacy";
    const roster = model.sources.find(row => row.source === source)?.observation.current;
    const row = roster?.value.items.find(item => item.program_ref && item.program_ref === input.reference && item.program_state === input.expected);
    if (!row || roster.receipt !== input.receipt || input.confirm !== true) throw Error("routine_refresh_required");
    values = { program_ref: input.reference, expected: input.expected };
    if (operation === "program_activation") {
      if (input.active !== !row.active) throw Error("routine_refresh_required");
      action = "set_program_active";
      values.active = input.active;
      previous = model.programActivation.current;
    } else {
      const timing = schedule(input);
      if (!name(input.name) || !timing) throw Error("routine_invalid_schedule");
      action = "edit_program";
      values = { ...values, name: input.name, ...timing };
      previous = model.programEdit.current;
      changed = input.name !== row.description || timing.start_date !== calendarDate(row.startDate)
        || timing.end_date !== calendarDate(row.endDate) || timing.days !== row.days
        || (timing.time !== row.time && timing.time + ":00" !== row.time);
    }
  } else if (operation === "create_program" || operation === "delete_program") {
    source = "legacy"; action = operation;
    const roster = model.sources.find(row => row.source === source)?.observation.current;
    const preview = roster?.value.program_roster;
    if (!preview || input.roster !== preview.state || input.receipt !== roster.receipt || input.confirm !== true) throw Error("routine_refresh_required");
    if (operation === "create_program") {
      const timing = creationSchedule(input);
      if (!name(input.name) || !preview.actions.includes(input.mode) || !timing) throw Error("routine_invalid_program_creation");
      values = { expected: preview.state, name: input.name, mode: input.mode, ...timing };
      previous = model.programCreation.current;
    } else {
      const row = roster.value.items.find(item => item.program_ref && item.program_ref === input.reference && item.program_state === input.expected);
      if (!row) throw Error("routine_refresh_required");
      values = { program_ref: input.reference, expected: input.expected, roster: preview.state };
      reviewedName = row.description;
      previous = model.programDeletion.current;
    }
  } else if (operation === "create") {
    source = "protect_me"; action = "create_reminder";
    const roster = model.sources.find(row => row.source === source)?.observation.current;
    const preview = roster?.value.creation;
    if (!preview || input.expected !== preview.expected || input.receipt !== roster.receipt || input.confirm !== true) throw Error("routine_refresh_required");
    const timing = creationSchedule(input);
    if (!name(input.name) || !preview.conditions.includes(input.condition) || !timing) throw Error("routine_invalid_creation");
    values = { expected: input.expected, name: input.name, condition: input.condition, ...timing };
    previous = model.change.current;
  } else if (operation === "delete") {
    source = "protect_me"; action = "delete_reminder";
    const roster = model.sources.find(row => row.source === source)?.observation.current;
    if (!roster || roster.receipt !== input.receipt || input.confirm !== true) throw Error("routine_refresh_required");
    const row = roster.value.items.find(row => row.deletion && row.deletion.reminder_ref === input.reference && row.deletion.expected === input.expected);
    if (!row) throw Error("routine_refresh_required");
    values = { reminder_ref: input.reference, expected: input.expected };
    reviewedName = row.description;
    previous = model.change.current;
  } else if (["rename", "activation", "schedule"].includes(operation)) {
    source = "protect_me";
    previous = model.sources.find(row => row.source === source)?.observation.current;
    const row = previous?.value.items.find(row => row.reminder_ref === input.reference && row.reminder_state === input.expected);
    if (!previous || previous.receipt !== input.receipt || !row || input.confirm !== true) throw Error("routine_refresh_required");
    let edit;
    if (operation === "schedule") {
      action = "set_reminder_schedule";
      edit = schedule(input);
    } else if (operation === "activation") {
      action = "set_reminder_active";
      edit = typeof input.active === "boolean" && row.active !== input.active ? { active: input.active } : null;
    } else {
      action = "rename_reminder";
      edit = name(input.name) ? { name: input.name } : null;
    }
    if (!edit) throw Error(operation === "schedule" ? "routine_invalid_schedule" : "routine_refresh_required");
    values = { reminder_ref: input.reference, expected: input.expected, ...edit };
    previous = model.change.current;
  } else throw Error("routine_unavailable");
  if (!allowed(selected, action) || !model.sources.some(row => row.source === source)) throw Error("routine_unavailable");
  return { entry: selected.entry_id, instance: model.instance, source, action, values, receipt: previous?.receipt ?? 0,
    ...(reviewedName === undefined ? {} : { reviewedName }), ...(changed === undefined ? {} : { changed }) };
}
export function routineConfirmed(selected, intent, result, now) {
  if (!record(intent) || !record(result) || !allowed(selected, intent.action) || selected.entry_id !== intent.entry) return false;
  const model = routineModel(selected, now);
  if (!model.instance) return false;
  if (intent.action === "list_routines") {
    const current = model.sources.find(row => row.source === intent.source)?.observation.current;
    return !!current && (model.instance !== intent.instance || current.receipt > intent.receipt)
      && Object.keys(result).every(key => ["items", "legal", "notify_only_failures", "creation", "program_roster"].includes(key))
      && Array.isArray(result.items) && result.items.length === current.value.items.length;
  }
  if (model.instance !== intent.instance) return false;
  if (intent.action === "set_routine_notifications") {
    const current = model.preference.current;
    return !!current && current.receipt > intent.receipt && current.value === intent.values.only_failures && result.notify_only_failures === current.value
      && typeof result.changed === "boolean" && Object.keys(result).sort().join() === "changed,notify_only_failures";
  }
  if (intent.action === "activate_smart_routine") {
    const current = model.smartActivation.current;
    return !!current && current.receipt > intent.receipt && current.value.routine_ref === intent.values.routine_ref
      && current.value.changed === true && smartReview(result, true) !== null
      && Object.keys(current.value).every(key => current.value[key] === result[key]);
  }
  if (intent.action === "set_program_active") {
    const current = model.programActivation.current;
    return !!current && current.receipt > intent.receipt && current.value.program_ref === intent.values.program_ref
      && current.value.active === intent.values.active && current.value.changed === true && programResult(result) !== null
      && current.value.program_state !== intent.values.expected
      && Object.keys(current.value).every(key => current.value[key] === result[key]);
  }
  if (intent.action === "edit_program") {
    const current = model.programEdit.current;
    return !!current && current.receipt > intent.receipt && current.value.program_ref === intent.values.program_ref
      && current.value.changed === intent.changed && programEditResult(result) !== null
      && (current.value.program_state !== intent.values.expected) === intent.changed
      && programEditFields.every(key => current.value[key] === intent.values[key])
      && Object.keys(current.value).every(key => current.value[key] === result[key]);
  }
  if (intent.action === "create_program") {
    const current = model.programCreation.current;
    return !!current && current.receipt > intent.receipt && programCreationResult(result) !== null
      && programCreationFields.every(key => current.value[key] === intent.values[key])
      && Object.keys(current.value).every(key => current.value[key] === result[key]);
  }
  if (intent.action === "delete_program") {
    const current = model.programDeletion.current;
    const expected = { deleted: true, program_ref: intent.values.program_ref, program_state: intent.values.expected, name: intent.reviewedName };
    return !!current && current.receipt > intent.receipt && programDeletionResult(result) !== null
      && Object.keys(expected).every(key => current.value[key] === expected[key] && result[key] === expected[key]);
  }
  if (intent.action === "create_reminder") {
    const current = model.change.current;
    return !!current && current.receipt > intent.receipt && current.value.created === true && change(result)?.created === true
      && creationFields.every(field => current.value[field] === intent.values[field])
      && Object.keys(current.value).every(field => current.value[field] === result[field]);
  }
  if (intent.action === "delete_reminder") {
    const current = model.change.current;
    const expected = { deleted: true, reminder_ref: intent.values.reminder_ref, deletion_state: intent.values.expected, name: intent.reviewedName };
    return !!current && current.receipt > intent.receipt && change(result)?.deleted === true
      && Object.entries(expected).every(([key, value]) => current.value[key] === value && result[key] === value);
  }
  const fields = reminderEdits.get(intent.action);
  if (fields) {
    const current = model.change.current;
    return !!current && current.receipt > intent.receipt && current.value.reminder_ref === intent.values.reminder_ref
      && fields.every(field => Object.hasOwn(current.value, field) && current.value[field] === intent.values[field] && current.value[field] === result[field])
      && current.value.reminder_state === result.reminder_state && current.value.changed === result.changed
      && Object.keys(result).sort().join() === [...fields, "changed", "reminder_state"].sort().join();
  }
  return false;
}
