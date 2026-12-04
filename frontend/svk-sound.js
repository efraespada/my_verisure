import { PrivateInstallationRead, privateInstallationScope } from "./private-installation-read.js";
import { exact } from "./private-rest-flow.js";

const unavailable = "svk_sound_unavailable";
const soundLevels = [62, 70, 77, 85];
const levelsByField = { entry_exit: soundLevels, general: soundLevels, voice: [67, 75, 82, 90] };
const presets = ["low", "medium", "high", "very_high"];
export const svkSoundFields = Object.keys(levelsByField);

const reference = value => typeof value === "string" && /^physical_[a-f0-9]{64}$/.test(value);

export function svkSoundScope(selected) {
  return selected?.reason === null ? privateInstallationScope(selected, "svk_sound_scope") : null;
}

export function svkSoundDevices(selected) {
  const targets = selected?.svk_sound_devices;
  if (!svkSoundScope(selected) || !Array.isArray(targets) || targets.length > 64 || !Array.isArray(selected.devices)) return [];
  return selected.devices.filter(row => row?.family === "VV" && row.active === true
    && reference(row.reference) && targets.includes(row.reference));
}

export function svkSoundPreset(field, level) {
  return Object.hasOwn(levelsByField, field) ? presets[levelsByField[field].indexOf(level)] ?? null : null;
}

function parse(result, target) {
  if (result.reference !== target || !exact(result.levels, svkSoundFields)
    || svkSoundFields.some(field => result.levels[field] !== null && !svkSoundPreset(field, result.levels[field]))
    || !Number.isFinite(result.received_at) || result.received_at <= 0 || result.received_at > 253402300799) throw Error(unavailable);
  return { reference: target, levels: { ...result.levels }, receivedAt: result.received_at };
}

export class SvkSoundRead extends PrivateInstallationRead {
  constructor(send, changed, now) {
    super(send, changed, now, {
      scope: svkSoundScope,
      path: "svk_sound",
      fields: ["reference", "levels", "received_at"],
      errors: { 409: "svk_sound_verification", 503: "svk_sound_paused", unavailable },
      project: parse,
    });
  }

  async readKeypad(selected, target) {
    if (!svkSoundDevices(selected).some(row => row.reference === target)) return;
    return this.exchange(selected, { method: "POST", headers: { "X-My-Verisure-Device": target.slice(9) } }, target);
  }
}
