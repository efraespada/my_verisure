import { exact } from "./private-rest-flow.js";

export const REMOTE_REVISION_ACTION = "get_last_remote_revision";
const reportLimit = 8 * 1024 * 1024;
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

export function remoteRevisionReport(selected, now) {
  const { date } = remoteRevisionModel(selected, now);
  if (date === null || typeof selected.entry_id !== "string" || !/^[A-Za-z0-9_-]{1,128}$/.test(selected.entry_id)) return null;
  const reference = selected.remote_revision_report_ref;
  if (typeof reference !== "string" || !/^[a-f0-9]{32}$/.test(reference)) return null;
  return { entry: selected.entry_id, date, reference };
}

export async function fetchRemoteRevisionReport(intent, fetchReport) {
  const response = await fetchReport(`/api/my_verisure/remote_revision_report/${intent.entry}`, {
    method: "POST",
    headers: { "X-My-Verisure-Observation": intent.reference },
    cache: "no-store",
    redirect: "error",
  });
  if (response.status === 409) return { notice: "report_intervention" };
  if (response.status === 503) return { notice: "report_paused" };
  if (!response.ok || response.headers.get("Content-Type") !== "application/pdf") throw Error("report_unavailable");
  const blob = await response.blob();
  if (blob.size === 0 || blob.size > reportLimit) throw Error("report_unavailable");
  return { blob, filename: `my-verisure-remote-inspection-${intent.date}.pdf` };
}
