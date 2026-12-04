import assert from "node:assert/strict";
import { test } from "node:test";
import { panelPowerModel } from "./panel-power.js";

const reading = { state: "reported", power: "battery", observed_at: 1000, expires_at: 1660 };
const selected = { reason: null, panel_power: reading };

test("show only the authorized report and keep its observation time", () => {
  assert.equal(panelPowerModel(undefined, 1100), null);
  assert.equal(panelPowerModel({ ...selected, reason: "stale" }, 1100), null);
  assert.equal(panelPowerModel({ reason: null }, 1100), null);
  const expected = { state: "reported", power: "battery", receivedAt: 1000, expiresAt: 1660 };
  assert.deepEqual(panelPowerModel(selected, 1100), expected);
  assert.deepEqual(panelPowerModel({ ...selected, reason: "inventory_unavailable" }, 1100), expected);
  for (const state of ["unknown", "stale"]) {
    assert.deepEqual(panelPowerModel({ ...selected, panel_power: { state } }, 1100), { state });
  }
});

test("reject impossible or extra data from the catalog", () => {
  for (const item of [null, { state: "invalid" }, { ...reading, state: "unknown" }, { ...reading, power: "W" },
    { ...reading, observed_at: "1000" }, { ...reading, observed_at: -1 }, { ...reading, expires_at: Infinity },
    { ...reading, expires_at: 1000 }, { ...reading, private: "unexpected" }]) {
    assert.equal(panelPowerModel({ ...selected, panel_power: item }, 1100), null);
  }
});

test("remove the report at its expiry or when the wall clock cannot place it", () => {
  for (const now of [NaN, 900, 1660]) assert.deepEqual(panelPowerModel(selected, now), { state: "stale" });
  assert.equal(panelPowerModel(selected, 1659).power, "battery");
});
