import { test } from "node:test";
import assert from "node:assert/strict";
import { normalizeComfort } from "./comfort.js";

test("forecast-only observations remain independent from empty indoor inventory", () => {
  assert.deepEqual(normalizeComfort({ devices: [], forecast: { currentTemp: 0, currentHum: 100, forecastCode: 3, days: [{ date: "02/12", minTemp: -2, maxTemp: 5 }] } }), {
    devices: [], forecast: { temperature: 0, humidity: 100, days: [{ date: "02/12", minimum: -2, maximum: 5 }] },
  });
});
test("indoor readings retain zero and unknown separately without leaking unlisted fields", () => {
  const result = normalizeComfort({ devices: [{ alias: "Synthetic sensor", temperature: 0, humidity: 0, airQualityCode: 3, device_ref: "opaque", secret: "PRIVATE" }, { alias: "", temperature: -9999, humidity: null }, { alias: 7, temperature: "12", humidity: 101 }, { alias: "x".repeat(129), temperature: Infinity, humidity: -1 }, { alias: "Control\nlabel", temperature: NaN, humidity: Infinity }], forecast: null });
  assert.deepEqual(result.devices, [{ alias: "Synthetic sensor", temperature: 0, humidity: 0 }, { alias: null, temperature: null, humidity: null }, { alias: null, temperature: null, humidity: null }, { alias: null, temperature: null, humidity: null }, { alias: null, temperature: null, humidity: null }]);
  assert.equal(result.forecast, null);
  assert(!JSON.stringify(result).includes("PRIVATE"));
});
test("unavailable inventory differs from a confirmed empty list", () => {
  const result = normalizeComfort({ devices: null, forecast: { currentTemp: 6, currentHum: 100 } });
  assert.equal(result.devices, null);
  assert.deepEqual(result.forecast, { temperature: 6, humidity: 100, days: [] });
});
test("unknown and invalid forecast readings never become zero or a guessed weather code", () => {
  assert.deepEqual(normalizeComfort({ devices: [], forecast: { currentTemp: -9999, currentHum: true, city: "PRIVATE", days: [{ date: 3 }, { date: "PRIVATE", minTemp: 1 }, { date: "2026-12-03", minTemp: false, maxTemp: null }, { date: "03/12", minTemp: 0, maxTemp: "9" }] } }).forecast, { temperature: null, humidity: null, days: [{ date: "03/12", minimum: 0, maximum: null }] });
});
test("malformed or oversized responses fail closed without retaining the reply", () => {
  for (const value of [null, [], {}, { devices: null, forecast: null }, { devices: {}, forecast: null }, { devices: [], forecast: [] }, { devices: [], forecast: "private" }, { devices: Array(513).fill({}), forecast: null }, { devices: [null], forecast: null }, { devices: [[]], forecast: null }, { devices: [], forecast: { days: {} } }, { devices: [], forecast: { days: [null] } }, { devices: [], forecast: { days: Array(15).fill({}) } }, { devices: [], forecast: {}, secret: "private" }])
    assert.throws(() => normalizeComfort(value));
});
