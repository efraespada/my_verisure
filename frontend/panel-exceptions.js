import { PrivateInstallationRead, privateInstallationScope } from "./private-installation-read.js";
import { exact } from "./private-rest-flow.js";

const unavailable = "panel_exceptions_unavailable";
const states = ["unknown", "stale"];
const kinds = ["open_zone", "tamper", "low_battery", "ac_fault", "supervision", "battery_fault", "unknown"];
const unsafeAlias = /[\p{C}\p{Zl}\p{Zp}]|[^\S ]/u;

export function panelExceptionsScope(selected) {
  if (!selected || ![null, "inventory_unavailable"].includes(selected.reason)) return null;
  return privateInstallationScope(selected, "panel_exceptions_scope");
}

function alertRow(row) {
  return exact(row, ["kind", "alias", "device_type"]) && kinds.includes(row.kind)
    && (row.alias === null || (typeof row.alias === "string" && !!row.alias.trim()
      && [...row.alias].length <= 128 && !unsafeAlias.test(row.alias)))
    && (row.device_type === null || (typeof row.device_type === "string" && /^[A-Z0-9]{1,6}$/.test(row.device_type)));
}

function current(reading, now) {
  return reading.state === "reported" && !(reading.observed_at <= now && now < reading.expires_at)
    ? { state: "stale" } : reading;
}

function project({ reading }, wall) {
  if (exact(reading, ["state"]) && states.includes(reading.state)) return reading;
  if (!exact(reading, ["state", "alerts", "incomplete", "observed_at", "expires_at"]) || reading.state !== "reported"
    || !Array.isArray(reading.alerts) || reading.alerts.length > 128 || !reading.alerts.every(alertRow)
    || typeof reading.incomplete !== "boolean" || !Number.isFinite(reading.observed_at)
    || reading.observed_at < 0 || !Number.isFinite(reading.expires_at) || reading.expires_at > 253402300799
    || reading.expires_at <= reading.observed_at) throw Error(unavailable);
  return current(reading, wall());
}

export class PanelExceptionsRead extends PrivateInstallationRead {
  constructor(send, changed, now, wall) {
    super(send, changed, now, {
      scope: panelExceptionsScope, path: "panel_exceptions", fields: ["reading"],
      errors: { unavailable }, project: result => project(result, wall),
    });
    this.wall = wall;
  }

  reading() {
    const reading = this.state?.rows;
    return reading ? current(reading, this.wall()) : null;
  }

  reconcile(selected) {
    super.reconcile(selected);
    const reading = this.reading();
    if (reading && reading !== this.state.rows) {
      this.state.rows = reading;
      this.changed();
    }
  }
}
