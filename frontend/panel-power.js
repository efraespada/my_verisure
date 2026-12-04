import { exact } from "./private-rest-flow.js";

const powerStates = new Set(["mains", "restored", "battery", "no_mains"]);
const validTime = value => typeof value === "number" && Number.isFinite(value) && value >= 0;

export function panelPowerModel(selected, now) {
  if (![null, "inventory_unavailable"].includes(selected?.reason)) return null;
  const observation = selected.panel_power;
  if (exact(observation, ["state"]) && ["unknown", "stale"].includes(observation.state)) {
    return { state: observation.state };
  }
  if (!exact(observation, ["state", "power", "observed_at", "expires_at"]) || observation.state !== "reported"
    || !powerStates.has(observation.power) || !validTime(observation.observed_at) || !validTime(observation.expires_at)
    || observation.expires_at <= observation.observed_at) return null;
  if (!validTime(now) || observation.observed_at > now + 60 || now >= observation.expires_at) return { state: "stale" };
  return { state: "reported", power: observation.power, receivedAt: observation.observed_at, expiresAt: observation.expires_at };
}
