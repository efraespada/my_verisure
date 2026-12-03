import { calendarDate } from "./routines.js";

const record = value => value !== null && typeof value === "object" && !Array.isArray(value);
const integer = (value, max, min = 0) => Number.isSafeInteger(value) && value >= min && value <= max;
const epoch = value => typeof value === "number" && Number.isFinite(value) && value >= 0;
const digest = value => typeof value === "string" && /^[a-f0-9]{64}$/.test(value);
const exact = (value, keys) => record(value) && Object.keys(value).sort().join() === [...keys].sort().join();
const text = (value, max, multiline = false) => typeof value === "string" && [...value].length <= max
  && !/[\p{C}\p{Z}]/u.test((multiline ? value.replaceAll("\n", " ").replaceAll("\t", " ") : value).replaceAll(" ", ""));
const kind = value => value === null || integer(value, 999999) || text(value, 64);
const flag = value => value === null || typeof value === "boolean";
const same = (left, right) => JSON.stringify(left) === JSON.stringify(right);
const actions = { activity: "list_activity", inbox_ALARM: "list_inbox", inbox_EVENT: "list_inbox", counts: "get_inbox_counts" };
const allowed = (selected, source) => selected?.reason === null && Array.isArray(selected.actions) && selected.actions.includes(actions[source]);

// Static group membership from official module 87643; this never dispatches a mode.
export const historyGroups = Object.freeze({
  alarm_status: Object.freeze([31, 38, 39, 312, 32, 40, 44, 46, 47, 311, 7, 8, 9, 10, 11, 12, 1, 2, 700, 701, 702, 720, 721, 722, 723, 724, 730, 731, 732, 733, 734, 740, 741, 742, 743, 744, 800, 801, 802, 820, 821, 822, 823, 824, 830, 831, 832, 833, 834, 840, 841, 842, 843, 844, 70, 71]),
  powercuts: Object.freeze([26, 25]), warnings: Object.freeze([13, 14, 15, 23, 24, 241, 29, 33, 45, 19, 18, 56, 57, 58, 59, 60, 35, 331]),
  media: Object.freeze([16, 17, 18, 19, 14, 1095, 95, 595, 96, 506]), keys: Object.freeze([1, 2, 7, 8, 41, 42, 202, 203, 204, 205]),
  doorlocks: Object.freeze([325, 323, 324, 326, 327, 328, 329, 315, 316, 317, 318, 319, 320, 321, 322, 330, 72, 509, 360, 361, 362, 363, 364]),
});

