import { PrivateInstallationRead, privateInstallationScope } from "./private-installation-read.js";

const unavailable = "conectame_status_unavailable";
const states = new Set(["enabled", "pending", "disabled", "unknown"]);

export function conectameStatusScope(selected) {
  return [null, "inventory_unavailable"].includes(selected?.reason) ? privateInstallationScope(selected, "conectame_status_scope") : null;
}

export class ConectameStatusRead extends PrivateInstallationRead {
  constructor(send, changed, now) {
    super(send, changed, now, {
      scope: conectameStatusScope,
      path: "conectame_status",
      fields: ["status", "received_at"],
      errors: { 409: "conectame_status_verification", 503: "conectame_status_paused", unavailable },
      project: ({ status, received_at }) => {
        if (!states.has(status) || !Number.isFinite(received_at) || received_at <= 0 || received_at > 253402300799) throw Error(unavailable);
        return { status, receivedAt: received_at };
      },
    });
  }
}
