// This adapter is never included in the shipped bundle and has no real HA connection.
import "./panel.js";
let requests = 0,
  commands = 0,
  sms = 0,
  fail = false,
  enabled = true;
let wifiReads = 0, wifiWrites = 0;
const networks = { "synthetic-one": "Synthetic [network]", "synthetic-two": "Other synthetic network" };
const observations = {};
const panelObservations = {};
const legacyProgram = { entry_time_total: 30, exit_time_total: 60, entry_time_partial: 45, exit_time_partial: 90 };
const partitionPrograms = [{ entry_time: 30, exit_time: 60 }, { entry_time: 60, exit_time: 90 }];
const delayChoices = id => id === "synthetic-one" ? { entry: [30, 45, 60], exit: [60, 75, 90, 120] } : { entry: [30, 60, 90, 120], exit: [30, 60, 90, 120] };
const panelObserved = (value, id) => ({ state: value === null ? "unknown" : "confirmed", value, source: id === "synthetic-one" ? "panel_configuration" : "alarm_partitions", observed_at: Date.now() / 1000, last_confirmed: { value, observed_at: Date.now() / 1000 } });
const delayRow = (id, index, values) => ({ reference: "panel_" + (id === "synthetic-one" ? "a" : index === 0 ? "b" : "c").repeat(64),
  kind: id === "synthetic-one" ? "legacy" : "partitioned", partition_id: id === "synthetic-one" ? null : "P1", mode_id: id === "synthetic-one" ? null : "M" + (index + 1),
  partition_name: "Partición sintética", mode_label: "Modo " + (index + 1), settings: Object.fromEntries(Object.entries(values).map(([field, value]) => [field, panelObserved(value, id)])) });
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
    `${requests} requests · ${commands} service commands · ${wifiReads} private Wi-Fi reads · ${wifiWrites} private Wi-Fi writes · ${sms} synthetic SMS`);
