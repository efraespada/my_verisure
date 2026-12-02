// Bounded presentation and edit construction for HA's shared panel observations.
const record = value => value !== null && typeof value === "object" && !Array.isArray(value);
const time = value => Number.isInteger(value) && value >= 0 && value <= 9999;
const epoch = value => typeof value === "number" && Number.isFinite(value) && value >= 0;
const fields = {
  legacy: ["entry_time_total", "exit_time_total", "entry_time_partial", "exit_time_partial"],
  partitioned: ["entry_time", "exit_time"],
};
const action = kind => kind === "legacy" ? "set_entry_exit_delays" : "set_partition_delays";
const direction = field => field.startsWith("entry") ? "entry" : "exit";
const unknown = () => ({ state: "unknown", value: null, source: null, observed_at: null, last_confirmed: null });
const id = value => typeof value === "string" && /^[A-Za-z0-9_-]{1,48}$/.test(value);
const label = (value, fallback) => typeof value === "string" && value.trim() && value.length <= 128 && !/[\p{C}]/u.test(value) ? value.trim() : fallback;

function observation(value, now) {
  if (!record(value)) return unknown();
  const states = ["unknown", "pending", "confirmed", "unconfirmed", "stale"];
  let state = states.includes(value.state) ? value.state : "unknown";
  const source = ["panel_configuration", "alarm_partitions"].includes(value.source) ? value.source : null;
  const observed = epoch(value.observed_at) ? value.observed_at : null;
  if (state === "confirmed") {
    if (observed === null || now < observed - 60 || now >= observed + 300) state = "stale";
    else if (!time(value.value) || source === null) state = "unknown";
  }
  const history = value.last_confirmed;
  return { state, value: state === "confirmed" ? value.value : null, source, observed_at: observed,
    last_confirmed: record(history) && time(history.value) && epoch(history.observed_at)
      ? { value: history.value, observed_at: history.observed_at } : null };
}

export function delayAllowed(selected, operation) {
  return !!selected && selected.reason === null && Array.isArray(selected.actions) && selected.actions.includes(operation);
}

export function panelDelays(selected, now) {
  const empty = { kind: null, read: unknown(), resources: [], choices: { entry: [], exit: [] } };
  const payload = selected?.panel_delays;
  if (!record(payload) || !Object.hasOwn(fields, payload.kind) || !Array.isArray(payload.resources) || payload.resources.length > 512) return empty;
  const choices = { entry: [], exit: [] };
  if (record(selected.delay_write_options)) {
    for (const direction of ["entry", "exit"]) {
      const offered = selected.delay_write_options[direction];
      if (Array.isArray(offered) && offered.length <= 10000 && offered.every(time) && new Set(offered).size === offered.length)
        choices[direction] = [...offered].sort((a, b) => a - b);
    }
  }
  const resources = [], seen = new Set();
  for (const row of payload.resources) {
    if (!record(row) || row.kind !== payload.kind || typeof row.reference !== "string" || !/^panel_[a-f0-9]{64}$/.test(row.reference) || seen.has(row.reference)
        || !record(row.settings) || fields[payload.kind].some(field => !Object.hasOwn(row.settings, field))
        || payload.kind === "partitioned" && (!id(row.partition_id) || !id(row.mode_id))) return empty;
    seen.add(row.reference);
    resources.push({ reference: row.reference, kind: payload.kind, partition_id: row.partition_id, mode_id: row.mode_id,
      partition_name: label(row.partition_name, row.partition_id), mode_label: label(row.mode_label, row.mode_id),
      settings: Object.fromEntries(fields[payload.kind].map(field => [field, observation(row.settings[field], now)])) });
  }
  if (payload.kind === "legacy" && resources.length > 1) return empty;
  return { kind: payload.kind, read: observation(payload.read, now), resources, choices };
}

export function delayBaseline(row, choices) {
  const names = fields[row.kind];
  if (!names || names.some(field => row.settings[field].state !== "confirmed" || !choices[direction(field)].includes(row.settings[field].value))) return null;
  return Object.fromEntries(names.map(field => [field, row.settings[field].value]));
}

export function delayChange(selected, reference, field, option, expected, now) {
  const model = panelDelays(selected, now);
  const row = model.resources.find(row => row.reference === reference);
  if (!row || !fields[row.kind].includes(field) || !delayAllowed(selected, action(row.kind)) || typeof option !== "string"
      || !model.choices[direction(field)].some(value => String(value) === option)) throw Error("delay_unavailable");
  const baseline = delayBaseline(row, model.choices);
  if (baseline === null || !record(expected) || Object.keys(expected).length !== fields[row.kind].length
      || fields[row.kind].some(field => expected[field] !== baseline[field])) throw Error("delay_conflict");
  return { action: action(row.kind), values: row.kind === "legacy"
    ? { ...baseline, [field]: Number(option), expected: baseline }
    : { partition_id: row.partition_id, mode_id: row.mode_id, [field]: Number(option), expected: baseline } };
}

export function delayConfirmed(selected, operation, values, result, now) {
  if (!delayAllowed(selected, operation) || !record(result)) return false;
  const model = panelDelays(selected, now);
  if (operation === "get_entry_exit_delays") {
    return model.read.state === "confirmed" && (model.kind === "legacy"
      ? Object.keys(result).length === 5 && fields.legacy.every(field => result[field] === null || time(result[field])) && Object.hasOwn(result, "write_options")
      : model.kind === "partitioned" && Array.isArray(result.partitions));
  }
  const kind = operation === "set_entry_exit_delays" ? "legacy" : "partitioned";
  if (model.kind !== kind || Object.keys(result).length !== 4) return false;
  const row = model.resources.find(row => kind === "legacy" || row.partition_id === values.partition_id && row.mode_id === values.mode_id);
  if (!row || kind === "partitioned" && (result.partition_id !== values.partition_id || result.mode_id !== values.mode_id)) return false;
  return fields[kind].every(field => time(result[field]) && row.settings[field].state === "confirmed" && row.settings[field].value === result[field])
    && Object.entries(values).every(([key, value]) => key === "expected" || result[key] === value);
}
