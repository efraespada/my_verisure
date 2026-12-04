import { PrivateInstallationRead, privateInstallationScope } from "./private-installation-read.js";
import { exact } from "./private-rest-flow.js";
import { historyModel } from "./history.js";

const unavailable = "activity_photo_unavailable";
const maxEncoded = 4 * (Math.ceil(2 * 1024 * 1024 / 3) + 8);
const digest = /^[a-f0-9]{64}$/;
const kinds = new Set(["person", "pet", "bus", "bicycle", "car", "machinery", "motorcycle", "truck", "unknown"]);
const detectionStates = new Set(["reported", "empty", "unavailable", "verification", "paused"]);

function percentage(value) {
  return Number.isFinite(value) && value >= 0 && value <= 100;
}

function detections(value) {
  if (!exact(value, ["state", "boxes"]) || !detectionStates.has(value.state) || !Array.isArray(value.boxes)
      || value.boxes.length > 32 || (value.state === "reported") !== (value.boxes.length > 0)) throw Error(unavailable);
  for (const box of value.boxes) {
    if (!exact(box, ["kind", "left", "top", "width", "height"]) || !kinds.has(box.kind)
        || ![box.left, box.top, box.width, box.height].every(percentage) || box.width === 0 || box.height === 0
        || box.left + box.width > 100.00000001 || box.top + box.height > 100.00000001) throw Error(unavailable);
  }
  return value;
}

function photoScope(selected) {
  return selected?.reason === null ? privateInstallationScope(selected, "activity_photo_scope") : null;
}

export function activityPhotoTargets(selected, model, now) {
  const targets = new Map();
  if (!photoScope(selected) || !model.instance) return targets;
  const activity = model.sources.find(item => item.source === "activity")?.observation.current;
  const photos = selected.history?.sources?.activity?.photos;
  if (!activity || !Array.isArray(photos) || photos.length > 200) return targets;
  const references = new Map();
  for (const row of photos) {
    if (!exact(row, ["reference", "expires_at"]) || typeof row.reference !== "string" || !digest.test(row.reference)
        || !Number.isFinite(row.expires_at) || row.expires_at <= 0 || references.has(row.reference)) return targets;
    references.set(row.reference, row.expires_at);
  }
  for (const row of activity.value.items) {
    const expiresAt = references.get(row.reference);
    if (row.has_media === true && expiresAt > now && expiresAt <= activity.observed_at + 300) {
      targets.set(row.reference, { reference: row.reference, instance: model.instance, receipt: activity.receipt, expiresAt });
    }
  }
  return targets;
}

function sameSelection(actual, expected) {
  return actual?.reference === expected.reference && actual.instance === expected.instance
    && actual.receipt === expected.receipt && actual.expiresAt === expected.expiresAt;
}

export class ActivityPhotoRead extends PrivateInstallationRead {
  constructor(send, changed, now, wall = () => Date.now() / 1000) {
    super(send, changed, now, {
      scope: photoScope, path: "activity_photo", fields: ["instance", "reference", "receipt", "picture"],
      errors: { 409: "activity_photo_verification", 503: "activity_photo_paused", unavailable },
      project({ instance, reference, receipt, picture }, selection) {
        if (instance !== selection.instance || reference !== selection.reference || receipt !== selection.receipt
            || !exact(picture, selection.includeDetections ? ["mime", "image", "detections"] : ["mime", "image"])
            || !["image/jpeg", "image/png"].includes(picture.mime)
            || typeof picture.image !== "string" || picture.image.length > maxEncoded || picture.image.length % 4 !== 0
            || !/^[A-Za-z0-9+/]+={0,2}$/.test(picture.image)) throw Error(unavailable);
        return { image: `data:${picture.mime};base64,${picture.image}`,
          detections: selection.includeDetections ? detections(picture.detections) : null };
      },
    });
    this.wall = wall;
    this.selection = null;
  }

  clear() {
    this.selection = null;
    super.clear();
  }

  visible(selected, model) {
    const state = this.state, selection = this.selection;
    return state && selection && state.entry === selected?.entry_id && state.scope === photoScope(selected)
      && (!selection.includeDetections || selected.activity_photo_detections === true)
      && sameSelection(activityPhotoTargets(selected, model, this.wall()).get(selection.reference), selection)
      ? { ...state, selection } : null;
  }

  reconcile(selected) {
    super.reconcile(selected);
    if (this.state && !this.visible(selected, historyModel(selected, this.wall()))) this.clear();
  }

  async readSelection(selected, selection, includeDetections = false) {
    const now = this.wall();
    const current = activityPhotoTargets(selected, historyModel(selected, now), now).get(selection.reference);
    if (this.state?.pending || !sameSelection(current, selection)
        || (includeDetections && selected.activity_photo_detections !== true)) return;
    this.selection = { ...current, includeDetections };
    const headers = {
      "X-My-Verisure-Activity-Instance": current.instance, "X-My-Verisure-Activity-Event": current.reference,
      "X-My-Verisure-Activity-Receipt": String(current.receipt),
    };
    if (includeDetections) headers["X-My-Verisure-Activity-Detections"] = "include";
    return this.exchange(selected, { method: "POST", headers }, this.selection);
  }
}
