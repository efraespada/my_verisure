import { exact, record } from "./private-rest-flow.js";

const stages = {
  unreported: ["No result reported in the details", "Sin resultado informado en el detalle"],
  closed: ["Incident closed", "Incidencia cerrada"],
  closed_without_contact: ["Closed after an unanswered contact round", "Cerrada tras una ronda sin respuesta"],
  responder_verification: ["Verification with a responder", "Verificación con un servicio de respuesta"],
  contact_feedback_verification: ["Verifying information received from a contact", "Verificación de la información recibida de un contacto"],
  intrusion_confirmed: ["Intrusion confirmed by Verisure", "Intrusión confirmada por Verisure"],
};
const feedback = {
  authorized_person: ["Authorized person reported", "Presencia de una persona autorizada comunicada"],
  animal: ["Animal reported", "Presencia de un animal comunicada"],
  opening: ["Open door or window reported", "Apertura de una puerta o ventana comunicada"],
};

export function validIncidentSummary(value) {
  if (!record(value) || typeof value.stage !== "string" || !Object.hasOwn(stages, value.stage)
    || typeof value.intrusion_confirmed !== "boolean") return false;
  if (value.stage === "intrusion_confirmed" && !value.intrusion_confirmed
    || value.stage === "unreported" && value.intrusion_confirmed) return false;
  const keys = ["stage", "intrusion_confirmed"];
  const reportedFeedback = value.contact_feedback;
  if (reportedFeedback === undefined) {
    return value.stage !== "contact_feedback_verification" && exact(value, keys);
  }
  return (value.stage === "closed_without_contact" || value.stage === "contact_feedback_verification")
    && typeof reportedFeedback === "string" && Object.hasOwn(feedback, reportedFeedback)
    && exact(value, [...keys, "contact_feedback"]);
}

export function incidentSummaryText(value, language) {
  const locale = language?.startsWith("es") ? 1 : 0;
  const labels = [stages[value.stage][locale]];
  if (value.intrusion_confirmed && value.stage !== "intrusion_confirmed") labels.push(stages.intrusion_confirmed[locale]);
  if (value.contact_feedback) labels.push(feedback[value.contact_feedback][locale]);
  return labels.join(" · ");
}
