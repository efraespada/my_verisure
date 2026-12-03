import { PrivateInstallationRead, privateInstallationScope } from "./private-installation-read.js";
import { exact } from "./private-rest-flow.js";

export function incidentHistoryScope(selected) {
  return privateInstallationScope(selected, "incident_history_scope");
}

export class IncidentHistory extends PrivateInstallationRead {
  constructor(send, changed, now) {
    super(send, changed, now, {
      scope: incidentHistoryScope,
      path: "incident_history",
      fields: ["incidents"],
      errors: { 409: "incidents_intervention", 503: "incidents_paused", unavailable: "incidents_unavailable" },
      project({ incidents, omitted }) {
        if (!Array.isArray(incidents) || incidents.length + omitted > 256) throw Error("incidents_unavailable");
        const rows = incidents.map(row => {
          if (!exact(row, ["date", "open"])
            || (row.date !== null && (!Number.isInteger(row.date) || row.date <= 0 || row.date > 253402300799))
            || (row.open !== null && typeof row.open !== "boolean")) throw Error("incidents_unavailable");
          return { date: row.date, open: row.open };
        });
        return { incidents: rows, omitted };
      },
    });
  }
}
