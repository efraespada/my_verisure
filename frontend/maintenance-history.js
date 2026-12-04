import { PrivateInstallationRead, privateInstallationScope } from "./private-installation-read.js";
import { exact } from "./private-rest-flow.js";

const unavailable = "maintenance_history_unavailable";
const nonprintable = /[\p{C}\p{Zl}\p{Zp}]|[^\S ]/u;
const fields = ["number", "date", "description", "technician"];
const literal = (value, limit) => value === null || typeof value === "string" && !!value.trim()
  && Array.from(value).length <= limit && !nonprintable.test(value);

export function maintenanceHistoryScope(selected) {
  return [null, "inventory_unavailable"].includes(selected?.reason)
    ? privateInstallationScope(selected, "maintenance_history_scope") : null;
}

function validVisit(visit) {
  return exact(visit, fields)
    && (visit.number === null || Number.isInteger(visit.number) && visit.number >= 0 && visit.number <= 2147483647)
    && literal(visit.date, 40) && literal(visit.description, 1000) && literal(visit.technician, 128)
    && fields.some(field => visit[field] !== null);
}

export class MaintenanceHistoryRead extends PrivateInstallationRead {
  constructor(send, changed, now) {
    super(send, changed, now, {
      scope: maintenanceHistoryScope,
      path: "maintenance_history",
      fields: ["visits", "omitted"],
      errors: { 409: "maintenance_history_verification", 503: "maintenance_history_paused", unavailable },
      project: ({ visits, omitted }) => {
        if (!Array.isArray(visits) || visits.length + omitted > 256 || !visits.every(validVisit)) throw Error(unavailable);
        return { visits, omitted };
      },
    });
  }
}