const flows = new Map();
let comfortVariant = 0;
let flowSequence = 0;
const privateForm = (id, step) => ({
  type: "form", handler: "my_verisure", flow_id: id, step_id: step,
  errors: {},
  data_schema: {
    key_rename: [{ name: "key_ref", options: [["demo-key", "Llave sintética"]] }, { name: "key_alias" }, { name: "key_confirm" }],
    key_rename_phone: [{ name: "phone_id", options: [["0", "••••08"], ["1", "••••19"]] }],
    key_rename_verify: [{ name: "otp_code", selector: { text: { type: "password" } } }],
    alarm_wifi: [{ name: "wifi_ssid" }, { name: "wifi_passphrase", selector: { text: { type: "password" } } }, { name: "wifi_confirm" }],
    wifi_status: [],
  }[step],
});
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
              panel: id === "synthetic-one" ? "SDVFAST" : "SDVECU",
              actions: enabled ? ["rename_key", "get_comfort", "get_wifi_configuration", "get_entry_exit_delays", id === "synthetic-one" ? "set_entry_exit_delays" : "set_partition_delays"] : [],
              private_actions: enabled ? ["set_wifi_configuration"] : [],
              delay_write_options: enabled ? delayChoices(id) : null,
              panel_delays: structuredClone(panelObservations[id] ?? {}),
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
    if (["get_entry_exit_delays", "set_entry_exit_delays", "set_partition_delays"].includes(message.service)) {
      const { config_entry_id: id, expected, ...values } = message.service_data;
      const legacy = id === "synthetic-one";
      if (fail) {
        fail = false;
        const existing = panelObservations[id];
        if (existing) for (const observation of [existing.read, ...existing.resources.flatMap(row => Object.values(row.settings))]) {
          observation.state = "unconfirmed"; observation.value = null;
        }
        throw Error("Synthetic delay unavailable");
      }
      if (message.service !== "get_entry_exit_delays") {
        const target = legacy ? legacyProgram : partitionPrograms[Number(values.mode_id.slice(1)) - 1];
        if (Object.entries(expected).some(([field, value]) => target[field] !== value)) throw Error("Synthetic delay conflict");
        for (const field of Object.keys(target)) if (field in values) target[field] = values[field];
      }
      const rows = legacy ? [delayRow(id, 0, legacyProgram)] : partitionPrograms.map((values, index) => delayRow(id, index, values));
      if (message.service === "set_partition_delays") {
        const target = rows.find(row => row.mode_id === values.mode_id);
        const prior = panelObservations[id];
        prior.resources = prior.resources.map(row => row.reference === target.reference ? target : row);
      } else panelObservations[id] = { kind: legacy ? "legacy" : "partitioned", read: panelObserved(rows.length, id), write_options: delayChoices(id), resources: rows };
      const response = legacy ? { ...legacyProgram, ...(message.service === "get_entry_exit_delays" ? { write_options: delayChoices(id) } : {}) }
        : message.service === "get_entry_exit_delays" ? { partitions: [{ id: "P1", modes: [] }], write_options: delayChoices(id) }
        : { partition_id: "P1", mode_id: values.mode_id, ...partitionPrograms[Number(values.mode_id.slice(1)) - 1] };
      return { response };
    }
    if (message.service === "get_comfort") {
      if (fail) { fail = false; throw Error("Synthetic Comfort unavailable"); }
      const indoors = message.service_data.config_entry_id === "synthetic-two";
      return { response: {
        devices: comfortVariant === 1 ? null : indoors ? [{ alias: "Sensor interior sintético", temperature: 0, humidity: 0 }, { alias: "Sensor sin lectura", temperature: -9999, humidity: null }] : [],
        forecast: comfortVariant === 2 ? null : { currentTemp: comfortVariant === 1 ? null : 6, currentHum: comfortVariant === 1 ? null : 100, city: "PRIVATE_NOT_FOR_DISPLAY", forecastCode: 3,
          days: [{ date: "02/12", minTemp: -2, maxTemp: 7 }, { date: "03/12", minTemp: 0, maxTemp: 8 }] },
      } };
    }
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
  callApi: async (method, path, values) => {
    requests++;
    receipt();
    if (method === "POST" && path === "config/config_entries/flow") {
      const id = "demo-flow-" + ++flowSequence;
      if (!enabled) return { type:"abort", handler:"my_verisure", flow_id:id, reason:"management_disabled" };
      flows.set(id, { step: "installation_management", entryId: values.entry_id });
      return { type:"menu", handler:"my_verisure", flow_id:id, step_id:"installation_management", menu_options:["key_rename", "alarm_wifi", "wifi_status"] };
    }
    const id = path.split("/").at(-1);
    if (method === "DELETE") { flows.delete(id); return {}; }
    const flow = flows.get(id), step = flow?.step;
    if (!step || method !== "POST") throw Error("Synthetic flow unavailable");
    if (!enabled) { flows.delete(id); return { type:"abort", handler:"my_verisure", flow_id:id, reason:"management_disabled" }; }
    await new Promise((resolve) => setTimeout(resolve, 300));
    if (step === "installation_management") {
      if (!["key_rename", "alarm_wifi", "wifi_status"].includes(values.next_step_id)) throw Error("Synthetic selection unavailable");
      flow.step = values.next_step_id;
      if (flow.step === "wifi_status") {
        wifiReads++; receipt();
        if (fail) { fail=false; flows.delete(id); return { type:"abort", handler:"my_verisure", flow_id:id, reason:"wifi_read_unconfirmed" }; }
        return { ...privateForm(id, "wifi_status"), description_placeholders: { ssid: networks[flow.entryId].replace(/[\\`*_{}\[\]()#+\-.!<>|~]/g, character => "\\" + character) } };
      }
      return privateForm(id, flow.step);
    }
    if (step === "alarm_wifi") {
      if (!values.wifi_confirm) return { ...privateForm(id, step), errors:{wifi_confirm:"wifi_confirm_required"} };
      wifiWrites++; receipt(); flows.delete(id);
      if (fail) { fail=false; return { type:"abort", handler:"my_verisure", flow_id:id, reason:"wifi_change_unconfirmed" }; }
      networks[flow.entryId] = values.wifi_ssid;
      return { type:"abort", handler:"my_verisure", flow_id:id, reason:"reconfigure_successful" };
    }
    if (step === "key_rename") {
      if (!values.key_confirm || values.key_ref !== "demo-key") throw Error("Synthetic invalid selection");
      flow.step = "key_rename_phone";
      return privateForm(id, "key_rename_phone");
    }
    if (step === "key_rename_phone") {
      if (!["0", "1"].includes(values.phone_id)) throw Error("Synthetic invalid phone");
      sms++;
      receipt();
      if (fail) { fail = false; flows.delete(id); throw Error("Synthetic send not acknowledged"); }
      flow.step = "key_rename_verify";
      return privateForm(id, "key_rename_verify");
    }
    flows.delete(id);
    return { type: "abort", handler: "my_verisure", flow_id: id, reason: "key_rename_successful" };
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
let comfortClockOffset = 0;
document.querySelector("#expireComfort").onclick = () => {
  comfortClockOffset += 300001;
  element._controller.now = () => performance.now() + comfortClockOffset;
  element._controller.changed();
};
document.querySelector("#comfortVariant").onclick = () => { comfortVariant = (comfortVariant + 1) % 3; };
document.querySelector("#expireDelays").onclick = () => {
  for (const model of Object.values(panelObservations)) for (const item of [model.read, ...model.resources.flatMap(row => Object.values(row.settings))]) item.observed_at -= 301;
  element._controller.refresh();
};
let wifiClockOffset = 0;
document.querySelector("#expireWifi").onclick = () => {
  wifiClockOffset += 300001;
  element._wifi.now = () => performance.now() + wifiClockOffset;
  element._wifi.tick();
};
document.querySelector("#mount").onclick = event => {
  if (element.isConnected) { element.remove(); event.target.textContent = "Reconectar panel"; }
  else { document.body.append(element); event.target.textContent = "Desconectar panel"; }
};
document.querySelectorAll("aside a").forEach(link => link.addEventListener("click", event => {
  event.preventDefault();
  const target = new URL(link.href);
  history.pushState(null, "", target.pathname + target.search);
  window.dispatchEvent(new CustomEvent("location-changed"));
}));
