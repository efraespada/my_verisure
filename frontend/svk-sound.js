import { PrivateInstallationRead, privateInstallationScope } from "./private-installation-read.js";
import { exact } from "./private-rest-flow.js";

const unavailable = "svk_sound_unavailable";
const soundLevels = [62, 70, 77, 85];
const levelsByField = { entry_exit: soundLevels, general: soundLevels, voice: [67, 75, 82, 90] };
const presets = ["low", "medium", "high", "very_high"];
export const svkSoundFields = Object.keys(levelsByField);
const reviewId = /^[a-f0-9]{32}$/;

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

export function svkSoundOptions(field) {
  return levelsByField[field].map((level, index) => ({ level, preset: presets[index] }));
}

function parse(result, target) {
  const { review, changed } = result;
  if (result.reference !== target.reference || !exact(result.levels, svkSoundFields)
    || svkSoundFields.some(field => result.levels[field] !== null && !svkSoundPreset(field, result.levels[field]))
    || review !== null && (typeof review !== "string" || !reviewId.test(review) || Object.values(result.levels).includes(null))
    || !Number.isFinite(result.received_at) || result.received_at <= 0 || result.received_at > 253402300799) throw Error(unavailable);
  if (target.desired === undefined ? changed !== null : typeof changed !== "boolean" || review === null
    || svkSoundFields.some(field => target.desired[field] !== result.levels[field])) throw Error(unavailable);
  return { reference: target.reference, levels: { ...result.levels }, receivedAt: result.received_at, review, changed };
}

export class SvkSoundRead extends PrivateInstallationRead {
  constructor(send, changed, now) {
    super(send, changed, now, {
      scope: svkSoundScope,
      path: "svk_sound",
      fields: ["reference", "levels", "received_at", "review", "changed"],
      errors: { 409: "svk_sound_verification", 412: "svk_sound_unconfirmed", 428: "svk_sound_verify_result", 503: "svk_sound_paused", unavailable },
      project: parse,
    });
  }

  async readKeypad(selected, target) {
    if (!svkSoundDevices(selected).some(row => row.reference === target)) return;
    return this.exchange(selected, { method: "POST", headers: { "X-My-Verisure-Device": target.slice(9) } }, { reference: target });
  }

  edit(selected, review, field, level) {
    this.reconcile(selected);
    const state = this.state;
    if (!state?.rows?.review || state.rows.review !== review || !svkSoundPreset(field, level)) return;
    state.draft = { ...(state.draft ?? state.rows.levels), [field]: level };
    this.changed();
  }

  async save(selected, review) {
    this.reconcile(selected);
    const state = this.state;
    if (!state?.rows?.review || state.rows.review !== review || !state.draft
      || svkSoundFields.every(field => state.draft[field] === state.rows.levels[field])) return;
    const { reference } = state.rows, desired = state.draft;
    await this.exchange(selected, {
      method: "PUT",
      headers: { "X-My-Verisure-Device": reference.slice(9), "X-My-Verisure-Review": review, "Content-Type": "application/json" },
      body: JSON.stringify(desired),
    }, { reference, desired });
  }
}
