import { PrivateInstallationRead, privateInstallationScope } from "./private-installation-read.js";
import { exact } from "./private-rest-flow.js";

const errors = { 409: "incidents_intervention", 503: "incidents_paused", unavailable: "incidents_unavailable" };
const kinds = new Set([
  "disarmed", "intrusion_signal", "camera_detection", "wifi_sensing", "contact_round", "verification",
  "closed", "guard_service", "police", "incoming_contact", "other",
]);
const validDate = date => date === null || (Number.isInteger(date) && date > 0 && date <= 253402300799);
const validReference = reference => typeof reference === "string" && /^[a-f0-9]{32}$/.test(reference);

export function incidentHistoryScope(selected) {
  return privateInstallationScope(selected, "incident_history_scope");
}

export class IncidentHistory extends PrivateInstallationRead {
  constructor(send, changed, now) {
    super(send, changed, now, {
      scope: incidentHistoryScope,
      path: "incident_history",
      fields: ["incidents"],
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
    const current = () => {
      if (this.state !== roster || roster.detail !== detail) return false;
      if (this.now() >= roster.expiry) { this.clear(); return false; }
      return true;
    };
    try {
      const response = await this.send(`/api/my_verisure/incident_detail/${roster.entry}`, {
        method: "POST",
        headers: { "X-My-Verisure-Scope": roster.scope, "X-My-Verisure-Incident": reference },
        cache: "no-store",
        redirect: "error",
      });
      if (!current()) return;
      if (!response.ok) {
        detail.error = errors[response.status] ?? "incident_detail_unavailable";
        return;
      }
      const result = await response.json();
      if (!current()) return;
      if (!exact(result, ["entry_id", "scope", "reference", "incidence_date", "events"])
        || result.entry_id !== roster.entry || result.scope !== roster.scope || result.reference !== reference
        || !validDate(result.incidence_date) || !Array.isArray(result.events) || !result.events.length
        || result.events.length > 256 || result.events.some(row => !exact(row, ["date", "kind"])
          || !validDate(row.date) || !kinds.has(row.kind))) throw Error("incident_detail_unavailable");
      detail.value = { date: result.incidence_date, events: result.events.map(row => ({ date: row.date, kind: row.kind })) };
    } catch {
      if (current()) detail.error = "incident_detail_unavailable";
    } finally {
      if (current()) { detail.pending = false; this.changed(); }
    }
  }
}
