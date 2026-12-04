import { PrivateInstallationRead, privateInstallationScope } from "./private-installation-read.js";
import { exact } from "./private-rest-flow.js";

const unavailable = "quick_locking_unavailable";
const referencePattern = /^physical_[a-f0-9]{64}$/;
const reviewPattern = /^[a-f0-9]{32}$/;

export function readerQuickLockingScope(selected) {
  return selected?.reason === null ? privateInstallationScope(selected, "reader_quick_locking_scope") : null;
}

function readerTargets(selected) {
  const allowed = selected?.reader_quick_locking_devices;
  if (!Array.isArray(allowed) || !allowed.length || allowed.length > 64 || new Set(allowed).size !== allowed.length
      || allowed.some(reference => typeof reference !== "string" || !referencePattern.test(reference))
      || !Array.isArray(selected.devices)) return null;
  const references = new Set(allowed);
  const devices = selected.devices.filter(row => row?.family === "VK" && references.has(row.reference));
  const targets = new Map(devices.map(row => [row.reference, row.alias]));
  return devices.length === allowed.length && targets.size === allowed.length ? targets : null;
}

function parse({ reading, received_at: receivedAt, review, changed }, { targets, desired }) {
  if (!exact(reading, ["state", "readers", "omitted"]) || !Array.isArray(reading.readers)
      || !Number.isInteger(reading.omitted) || reading.omitted < 0 || reading.omitted > 64
      || !Number.isFinite(receivedAt) || receivedAt <= 0 || receivedAt > 253402300799) throw Error(unavailable);
  if (desired === undefined ? changed !== null : typeof changed !== "boolean" || review !== null
      || reading.state !== (desired ? "enabled" : "disabled")) throw Error(unavailable);
  if (review !== null && (typeof review !== "string" || !reviewPattern.test(review)
      || !["enabled", "disabled", "mixed"].includes(reading.state))) throw Error(unavailable);
  if (reading.state === "empty") {
    if (reading.readers.length || reading.omitted) throw Error(unavailable);
    return { state: "empty", readers: [], omitted: 0, receivedAt, review, changed };
  }
  if (reading.readers.length !== targets.size) throw Error(unavailable);
  const seen = new Set();
  const readers = reading.readers.map(row => {
    if (!exact(row, ["reference", "enabled"]) || !targets.has(row.reference) || seen.has(row.reference)
        || (row.enabled !== null && typeof row.enabled !== "boolean")) throw Error(unavailable);
    seen.add(row.reference);
    return { alias: targets.get(row.reference), enabled: row.enabled };
  });
  const values = new Set(readers.map(row => row.enabled));
  const state = reading.omitted || values.has(null) ? "unknown"
    : values.size > 1 ? "mixed" : values.has(true) ? "enabled" : "disabled";
  if (reading.state !== state) throw Error(unavailable);
  return { state, readers, omitted: reading.omitted, receivedAt, review, changed };
}

export class ReaderQuickLockingRead extends PrivateInstallationRead {
  constructor(send, changed, now) {
    super(send, changed, now, {
      scope: readerQuickLockingScope, path: "reader_quick_locking", fields: ["reading", "received_at", "review", "changed"],
      errors: { 409: "quick_locking_verification", 412: "quick_locking_unconfirmed", 428: "quick_locking_verify_result",
        503: "quick_locking_paused", unavailable }, project: parse,
    });
  }

  async read(selected) {
    const targets = readerTargets(selected);
    if (targets) return this.exchange(selected, { method: "POST", headers: { "X-My-Verisure-Review": "request" } }, { targets });
  }

  choose(selected, review, enabled) {
    this.reconcile(selected);
    const state = this.state;
    if (!state?.rows?.review || state.rows.review !== review) return;
    const next = enabled === null ? undefined : enabled;
    if (next !== undefined && (typeof next !== "boolean" || state.rows.state === (next ? "enabled" : "disabled"))) return;
    state.draft = next;
    this.changed();
  }

  async save(selected, review) {
    this.reconcile(selected);
    const state = this.state;
    const targets = readerTargets(selected);
    if (!targets || !state?.rows?.review || state.rows.review !== review || typeof state.draft !== "boolean") return;
    const desired = state.draft;
    return this.exchange(selected, {
      method: "PUT", headers: { "X-My-Verisure-Review": review, "Content-Type": "application/json" },
      body: JSON.stringify({ enabled: desired }),
    }, { targets, desired });
  }
}
