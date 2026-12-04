import { PrivateInstallationRead, privateInstallationScope } from "./private-installation-read.js";
import { exact } from "./private-rest-flow.js";

const unavailable = "doorbell_unavailable";

export function doorbellScope(selected) {
  return selected?.reason === null ? privateInstallationScope(selected, "doorbell_scope") : null;
}

function parse({ routing, received_at: receivedAt }, keypads) {
  if (!exact(routing, ["keypads", "unresolved"]) || !Number.isInteger(routing.unresolved)
    || routing.unresolved < 0 || routing.unresolved > 64 || !Number.isFinite(receivedAt) || receivedAt <= 0
    || receivedAt > 253402300799) throw Error(unavailable);
  const references = routing.keypads;
  if (references === null ? routing.unresolved !== 0 : !Array.isArray(references)
    || references.length + routing.unresolved > 64 || new Set(references).size !== references.length
    || references.some(reference => !keypads.has(reference))) throw Error(unavailable);
  return { keypads: references === null ? null : references.map(reference => keypads.get(reference)), unresolved: routing.unresolved, receivedAt };
}

export class DoorbellRoutingRead extends PrivateInstallationRead {
  constructor(send, changed, now) {
    super(send, changed, now, {
      scope: doorbellScope, path: "doorbell_routing", fields: ["routing", "received_at"],
      errors: { 409: "doorbell_verification", 503: "doorbell_paused", unavailable }, project: parse,
    });
  }

  async read(selected) {
    if (!Array.isArray(selected?.devices)) return;
    const keypads = new Map(selected.devices.filter(row => row?.family === "VV" && row.active === true
      && typeof row.reference === "string" && /^physical_[a-f0-9]{64}$/.test(row.reference))
      .map(row => [row.reference, row.alias]));
    return this.exchange(selected, { method: "POST" }, keypads);
  }
}
