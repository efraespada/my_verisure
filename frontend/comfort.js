// Bounded presentation of the existing Comfort response. Units follow the
// inspected official client; receipt time must never imply device sample age.
import { privateInstallationScope } from "./private-installation-read.js";
import { exact } from "./private-rest-flow.js";

export function comfortScope(selected) {
  return privateInstallationScope(selected, "comfort_scope");
}

export function scopedComfort(body, entry, scope) {
  if (!exact(body, ["entry_id", "scope", "devices", "forecast"]) || body.entry_id !== entry || body.scope !== scope)
    throw Error("comfort_scope");
  return normalizeComfort({ devices: body.devices, forecast: body.forecast });
}

const record = (value) => value !== null && typeof value === "object" && !Array.isArray(value);
const number = (value) => typeof value === "number" && Number.isFinite(value) && value !== -9999 ? value : null;
const humidity = (value) => {
  const reading = number(value);
  return reading !== null && reading >= 0 && reading <= 100 ? reading : null;
};

export function normalizeComfort(payload) {
  if (!record(payload) || Object.keys(payload).sort().join() !== "devices,forecast")
    throw Error("comfort_shape");
  const { devices, forecast } = payload;
  if (devices !== null && (!Array.isArray(devices) || devices.length > 512))
    throw Error("comfort_devices");
  if (forecast !== null && !record(forecast)) throw Error("comfort_forecast");
  if (devices === null && forecast === null) throw Error("comfort_empty");
  const indoor = devices === null ? null : devices.map((device) => {
    if (!record(device)) throw Error("comfort_device");
    const alias = typeof device.alias === "string" && device.alias.trim() && device.alias.length <= 128 && !/[\p{C}]/u.test(device.alias) ? device.alias.trim() : null;
    const threshold = device.threshold_ref;
    return { alias, temperature: number(device.temperature), humidity: humidity(device.humidity),
      ...(typeof threshold === "string" && /^[a-f0-9]{64}$/.test(threshold) ? { threshold } : {}) };
  });
  let weather = null;
  if (forecast !== null) {
    const days = forecast.days ?? [];
    if (!Array.isArray(days) || days.length > 14) throw Error("comfort_days");
    const projected = [];
    for (const day of days) {
      if (!record(day)) throw Error("comfort_day");
      if (typeof day.date !== "string" || !/^\d{1,4}[-/]\d{1,2}([-/]\d{1,4})?$/.test(day.date)) continue;
      const minimum = number(day.minTemp), maximum = number(day.maxTemp);
      if (minimum !== null || maximum !== null) projected.push({ date: day.date, minimum, maximum });
    }
    weather = { temperature: number(forecast.currentTemp), humidity: humidity(forecast.currentHum), days: projected };
  }
  return { devices: indoor, forecast: weather };
}
