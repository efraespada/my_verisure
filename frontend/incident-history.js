import { PrivateInstallationRead, privateInstallationScope } from "./private-installation-read.js";
import { exact } from "./private-rest-flow.js";
import { detectionBoxes, detectionStates } from "./image-detections.js";
import { incidentKinds, validIncidentContext } from "./incident-events.js";
import { validIncidentSummary } from "./incident-summary.js";

const errors = { 409: "incidents_intervention", 503: "incidents_paused", unavailable: "incidents_unavailable" };
const validDate = date => date === null || (Number.isInteger(date) && date > 0 && date <= 253402300799);
const validReference = reference => typeof reference === "string" && /^[a-f0-9]{32}$/.test(reference);
const MAX_GALLERY_ENCODED = 4 * (Math.ceil(2 * 1024 * 1024 / 3) + 8);
const MAX_PDF_BYTES = 8 * 1024 * 1024;
const unavailablePhotos = "incident_photos_unavailable";
const unavailableReport = "incident_occupancy_report_unavailable";

function galleryDetections(value, length) {
  if (!exact(value, ["state", "frames"]) || !detectionStates.has(value.state) || !Array.isArray(value.frames)) throw Error(unavailablePhotos);
  if (value.state !== "reported") {
    if (value.frames.length) throw Error(unavailablePhotos);
    return { state: value.state, frames: [] };
  }
  if (value.frames.length !== length) throw Error(unavailablePhotos);
  const frames = value.frames.map(frame => detectionBoxes(frame, unavailablePhotos));
  if (!frames.some(frame => frame.length)) throw Error(unavailablePhotos);
  return { state: value.state, frames };
}

export function incidentHistoryScope(selected) {
  return privateInstallationScope(selected, "incident_history_scope");
}

export class IncidentHistory extends PrivateInstallationRead {
  constructor(send, changed, now) {
    super(send, changed, now, {
      scope: incidentHistoryScope,
      path: "incident_history",
      fields: ["incidents", "omitted"],
      errors,
      project({ incidents, omitted }) {
        if (!Array.isArray(incidents) || incidents.length + omitted > 256) throw Error("incidents_unavailable");
        const references = new Set();
        const rows = incidents.map(row => {
          if (!exact(row, ["date", "open", "reference"]) || !validDate(row.date)
            || (row.open !== null && typeof row.open !== "boolean")) throw Error("incidents_unavailable");
          if (row.reference !== null) {
            if (!validReference(row.reference) || references.has(row.reference)) throw Error("incidents_unavailable");
            references.add(row.reference);
          }
          return { date: row.date, open: row.open, reference: row.reference };
        });
        return { incidents: rows, omitted };
      },
    });
  }

  hideDetail() {
    if (!this.state?.detail) return;
    this.state.detail = null;
    this.changed();
  }

  async readDetail(selected, reference) {
    const roster = this.state;
    this.reconcile(selected);
    if (roster !== this.state || !roster?.rows || roster.detail?.pending || !validReference(reference)
      || !roster.rows.incidents.some(row => row.reference === reference)) return;
    const detail = { reference, pending: true, value: null, error: "" };
    roster.detail = detail;
    this.changed();
    await this._readSelected(roster, detail, {
      current: () => roster.detail === detail,
      route: "incident_detail",
      headers: { "X-My-Verisure-Incident": reference },
      unavailable: "incident_detail_unavailable",
      project: result => {
        const fields = ["entry_id", "scope", "reference", "incidence_date", "events"];
        const { report_reference: report, summary } = result;
        if (report !== undefined) fields.push("report_reference");
        if (summary !== undefined) fields.push("summary");
        if (!exact(result, fields) || result.reference !== reference || report !== undefined && !validReference(report)
          || !validDate(result.incidence_date) || !Array.isArray(result.events) || !result.events.length
          || result.events.length > 256 || result.events.some(row => !validEvent(row))
          || summary !== undefined && (!validIncidentSummary(summary)
            || summary.intrusion_confirmed !== result.events.some(row => row.kind === "confirmed_intrusion"))) {
          throw Error("incident_detail_unavailable");
        }
        return { date: result.incidence_date, events: result.events.map(row => row.context
          ? { ...row, context: { ...row.context } } : { ...row }),
          ...(report === undefined ? {} : { report }), ...(summary === undefined ? {} : { summary: { ...summary } }) };
      },
    });
  }

  hidePhotos() {
    const detail = this.state?.detail;
    if (!detail?.photos) return;
    detail.photos = null;
    this.changed();
  }

