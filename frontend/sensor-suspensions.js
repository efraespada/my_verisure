import { PrivateInstallationRead, privateInstallationScope } from "./private-installation-read.js";
import { exact } from "./private-rest-flow.js";
import { calendarDate } from "./routines.js";

const unavailable = "sensor_suspensions_unavailable";
const referencePattern = /^physical_[a-f0-9]{64}$/;
const clock = /^(?:[01][0-9]|2[0-3]):[0-5][0-9](?::[0-5][0-9])?$/;
const states = ["active", "suspended", "unknown"];

export function sensorSuspensionsScope(selected) {
  if (!selected || ![null, "inventory_unavailable"].includes(selected.reason)) return null;
  return privateInstallationScope(selected, "sensor_suspensions_scope");
}

export function sensorSuspensionDevices(selected) {
  const allowed = selected?.sensor_suspensions_devices;
  if (!Array.isArray(allowed) || allowed.length > 128 || !Array.isArray(selected.devices)) return [];
  return selected.devices.filter(device => typeof device?.reference === "string"
    && referencePattern.test(device.reference) && allowed.includes(device.reference));
}

function project({ reading, reference, received_at }, { target, allowed }) {
  if (reference !== target || !Number.isFinite(received_at) || received_at <= 0 || received_at > 253402300799
    || !exact(reading, ["state", "schedules", "omitted"]) || (target === null ? reading.state !== null : !states.includes(reading.state))
    || !Number.isInteger(reading.omitted) || reading.omitted < 0 || !Array.isArray(reading.schedules)
    || reading.schedules.length + reading.omitted > 128) throw Error(unavailable);
  const schedules = reading.schedules.map(row => {
    if (!exact(row, ["reference", "date", "time"])
        || (target === null ? row.reference !== null && !allowed.has(row.reference) : row.reference !== target)
        || (row.date !== null && (typeof row.date !== "string" || calendarDate(row.date) !== row.date))
        || (row.time !== null && (typeof row.time !== "string" || !clock.test(row.time)))) throw Error(unavailable);
    return { ...row };
  });
  if ((reading.state === "active" || reading.state === "suspended") && reading.omitted !== 0
      || reading.state === "suspended" && schedules.length === 0) throw Error(unavailable);
  return { reference, state: reading.state, schedules, omitted: reading.omitted, receivedAt: received_at };
}

export class SensorSuspensionsRead extends PrivateInstallationRead {
  constructor(send, changed, now) {
    super(send, changed, now, {
      scope: sensorSuspensionsScope, path: "sensor_suspensions", fields: ["reference", "reading", "received_at"], project,
      errors: { 409: "smart_lock_status_verification", 503: "smart_lock_status_paused", unavailable },
    });
  }

  async readSelection(selected, target) {
    const allowed = new Set(sensorSuspensionDevices(selected).map(device => device.reference));
    if (target !== null && !allowed.has(target)) return;
    const headers = target === null ? {} : { "X-My-Verisure-Device": target.slice(9) };
    return this.exchange(selected, { method: "POST", headers }, { target, allowed });
  }
}
