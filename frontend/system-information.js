import { PrivateInstallationRead, privateInstallationScope } from "./private-installation-read.js";
import { exact } from "./private-rest-flow.js";

const unavailable = "system_information_unavailable";
const nonprintable = /[\p{C}\p{Zl}\p{Zp}]|[^\S ]/u;
export const systemInformationFields = ["panel_type", "panel_version", "installation_date"];
const literal = (value, limit) => value === null || typeof value === "string" && !!value.trim()
  && Array.from(value).length <= limit && !nonprintable.test(value);

export function systemInformationScope(selected) {
  return [null, "inventory_unavailable"].includes(selected?.reason) ? privateInstallationScope(selected, "system_information_scope") : null;
}

function parse({ information }) {
  if (!exact(information, systemInformationFields) || !literal(information.panel_type, 64)
    || !literal(information.panel_version, 64) || !literal(information.installation_date, 32)) throw Error(unavailable);
  return { ...information };
}

export class SystemInformationRead extends PrivateInstallationRead {
  constructor(send, changed, now) {
    super(send, changed, now, {
      scope: systemInformationScope,
      path: "system_information",
      fields: ["information"],
      errors: { 409: "system_information_verification", 503: "system_information_paused", unavailable },
      project: parse,
    });
  }
}
