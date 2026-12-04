import { PrivateInstallationRead, privateInstallationScope } from "./private-installation-read.js";
import { exact } from "./private-rest-flow.js";

const unavailable = "smart_lock_status_unavailable";
const states = new Set(["unknown", "unlocked", "locked", "blocked", "busy", "connection_error", "battery_error", "timeout"]);
const nonprintable = /[\p{C}\p{Zl}\p{Zp}]|[^\S ]/u;
const isoTimestamp = /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}\+00:00$/;
const alias = value => value === null || typeof value === "string" && !!value.trim()
  && Array.from(value).length <= 128 && !nonprintable.test(value);
const timestamp = value => value === null || typeof value === "string" && isoTimestamp.test(value)
  && new Date(value).toJSON() === value.replace("+00:00", "Z");

export function smartLockStatusScope(selected) {
  return selected?.reason === null ? privateInstallationScope(selected, "smart_lock_status_scope") : null;
}

function parse({ locks }) {
  if (!Array.isArray(locks) || locks.length < 1 || locks.length > 64) throw Error(unavailable);
  return { locks: locks.map(row => {
    if (!exact(row, ["alias", "state", "reported_at"]) || !alias(row.alias)
      || !states.has(row.state) || !timestamp(row.reported_at)) throw Error(unavailable);
    return { ...row };
  }) };
}

export class SmartLockStatusRead extends PrivateInstallationRead {
  constructor(send, changed, now) {
    super(send, changed, now, {
      scope: smartLockStatusScope,
      path: "smart_lock_status",
      fields: ["locks"],
      errors: { 409: "smart_lock_status_verification", 503: "smart_lock_status_paused", unavailable },
      project: parse,
    });
  }
}
