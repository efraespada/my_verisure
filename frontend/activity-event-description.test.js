import assert from "node:assert/strict";
import { test } from "node:test";
import { activityEventDescription } from "./activity-event-description.js";
import { historyGroups } from "./history.js";

test("verified event types have consistent descriptions in both views and languages", () => {
  const examples = [
    [1, "Alarm disarmed", "Desconexión de la alarma"],
    [41, "Key or remote enabled", "Activación de una llave o mando"],
    [203, "Night partial mode armed", "Modo parcial de noche conectado"],
    [329, "Lock battery event", "Evento de batería de la cerradura"],
    [363, "Lock reported locked", "Bloqueo de la cerradura registrado"],
    [506, "Photo request failed", "Fallo al solicitar una foto"],
    [823, "Total interior mode and exterior alarm armed", "Modo total interior y alarma exterior conectados"],
  ];
  for (const [type, english, spanish] of examples) {
    assert.equal(activityEventDescription(type, "es-ES"), spanish);
    assert.equal(activityEventDescription(String(type), "en-US"), english);
    assert.equal(activityEventDescription(type), english);
  }
});

test("power and duplicated event codes do not claim a direction or action outcome", () => {
  for (const type of [25, 26]) {
    assert.equal(activityEventDescription(type, "en"), "Mains power event");
    assert.equal(activityEventDescription(type, "es"), "Evento de alimentación eléctrica");
  }
  assert.equal(activityEventDescription(509, "en"), null);
  assert.equal(activityEventDescription("509", "es"), null);
});

test("unrecognized, missing or noncanonical event types remain available for literal presentation", () => {
  for (const value of ["31.0", " 31", "031", "<b>31</b>", "constructor", "", false, null, undefined, [], {}, 0, -31, 31.5, 80000]) {
    assert.equal(activityEventDescription(value, "es"), null);
  }
});

test("the labels cover every filtered code except the documented collision", () => {
  for (const code of new Set(Object.values(historyGroups).flat())) {
    if (code === 509) continue;
    assert.ok(activityEventDescription(code, "es"), `Missing Spanish description for ${code}`);
    assert.ok(activityEventDescription(code, "en"), `Missing English description for ${code}`);
  }
});
