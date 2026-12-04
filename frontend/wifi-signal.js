import { PrivateInstallationRead, privateInstallationScope } from "./private-installation-read.js";
import { exact } from "./private-rest-flow.js";

const unavailable = "wifi_signal_unavailable";

export function wifiSignalScope(selected) {
  return privateInstallationScope(selected, "wifi_signal_scope");
}

function project({ reading, received_at }) {
  if (!exact(reading, ["state", "level"]) || !Number.isFinite(received_at) || received_at <= 0) throw Error(unavailable);
  const { state, level } = reading;
  const valid = state === "measured"
    ? Number.isInteger(level) && level >= 1 && level <= 4
    : ["unknown", "disconnected"].includes(state) && level === null;
  if (!valid) throw Error(unavailable);
  return { state, level, receivedAt: received_at };
}

export class WifiSignalRead extends PrivateInstallationRead {
  constructor(send, changed, now) {
    super(send, changed, now, {
      scope: wifiSignalScope, path: "wifi_signal", fields: ["reading", "received_at"], project,
      errors: { 409: "wifi_signal_verification", 428: "wifi_signal_verify_result", 503: "wifi_signal_paused", unavailable },
    });
  }
}
