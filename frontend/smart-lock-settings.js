import { PrivateInstallationRead, privateInstallationScope } from "./private-installation-read.js";
import { exact } from "./private-rest-flow.js";

const unavailable = "smart_lock_settings_unavailable";
export const smartLockAutolockTimes = Object.freeze([30, 60, 300, 600, 900, 1200, 1800]);
const delays = new Set(smartLockAutolockTimes);
export const doorAssistantTimes = Object.freeze([0, 3, 5, 10, 15]);
const referencePattern = /^physical_[a-f0-9]{64}$/;
const fields = ["reference", "settings", "received_at"];
const reviewFields = [...fields, "review", "changed"];
const preparedFields = [...reviewFields, "autolock_editable"];

export function smartLockSettingsScope(selected) {
  return selected?.reason === null ? privateInstallationScope(selected, "smart_lock_settings_scope") : null;
}

export function smartLockSettingsDevices(selected) {
  const allowed = selected?.smart_lock_settings_devices;
  if (!smartLockSettingsScope(selected) || !Array.isArray(allowed) || allowed.length > 64 || !Array.isArray(selected.devices)) return [];
  return selected.devices.filter(device => device?.family === "DR" && device.active === true
    && typeof device.reference === "string" && referencePattern.test(device.reference) && allowed.includes(device.reference));
}

function project({ settings, reference, received_at, review, changed, autolock_editable }, target) {
  if (reference !== target.reference || !Number.isFinite(received_at) || received_at <= 0 || received_at > 253402300799
    || !exact(settings, ["hold_back_latch_time", "autolock"]) || !exact(settings.autolock, ["active", "timeout_seconds"]))
    throw Error(unavailable);
  const latch = settings.hold_back_latch_time, { active, timeout_seconds: timeout } = settings.autolock;
  if ((latch !== null && (!Number.isInteger(latch) || latch < 0 || latch > 15))
      || (active !== null && typeof active !== "boolean") || (timeout !== null && !delays.has(timeout))) throw Error(unavailable);
  const row = { reference, latch, active, timeout, receivedAt: received_at };
  if (target.change) {
    const { seconds, active: enabled, timeout_seconds: delay } = target.change;
    if (review !== null || typeof changed !== "boolean" || (seconds !== undefined && latch !== seconds)
      || (enabled !== undefined && active !== enabled) || (delay !== undefined && timeout !== delay)) throw Error(unavailable);
    return { ...row, review, changed, autolockChanged: seconds === undefined };
  }
  if (target.prepare) {
    if (changed !== null || typeof autolock_editable !== "boolean"
      || (review !== null && (typeof review !== "string" || !/^[a-f0-9]{32}$/.test(review) || !doorAssistantTimes.includes(latch)))
      || (autolock_editable && (review === null || typeof active !== "boolean" || !delays.has(timeout)))) throw Error(unavailable);
    return { ...row, review, changed, autolockEditable: autolock_editable };
  }
  return row;
}

export class SmartLockSettingsRead extends PrivateInstallationRead {
  constructor(send, changed, now) {
    super(send, changed, now, {
      scope: smartLockSettingsScope, path: "smart_lock_settings", fields, project,
      errors: { 409: "smart_lock_status_verification", 412: "smart_lock_assistant_unconfirmed",
        428: "smart_lock_assistant_accepted_verification", 503: "smart_lock_status_paused", unavailable },
    });
  }

  async readLock(selected, reference) {
    if (!smartLockSettingsDevices(selected).some(device => device.reference === reference)) return;
    const prepare = selected.smart_lock_assistant_edit === true;
    const headers = { "X-My-Verisure-Device": reference.slice(9) };
    if (prepare) headers["X-My-Verisure-Review"] = "settings";
    return this.exchange(selected, { method: "POST", headers }, { reference, prepare }, prepare ? preparedFields : fields);
  }

  chooseAssistant(seconds) {
    const state = this.state;
    if (!state?.rows?.review || state.pending || !doorAssistantTimes.includes(seconds)) return;
    state.draft = { seconds };
    this.changed();
  }

  chooseAutolock(field, value) {
    const state = this.state;
    if (!state?.rows?.review || !state.rows.autolockEditable || state.pending
      || !(field === "active" && typeof value === "boolean" || field === "timeout_seconds" && delays.has(value))) return;
    state.draft = { [field]: value };
    this.changed();
  }

  cancelChange() {
    if (this.state?.draft === undefined) return;
    delete this.state.draft;
    this.changed();
  }

  async saveSettings(selected, reference) {
    this.reconcile(selected);
    const state = this.state;
    if (selected?.smart_lock_assistant_edit !== true || !state?.rows?.review || state.rows.reference !== reference
      || !state.draft || (state.draft.seconds === undefined && !state.rows.autolockEditable)
      || !smartLockSettingsDevices(selected).some(device => device.reference === reference)) return;
    const change = state.draft;
    return this.exchange(selected, {
      method: "PUT",
      headers: { "Content-Type": "application/json", "X-My-Verisure-Device": reference.slice(9),
        "X-My-Verisure-Review": state.rows.review },
      body: JSON.stringify(change),
    }, { reference, change }, reviewFields);
  }
}
