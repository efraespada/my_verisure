// The provider date describes the report. The HA receipt determines freshness.
const exact = (value, keys) => value !== null && typeof value === "object" && !Array.isArray(value)
  && Object.keys(value).length === keys.length && keys.every(key => Object.hasOwn(value, key));
const object = value => value !== null && typeof value === "object" && !Array.isArray(value);
const reference = value => typeof value === "string" && /^physical_[a-f0-9]{64}$/.test(value);
const time = value => typeof value === "number" && Number.isFinite(value) && value >= 0;
const printable = value => typeof value === "string" && value.trim() && [...value].length <= 64 && !/[\p{C}\p{Zl}\p{Zp}]/u.test(value);

function contact(value) {
  if (!exact(value, ["open", "reported_at"]) || value.open !== null && typeof value.open !== "boolean") return null;
  const date = value.reported_at;
  if (date !== null && (value.open === null || !printable(date) && (!Number.isSafeInteger(date) || date < 0))) return null;
  return { open: value.open, reported_at: date };
}

export function contactsAllowed(selected) {
  return selected?.reason === null && Array.isArray(selected.actions) && selected.actions.includes("get_contact_states");
}

export function contactModel(selected, now) {
  if (!contactsAllowed(selected)) return { state: "unknown", observedAt: null, rows: [] };
  const observation = selected.contact_states;
  const notes = ["unknown", "pending", "confirmed", "unconfirmed", "stale"];
  let state = notes.includes(observation?.state) ? observation.state : "unknown";
  const received = observation?.observed_at;
  if (state === "confirmed" && (!time(received) || !time(now) || received > now + 60 || now >= received + 300)) state = "stale";
  const entries = object(observation?.contacts) ? observation.contacts : {};
  const rows = [], seen = new Set();
  for (const device of Array.isArray(selected.devices) ? selected.devices : []) {
    if (!reference(device?.reference) || seen.has(device.reference) || !Object.hasOwn(entries, device.reference)) continue;
    seen.add(device.reference);
    const reading = state === "confirmed" ? contact(entries[device.reference]) : null;
    rows.push({ reference: device.reference, alias: device.alias ?? null, open: reading?.open ?? null, reportedAt: reading?.reported_at ?? null });
  }
  return { state, observedAt: state === "confirmed" ? received : null, rows };
}

export function contactReadConfirmed(selected, response, now) {
  if (!exact(response, ["contacts", "observed_at"]) || !object(response.contacts)) return false;
  const model = contactModel(selected, now);
  if (model.state !== "confirmed" || model.observedAt !== response.observed_at) return false;
  const contacts = selected.contact_states.contacts;
  if (!object(contacts)) return false;
  const keys = Object.keys(contacts);
  return keys.length > 0 && keys.length <= 512 && exact(response.contacts, keys) && keys.every(key => {
    const actual = contact(response.contacts[key]), expected = contact(contacts[key]);
    return reference(key) && actual !== null && expected !== null
      && actual.open === expected.open && actual.reported_at === expected.reported_at;
  });
}
