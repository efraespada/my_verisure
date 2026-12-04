import { comfortScope } from "./comfort.js";
import { PrivateInstallationRead } from "./private-installation-read.js";
import { exact } from "./private-rest-flow.js";

const unavailable = "comfort_thresholds_unavailable";
const fields = { temperature_min: 40, temperature_max: 40, humidity_min: 100, humidity_max: 100 };
export const comfortThresholdFields = Object.keys(fields);
const reviewId = /^[a-f0-9]{32}$/;
export const isComfortTarget = value => typeof value === "string" && /^[a-f0-9]{64}$/.test(value);

export function validComfortThresholds(settings) {
  return exact(settings, comfortThresholdFields)
    && comfortThresholdFields.every(field => Number.isInteger(settings[field]) && settings[field] >= 0 && settings[field] <= fields[field])
    && settings.temperature_min < settings.temperature_max && settings.humidity_min < settings.humidity_max;
}

function parse({ target, review, changed, settings }, expected) {
  if (target !== expected.target || !validComfortThresholds(settings)) throw Error(unavailable);
  if (expected.desired === undefined) {
    if (typeof review !== "string" || !reviewId.test(review) || changed !== null) throw Error(unavailable);
  } else if (review !== null || typeof changed !== "boolean"
    || comfortThresholdFields.some(field => settings[field] !== expected.desired[field])) throw Error(unavailable);
  return { target, review, changed, settings };
}

export class ComfortThresholdRead extends PrivateInstallationRead {
  constructor(send, changed, now) {
    super(send, changed, now, {
      scope: comfortScope,
      path: "comfort_thresholds",
      fields: ["target", "settings", "review", "changed"],
      errors: {
        409: "comfort_verification", 412: "comfort_thresholds_reconcile",
        428: "comfort_thresholds_verify_result", 503: "comfort_paused", unavailable,
      },
      project: parse,
    });
  }

  async readDevice(selected, target) {
    if (!isComfortTarget(target)) return;
    await this.exchange(selected, { method: "POST", headers: { "X-My-Verisure-Device": target } }, { target });
  }

  edit(selected, review, field, value) {
    this.reconcile(selected);
    const state = this.state;
    if (!state?.rows?.review || state.rows.review !== review || !Object.hasOwn(fields, field)) return;
    state.draft = { ...(state.draft ?? state.rows.settings), [field]: Number.isFinite(value) ? value : null };
    this.changed();
  }

  canSave() {
    const state = this.state;
    return !!state?.rows?.review && validComfortThresholds(state.draft)
      && comfortThresholdFields.some(field => state.draft[field] !== state.rows.settings[field]);
  }

  async save(selected, review) {
    this.reconcile(selected);
    const state = this.state;
    if (!this.canSave() || state.rows.review !== review) return;
    const { target } = state.rows, desired = state.draft;
    await this.exchange(selected, {
      method: "PUT", headers: {
        "Content-Type": "application/json", "X-My-Verisure-Device": target, "X-My-Verisure-Review": review,
      },
      body: JSON.stringify(desired),
    }, { target, desired });
  }
}
