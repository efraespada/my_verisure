import { PrivateInstallationRead, privateInstallationScope } from "./private-installation-read.js";
import { exact } from "./private-rest-flow.js";

const errors = { 409: "incidents_intervention", 503: "incidents_paused", unavailable: "incidents_unavailable" };
const kinds = new Set([
  "disarmed", "intrusion_signal", "camera_detection", "camera_report", "wifi_sensing", "contact_round", "verification",
  "closed", "guard_service", "police", "incoming_contact", "other",
]);
const validDate = date => date === null || (Number.isInteger(date) && date > 0 && date <= 253402300799);
const validReference = reference => typeof reference === "string" && /^[a-f0-9]{32}$/.test(reference);
const MAX_GALLERY_ENCODED = 4 * (Math.ceil(2 * 1024 * 1024 / 3) + 8);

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
        if (!exact(result, ["entry_id", "scope", "reference", "incidence_date", "events"]) || result.reference !== reference
          || !validDate(result.incidence_date) || !Array.isArray(result.events) || !result.events.length
          || result.events.length > 256 || result.events.some(row => !exact(row, ["date", "kind", "photo_reference"])
            || !validDate(row.date) || !kinds.has(row.kind)
            || (row.photo_reference !== null && !validReference(row.photo_reference)))) throw Error("incident_detail_unavailable");
        return { date: result.incidence_date, events: result.events.map(row => ({ ...row })) };
      },
    });
  }

  hidePhotos() {
    const detail = this.state?.detail;
    if (!detail?.photos) return;
    detail.photos = null;
    this.changed();
  }

  async readPhotos(selected, incident, photo) {
    this.reconcile(selected);
    const roster = this.state, detail = roster?.detail;
    if (!detail?.value || detail.reference !== incident || detail.photos?.pending || !validReference(photo)
      || !detail.value.events.some(event => event.photo_reference === photo)) return;
    const photos = { pending: true, value: null, error: "" };
    detail.photos = photos;
    this.changed();
    await this._readSelected(roster, photos, {
      current: () => roster.detail === detail && detail.photos === photos,
      route: "incident_images",
      headers: { "X-My-Verisure-Incident": incident, "X-My-Verisure-Photo": photo },
      unavailable: "incident_photos_unavailable",
      project: result => {
        if (!exact(result, ["entry_id", "scope", "reference", "photo", "images"]) || result.reference !== incident
          || result.photo !== photo || !Array.isArray(result.images) || result.images.length > 8) throw Error("incident_photos_unavailable");
        let length = 0;
        return result.images.map(row => {
          if (!exact(row, ["mime", "image"]) || !["image/jpeg", "image/png"].includes(row.mime) || typeof row.image !== "string"
            || (length += row.image.length) > MAX_GALLERY_ENCODED || row.image.length % 4 !== 0
            || !/^[A-Za-z0-9+/]+={0,2}$/.test(row.image)) throw Error("incident_photos_unavailable");
          return `data:${row.mime};base64,${row.image}`;
        });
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
