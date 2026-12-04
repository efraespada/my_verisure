import { PrivateInstallationRead, privateInstallationScope } from "./private-installation-read.js";
import { exact } from "./private-rest-flow.js";

const unavailable = "smart_lock_settings_unavailable";
const delays = new Set([30, 60, 300, 600, 900, 1200, 1800]);
const referencePattern = /^physical_[a-f0-9]{64}$/;

export function smartLockSettingsScope(selected) {
  return selected?.reason === null ? privateInstallationScope(selected, "smart_lock_settings_scope") : null;
}

export function smartLockSettingsDevices(selected) {
  const allowed = selected?.smart_lock_settings_devices;
  if (!smartLockSettingsScope(selected) || !Array.isArray(allowed) || allowed.length > 64 || !Array.isArray(selected.devices)) return [];
  return selected.devices.filter(device => device?.family === "DR" && device.active === true
    && typeof device.reference === "string" && referencePattern.test(device.reference) && allowed.includes(device.reference));
}

function project({ settings, reference, received_at }, target) {
  if (reference !== target || !Number.isFinite(received_at) || received_at <= 0 || received_at > 253402300799
    || !exact(settings, ["hold_back_latch_time", "autolock"]) || !exact(settings.autolock, ["active", "timeout_seconds"]))
    throw Error(unavailable);
  const latch = settings.hold_back_latch_time, { active, timeout_seconds: timeout } = settings.autolock;
  if ((latch !== null && (!Number.isInteger(latch) || latch < 0 || latch > 15))
      || (active !== null && typeof active !== "boolean") || (timeout !== null && !delays.has(timeout))) throw Error(unavailable);
  return { reference, latch, active, timeout, receivedAt: received_at };
}

export class SmartLockSettingsRead extends PrivateInstallationRead {
  constructor(send, changed, now) {
    super(send, changed, now, {
      scope: smartLockSettingsScope, path: "smart_lock_settings", fields: ["reference", "settings", "received_at"], project,
      errors: { 409: "smart_lock_status_verification", 503: "smart_lock_status_paused", unavailable },
    });
  }

  async readLock(selected, reference) {
    if (!smartLockSettingsDevices(selected).some(device => device.reference === reference)) return;
    return this.exchange(selected, { method: "POST", headers: { "X-My-Verisure-Device": reference.slice(9) } }, reference);
  }
}