  reconcile(selected) {
    super.reconcile(selected);
    if (this.state?.detail?.photos?.includeDetections && selected.incident_photo_detections !== true) this.hidePhotos();
  }

  async readPhotos(selected, incident, photo, includeDetections = false) {
    this.reconcile(selected);
    const roster = this.state, detail = roster?.detail;
    if (!detail?.value || detail.reference !== incident || detail.photos?.pending || !validReference(photo)
      || !detail.value.events.some(event => event.photo_reference === photo)
      || (includeDetections && selected.incident_photo_detections !== true)) return;
    const photos = { pending: true, value: null, error: "", includeDetections, detections: null };
    const headers = { "X-My-Verisure-Incident": incident, "X-My-Verisure-Photo": photo };
    if (includeDetections) headers["X-My-Verisure-Incident-Detections"] = "include";
    detail.photos = photos;
    this.changed();
    await this._readSelected(roster, photos, {
      current: () => roster.detail === detail && detail.photos === photos,
      route: "incident_images",
      headers,
      unavailable: unavailablePhotos,
      project: result => {
        const fields = ["entry_id", "scope", "reference", "photo", "images"];
        if (includeDetections) fields.push("detections");
        if (!exact(result, fields) || result.reference !== incident
          || result.photo !== photo || !Array.isArray(result.images) || result.images.length > 8) throw Error(unavailablePhotos);
        let length = 0;
        const sources = result.images.map(row => {
          if (!exact(row, ["mime", "image"]) || !["image/jpeg", "image/png"].includes(row.mime) || typeof row.image !== "string"
            || (length += row.image.length) > MAX_GALLERY_ENCODED || row.image.length % 4 !== 0
            || !/^[A-Za-z0-9+/]+={0,2}$/.test(row.image)) throw Error(unavailablePhotos);
          return `data:${row.mime};base64,${row.image}`;
        });
        if (includeDetections) photos.detections = galleryDetections(result.detections, sources.length);
        return sources;
      },
    });
  }

  async downloadOccupancyReport(selected, incident, reference, current, save) {
    this.reconcile(selected);
    const roster = this.state, detail = roster?.detail;
    if (!detail?.value || detail.reference !== incident || !validReference(reference)
      || detail.value.report !== reference || detail.report?.pending || !current()) return;
    const report = { pending: true, error: "", value: null };
    detail.report = report;
    this.changed();
    await this._readSelected(roster, report, {
      current: () => roster.detail === detail && detail.report === report,
      route: "incident_occupancy_report",
      headers: { "X-My-Verisure-Incident": incident, "X-My-Verisure-Incident-Report": reference },
      unavailable: unavailableReport,
      async read(response, active) {
        if (!current()) return null;
        if (response.headers.get("Content-Type") !== "application/pdf") throw Error(unavailableReport);
        const blob = await response.blob();
        if (!active() || !current()) return null;
        if (!(blob.size > 0 && blob.size <= MAX_PDF_BYTES)) throw Error(unavailableReport);
        save(blob, "my-verisure-occupancy-report.pdf");
        return true;
      },
    });
  }

  async _readSelected(roster, target, request) {
    const current = () => {
      if (this.state !== roster || !request.current()) return false;
      if (this.now() >= roster.expiry) { this.clear(); return false; }
      return true;
    };
    try {
      const response = await this.send(`/api/my_verisure/${request.route}/${roster.entry}`, {
        method: "POST",
        headers: { "X-My-Verisure-Scope": roster.scope, ...request.headers },
        cache: "no-store",
        redirect: "error",
      });
      if (!current()) return;
      if (!response.ok) {
        target.error = errors[response.status] ?? request.unavailable;
        return;
      }
      if (request.read) {
        const value = await request.read(response, current);
        if (current()) target.value = value;
        return;
      }
      const result = await response.json();
      if (!current()) return;
      if (result?.entry_id !== roster.entry || result.scope !== roster.scope) throw Error(request.unavailable);
      target.value = request.project(result);
    } catch {
      if (current()) target.error = request.unavailable;
    } finally {
      if (current()) { target.pending = false; this.changed(); }
    }
  }
}

function validEvent(row) {
  const fields = ["date", "kind", "photo_reference"];
  const context = row?.context;
  if (context !== undefined) fields.push("context");
  return exact(row, fields) && validDate(row.date) && incidentKinds.has(row.kind)
    && (row.photo_reference === null || validReference(row.photo_reference))
    && (context === undefined || validIncidentContext(row.kind, context));
}
