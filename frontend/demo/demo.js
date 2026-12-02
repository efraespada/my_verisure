// This adapter is never included in the shipped bundle and has no real HA connection.
import "./panel.js";
let requests = 0,
  commands = 0,
  fail = false,
  enabled = true;
const observations = {};
const actions = [
  "rename_device",
  "get_sensor_modes",
  "set_sensor_modes",
  "set_device_chime",
];
const entries = [
  { entry_id: "synthetic-one", title: "Instalación de prueba", ready: true },
  { entry_id: "synthetic-two", title: "Segunda instalación", ready: true },
];
const names = {
  "synthetic-one": "Sensor demo",
  "synthetic-two": "Otro sensor",
};
const receipt = () =>
  (document.querySelector("#receipt").textContent =
    `${requests} requests · ${commands} commands`);
const element = document.querySelector("my-verisure-panel");
element.hass = {
  language: "es",
  callWS: async (message) => {
    requests++;
    receipt();
    if (message.type === "my_verisure/management/catalog") {
      const id = message.config_entry_id;
      return {
        entries,
        selected: id
          ? {
              entry_id: id,
              reason: enabled ? null : "management_disabled",
              management_enabled: enabled,
              panel: "SDVFAST",
              actions: [],
              devices: [
                {
                  reference: "physical_" + id,
                  device_id: id,
                  alias: names[id],
                  family: "MG",
                  active: true,
                  actions: enabled
                    ? id === "synthetic-two" ? ["get_sensor_modes"] : actions
                    : [],
                  settings: structuredClone(observations[id] ?? {}),
                },
              ],
            }
          : null,
      };
    }
    if (message.type !== "call_service")
      throw Error("Unsupported synthetic command");
    commands++;
    receipt();
    await new Promise((resolve) => setTimeout(resolve, 300));
    const values = message.service_data;
    const id = values.device_id;
    let result = {};
    const state = (observations[id] ??= {});
    const fields =
      message.service === "rename_device"
        ? ["alias"]
        : message.service === "set_device_chime"
          ? ["chime"]
          : ["partial_day", "partial_night", "total"];
    if (fail) {
      fail = false;
      for (const field of fields) {
        const prior = state[field];
        state[field] = {
          state: "unconfirmed",
          value: null,
          source: null,
          observed_at: null,
          last_confirmed:
            prior?.state === "confirmed"
              ? {
                  value: prior.value,
                  source: prior.source,
                  observed_at: prior.observed_at,
                }
              : (prior?.last_confirmed ?? null),
        };
      }
      throw Error("synthetic unconfirmed response");
    }
    if (message.service === "rename_device") {
      names[id] = values.alias;
      result = { alias: values.alias };
    }
    if (
      message.service === "get_sensor_modes" ||
      message.service === "set_sensor_modes"
    )
      result = {
        partial_day: values.partial_day ?? state.partial_day?.value ?? false,
        partial_night:
          values.partial_night ?? state.partial_night?.value ?? true,
        total: true,
      };
    if (message.service === "set_device_chime")
      result = { enabled: values.enabled };
    for (const [field, value] of Object.entries(result))
      state[field === "enabled" ? "chime" : field] = {
        state: "confirmed",
        value,
        source:
          message.service === "set_device_chime"
            ? "panel_confirmation"
            : message.service === "rename_device"
              ? "inventory"
              : "device_program",
        observed_at: Date.now() / 1000,
        last_confirmed: null,
      };
    return { response: result };
  },
};
document.querySelector("#theme").onclick = () =>
  document.body.classList.toggle("dark");
document.querySelector("#failure").onclick = () => {
  fail = true;
};
document.querySelector("#gate").onclick = () => {
  enabled = !enabled;
};