function activityQuery(input, raw) {
  const keys = raw ? ["offset", "limit", "signal_types", "date_from", "date_to"] : ["groups", "date_from", "date_to", "limit"];
  if (!record(input) || Object.keys(input).some(key => !keys.includes(key))) return null;
  const offset = raw ? input.offset : 0, limit = Object.hasOwn(input, "limit") ? input.limit : 30;
  if (!integer(offset, 10000) || !integer(limit, 30, 1)) return null;
  let signals;
  if (raw) signals = input.signal_types;
  else {
    const groups = Object.hasOwn(input, "groups") ? input.groups : ["all"];
    if (!Array.isArray(groups) || !groups.length || groups.length > 7 || groups.some(group => group !== "all" && !Object.hasOwn(historyGroups, group))
      || groups.includes("all") && groups.some(group => group !== "all")) return null;
    signals = groups.includes("all") ? [0] : groups.flatMap(group => historyGroups[group]);
  }
  if (!Array.isArray(signals) || !signals.length || signals.length > 128 || signals.some(value => !integer(value, 999999)) || signals.includes(0) && signals.some(value => value !== 0)) return null;
  const query = { offset, limit, signal_types: [...new Set(signals)].sort((a, b) => a - b) };
  for (const key of ["date_from", "date_to"]) if (Object.hasOwn(input, key)) {
    if (typeof input[key] !== "string" || calendarDate(input[key]) !== input[key]) return null;
    query[key] = input[key];
  }
  if (query.date_from && query.date_to && query.date_from > query.date_to) return null;
  return query;
}
function queryFor(source, input, raw = true) {
  if (source === "activity") return activityQuery(input, raw);
  if (source === "counts") return exact(input, []) ? {} : null;
  const category = source.slice(6);
  return raw ? exact(input, ["category", "page"]) && input.category === category && integer(input.page, 9999) ? { category, page: input.page } : null
    : exact(input, []) ? { category, page: 0 } : null;
}
function rows(source, value) {
  if (!Array.isArray(value) || value.length > 200) return null;
  const inbox = source.startsWith("inbox_"), texts = inbox ? { title: 256, body: 8192, occurred_at: 64 } : { title: 128, device_name: 128, actor: 128, source: 128, occurred_at: 64 };
  const flags = inbox ? ["unread"] : ["has_media", "incident_reported"], kinds = inbox ? [] : ["kind", "signal_type"];
  const keys = ["reference", ...Object.keys(texts), ...flags, ...kinds], seen = new Set(), result = [];
  for (const row of value) {
    if (!exact(row, keys) || row.reference !== null && (!digest(row.reference) || seen.has(row.reference))
      || Object.entries(texts).some(([key, max]) => row[key] !== null && !text(row[key], max, key === "body"))
      || flags.some(key => !flag(row[key])) || kinds.some(key => !kind(row[key]))) return null;
    if (row.reference !== null) seen.add(row.reference);
    result.push({ ...row });
  }
  return result;
}
function valueFor(source, value, now) {
  if (!record(value)) return null;
  const query = queryFor(source, value.query);
  if (!query || !same(query, value.query)) return null;
  if (source === "counts") {
    if (!exact(value, ["categories", "reported_unread", "query"]) || !Array.isArray(value.categories) || value.categories.length > 32) return null;
    const seen = new Set(), categories = []; let total = 0;
    for (const row of value.categories) {
      if (!exact(row, ["category", "unread"]) || typeof row.category !== "string" || !/^[A-Z][A-Z0-9_]{0,31}$/.test(row.category) || seen.has(row.category)
        || row.unread !== null && !integer(row.unread, 1000000)) return null;
      seen.add(row.category); categories.push({ ...row }); total = total === null || row.unread === null ? null : total + row.unread;
    }
    return value.reported_unread === total ? { categories, reported_unread: total, query } : null;
  }
  const inbox = source.startsWith("inbox_"), keys = inbox ? ["category", "page", "pages"] : ["offset", "limit", "more_possible"];
  if (!exact(value, [...keys, "items", "pages_read", "capped", "query"]) || typeof value.capped !== "boolean") return null;
  if (inbox ? value.category !== query.category || value.page !== query.page || !integer(value.pages, 10000) || value.pages === 0 && value.page !== 0 || value.pages > 0 && value.page >= value.pages
    : value.offset !== query.offset || value.limit !== query.limit || typeof value.more_possible !== "boolean") return null;
  const items = rows(source, value.items);
  if (items === null || inbox && value.pages === 0 && items.length) return null;
  if (!Array.isArray(value.pages_read) || !value.pages_read.length || value.pages_read.length > 20) return null;
  const pages = []; let added = 0, previous = -1;
  for (const page of value.pages_read) {
    if (!exact(page, ["position", "observed_at", "added"]) || !integer(page.position, 10000) || page.position <= previous
      || !epoch(page.observed_at) || page.observed_at > now + 60 || !integer(page.added, 200)) return null;
    previous = page.position; added += page.added; pages.push({ ...page });
  }
  if (added !== items.length || previous !== (inbox ? query.page : query.offset)) return null;
  return { ...Object.fromEntries(keys.map(key => [key, value[key]])), items, pages_read: pages, capped: value.capped, query };
}
function observation(source, value, now) {
  const empty = { state: "unknown", current: null, history: null, next_cursor: null };
  if (!record(value) || !epoch(now)) return empty;
  let state = ["unknown", "pending", "confirmed", "unconfirmed", "stale"].includes(value.state) ? value.state : "unknown";
  const parsed = valueFor(source, value.value, now), prior = value.last_confirmed, old = record(prior) ? valueFor(source, prior.value, now) : null;
  if (state === "confirmed") {
    if (!epoch(value.observed_at) || value.observed_at > now + 60 || now >= value.observed_at + 300) state = "stale";
    else if (!parsed || !integer(value.receipt, Number.MAX_SAFE_INTEGER, 1)) state = "unknown";
  }
  const current = state === "confirmed" ? { value: parsed, observed_at: value.observed_at, receipt: value.receipt } : null;
  const history = !current && old && epoch(prior.observed_at) && prior.observed_at <= now + 60 ? { value: old, observed_at: prior.observed_at } : null;
  const more = current && source !== "counts" && !parsed.capped && (source === "activity" ? parsed.more_possible : parsed.page + 1 < parsed.pages);
  return { state, current, history, next_cursor: more && digest(value.next_cursor) ? value.next_cursor : null };
}
export function historyModel(selected, now) {
  const payload = record(selected?.history) ? selected.history : {}, id = payload.instance_id;
  const instance = typeof id === "string" && /^[a-f0-9]{32}$/.test(id) ? id : null;
  return { instance, sources: Object.keys(actions).filter(source => allowed(selected, source)).map(source => ({ source,
    observation: observation(source, instance ? payload.sources?.[source] : null, now) })) };
}
export function inboxSelections(selected, model, source) {
  const targets = new Map();
  if (!["inbox_ALARM", "inbox_EVENT"].includes(source)
    || !Array.isArray(selected?.private_actions) || !selected.private_actions.includes("inbox_read_state")) return targets;
  const current = model.sources.find(item => item.source === source)?.observation.current;
  const editable = selected.history?.sources?.[source]?.editable;
  if (!current || !Array.isArray(editable) || editable.length > 200) return targets;
  const admitted = new Set(editable);
  for (const row of current.value.items) {
    if (digest(row.reference) && admitted.has(row.reference) && typeof row.unread === "boolean" && row.occurred_at?.trim()) {
      targets.set(row.reference, { instance: model.instance, category: current.value.category, receipt: current.receipt, reference: row.reference });
    }
  }
  return targets;
}
export function historyIntent(selected, source, input, now) {
  if (!epoch(now) || !Object.hasOwn(actions, source) || !allowed(selected, source) || typeof selected?.entry_id !== "string"
    || !/^[A-Za-z0-9_-]{1,128}$/.test(selected.entry_id) || !record(input)) throw Error("history_read_required");
  const model = historyModel(selected, now), observed = model.sources.find(row => row.source === source).observation;
  let values, query;
  if (Object.hasOwn(input, "cursor")) {
    if (!exact(input, ["cursor"]) || source === "counts" || !observed.current || !observed.next_cursor || input.cursor !== observed.next_cursor) throw Error("history_read_required");
    values = { cursor: input.cursor }; query = { ...observed.current.value.query };
    if (source === "activity") query.offset += query.limit; else query.page++;
  } else {
    query = queryFor(source, input, false);
    if (!query) throw Error("history_read_required");
    values = structuredClone(query);
  }
  return { entry: selected.entry_id, instance: model.instance, source, action: actions[source], values, query, receipt: observed.current?.receipt ?? 0 };
}
export function historyConfirmed(selected, intent, result, now) {
  if (!record(intent) || !record(result) || !Object.hasOwn(actions, intent.source) || !allowed(selected, intent.source) || selected.entry_id !== intent.entry) return false;
  const model = historyModel(selected, now), current = model.sources.find(row => row.source === intent.source)?.observation.current;
  if (!model.instance || !current || model.instance === intent.instance && current.receipt <= intent.receipt || Object.hasOwn(intent.values, "cursor") && model.instance !== intent.instance
    || !same(current.value.query, intent.query)) return false;
  const { observation: acknowledgement, ...payload } = result;
  if (!exact(acknowledgement, ["instance_id", "source", "receipt"]) || acknowledgement.instance_id !== model.instance
    || acknowledgement.source !== intent.source || acknowledgement.receipt !== current.receipt) return false;
  const expected = Object.fromEntries(Object.entries(current.value).filter(([key]) => !["query", "pages_read", "capped"].includes(key)));
  if (intent.source === "counts") return same(expected, payload);
  if (!exact(payload, Object.keys(expected)) || !Array.isArray(payload.items) || payload.items.length > (intent.source === "activity" ? current.value.limit : 200)
    || payload.items.length < current.value.pages_read.at(-1).added || rows(intent.source, payload.items) === null) return false;
  const { items, ...metadata } = payload, { items: known, ...wanted } = expected;
  return same(metadata, wanted) && (current.value.capped || items.every(row => known.some(item => same(item, row))));
}
