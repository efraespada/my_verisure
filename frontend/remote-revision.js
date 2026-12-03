import { exact } from "./private-rest-flow.js";

export const REMOTE_REVISION_ACTION = "get_last_remote_revision";
const waitingStates = new Set(["unknown", "pending", "unconfirmed", "stale"]);
const unknown = state => ({ state, date: null, observedAt: null });
const time = value => Number.isFinite(value) && value >= 0;

function validDate(value) {
  if (typeof value !== "string" || !/^[0-9]{4}-[0-9]{2}-[0-9]{2}$/.test(value) || value.startsWith("0000")) return false;
  const parsed = new Date(value + "T00:00:00Z");
  return Number.isFinite(parsed.valueOf()) && parsed.toISOString().slice(0, 10) === value;
}

export function remoteRevisionAllowed(selected) {
  return selected?.reason === null && Array.isArray(selected.actions) && selected.actions.includes(REMOTE_REVISION_ACTION);
}

export function remoteRevisionModel(selected, now) {
  if (!remoteRevisionAllowed(selected)) return unknown("unknown");
  const item = selected.last_remote_revision;
  if (!exact(item, ["state", "date", "observed_at"])) return unknown("unknown");
  if (item.state !== "confirmed") return unknown(waitingStates.has(item.state) ? item.state : "unknown");
  const received = item.observed_at;
  if (!time(received) || !time(now) || received > now + 60 || now >= received + 300) return unknown("stale");
  if (item.date !== null && !validDate(item.date)) return unknown("unknown");
  return { state: "confirmed", date: item.date, observedAt: received };
}

export function remoteRevisionConfirmed(selected, response, now) {
  if (!exact(response, ["date", "observed_at"])) return false;
  const model = remoteRevisionModel(selected, now);
  return model.state === "confirmed" && model.date === response.date && model.observedAt === response.observed_at;
}
