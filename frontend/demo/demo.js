// This adapter is never included in the shipped bundle and has no real HA connection.
import "./panel.js";
import { HistoryFixture } from "./history-fixture.js";
import { CodewordsFixture } from "./codewords-fixture.js";
import { UserPinFixture } from "./user-pin-fixture.js";
import { TerminalsFixture } from "./terminals-fixture.js";
import { VisitsFixture } from "./visits-fixture.js";
import { BatteriesFixture } from "./batteries-fixture.js";
const historyFixture = new HistoryFixture();
const codewordsFixture = new CodewordsFixture();
const userPinFixture = new UserPinFixture();
const terminalsFixture = new TerminalsFixture();
const visitsFixture = new VisitsFixture();
const batteriesFixture = new BatteriesFixture();
let requests = 0,
  commands = 0,
  sms = 0,
  fail = false,
  enabled = true;
let wifiReads = 0, wifiWrites = 0;
const networks = { "synthetic-one": "Synthetic [network]", "synthetic-two": "Other synthetic network" };
const observations = {};
const panelObservations = {};
const contactDevices = [
  { reference: "physical_" + "1".repeat(64), alias: "Contacto sintético · Entrada", family: "MG" },
  { reference: "physical_" + "2".repeat(64), alias: "Contacto sintético · Ventana", family: "MR" },
  { reference: "physical_" + "3".repeat(64), alias: "Contacto sintético · Sin lectura", family: "MG" },
].map((row, i) => ({ ...row, device_id: String(i + 6).repeat(32), active: true, actions: [], settings: {} }));
const emptyContacts = () => Object.fromEntries(contactDevices.map(row => [row.reference, { open: null, reported_at: null }]));
let contactReads = 0, contactObservation = { state: "unknown", observed_at: null, contacts: emptyContacts() };
let revisionReads = 0, revisionObservation = { state: "unknown", observed_at: null, date: null };
const reportReference = "a".repeat(32);
const routineObservations = {}, routineSequences = {};
let routineConflict = false, routineLegal = true, routineReads = 0, routineWrites = 0;
const routineSources = id => id === "synthetic-one" ? ["smart", "legacy", "protect_me", "door_lock"] : ["smart", "door_lock"];
const syntheticReminder = () => ({ description: "Aviso sintético <literal>", active: false, action: "PARCIAL", repeat: true,
  prenotification: false, startDate: "2028-02-29", endDate: null, days: "1000010", time: "20:30", onFly: false,
  cancel: false, postpone: false, postponeTime: null, reminder_ref: "a".repeat(64), reminder_state: "b".repeat(64) });
const remoteRoutines = Object.fromEntries(entriesForRoutines().map(id => [id, { preference: false, reminder: syntheticReminder() }]));
function entriesForRoutines() { return ["synthetic-one", "synthetic-two"]; }
const routineRuntime = id => (routineObservations[id] ??= { instance_id: (id === "synthetic-one" ? "1" : "2").repeat(32), sources: {}, notification_preference: {}, reminder_change: {} });
const routineObserved = (id, value) => ({ state: "confirmed", value: structuredClone(value), observed_at: Date.now() / 1000,
  receipt: routineSequences[id] = (routineSequences[id] ?? 0) + 1, last_confirmed: { value: structuredClone(value), observed_at: Date.now() / 1000 } });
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
    `${requests} requests · ${commands} service commands · ${wifiReads} private Wi-Fi reads · ${wifiWrites} private Wi-Fi writes · ${routineReads} routine reads · ${routineWrites} routine writes · ${historyFixture.reads} history reads · ${contactReads} contact reads · ${historyFixture.writes} inbox writes · ${sms} synthetic SMS · words: ${codewordsFixture.reads} reads / ${codewordsFixture.attempts} attempts / ${codewordsFixture.accepted} accepted / ${codewordsFixture.sends} SMS / ${codewordsFixture.acks} ACK · PIN: ${userPinFixture.reads} reads / ${userPinFixture.writeAttempts} write attempts / ${userPinFixture.accepted} accepted / ${userPinFixture.statusAttempts} status attempts / ${userPinFixture.sends} SMS / ${userPinFixture.acks} ACK / ${userPinFixture.confirmed} confirmed · terminals: ${terminalsFixture.reads} reads / ${terminalsFixture.sends} SMS / ${terminalsFixture.acks} ACK · visits: ${visitsFixture.reads} reads / ${visitsFixture.attempts} attempts / ${visitsFixture.accepted} accepted / ${visitsFixture.sends} SMS / ${visitsFixture.acks} ACK / ${visitsFixture.confirmed} confirmed · batteries: ${batteriesFixture.reads} reads / ${batteriesFixture.sends} SMS / ${batteriesFixture.acks} ACK / ${batteriesFixture.verifiedReads} verified reads`);
const flows = new Map();
const demoKeyringId = "1".repeat(32), demoKeyId = "2".repeat(32), demoInactiveKeyId = "3".repeat(32);
const demoActivityView = "5".repeat(64), demoActivityCursor = "6".repeat(64);
const legacyActivationDemo = location.hash === "#legacy-activation-tracking";
let legacyKeyActive = true;
const trackingSettings = {
  "synthetic-one": {controlled: true, email: false, push: true},
  "synthetic-two": {controlled: true, email: false, push: true},
};
const unknownTracking = {controlled: null, email: null, push: null};
let demoKeyAlias = "Llave sintética <literal>";
const partitionedKeyAlias = "Llave particionada de ejemplo", partitionedKeyId = "5".repeat(32);
let partitionedKeyActive = sessionStorage.getItem("synthetic-key-state") !== "inactive";
let keyHolder = "Persona de ejemplo · Propietario";
const assignmentUsers = [
  { value: "6".repeat(64), label: "Persona de ejemplo · Propietario" },
  { value: "7".repeat(64), label: "Otra persona de ejemplo · Administrador" },
];
let comfortVariant = 0;
let flowSequence = 0;
const trackingAlias = id => flows.get(id)?.entryId === "synthetic-two" ? partitionedKeyAlias : demoKeyAlias;
const trackingSnapshot = id => Object.values(trackingSettings[flows.get(id)?.entryId ?? "synthetic-one"]);
const trackingReview = id => {
  const entry = flows.get(id)?.entryId ?? "synthetic-one";
  const keys = entry === "synthetic-one" ? ["controlled", "email", "push"] : ["email", "push"];
  return [...keys.map(name => ({name, type:"boolean", default:trackingSettings[entry][name]})),
    {name:"tracking_confirm", type:"boolean", default:false}];
};
const demoTrackingPhone = () => ({name:"phone_id", selector:{select:{options:[{value:"0",label:"••••18"}]}}});
const demoTrackingCode = () => ({name:"otp_code", selector:{text:{type:"password"}}});
const privateForm = (id, step) => ({
  type: "form", handler: "my_verisure", flow_id: id, step_id: step,
  errors: {},
  description_placeholders: {key_alias: JSON.stringify(flows.get(id)?.legacyActivation ? demoKeyAlias : partitionedKeyAlias),
    assignment: JSON.stringify([partitionedKeyAlias, keyHolder, flows.get(id)?.destination ?? null]),
    snapshot: JSON.stringify([trackingAlias(id), ...trackingSnapshot(id)]),
    message: flows.get(id)?.inboxMessage?.title, date: flows.get(id)?.inboxMessage?.occurred_at},
  data_schema: {
    key_rename: [{ name: "key_ref", options: [["demo-key", demoKeyAlias]] }, { name: "key_alias" }, { name: "key_confirm" }],
    key_rename_phone: [{ name: "phone_id", options: [["0", "••••08"], ["1", "••••19"]] }],
    key_rename_verify: [{ name: "otp_code", selector: { text: { type: "password" } } }],
    key_activation_enable: [{ name: "key_activation_confirm", type: "boolean" }],
    key_activation_disable: [{ name: "key_activation_confirm", type: "boolean" }],
    key_activation_phone: [{ name: "phone_id", selector: {select: {options: [{value: "0", label: "••••18"}, {value: "1", label: "••••27"}]}} }],
    key_activation_verify: [{ name: "otp_code", selector: { text: { type: "password" } } }],
    key_activation_tracking_phone: [demoTrackingPhone()],
    key_activation_tracking_verify: [demoTrackingCode()],
    key_assignment_user: [{ name: "assignment_user", selector: {select: {options: assignmentUsers.filter(user => user.label !== keyHolder)}} }],
    key_assignment_review: [{ name: "assignment_confirm", type: "boolean" }],
    key_assignment_phone: [{ name: "phone_id", selector: {select: {options: [{value: "0", label: "••••18"}]}} }],
    key_assignment_verify: [{ name: "otp_code", selector: {text: {type: "password"}} }],
    key_tracking_review: trackingReview(id),
    key_tracking_phone: [demoTrackingPhone()],
    key_tracking_verify: [demoTrackingCode()],
    key_tracking_followup_phone: [demoTrackingPhone()],
    key_tracking_followup_verify: [demoTrackingCode()],
    inbox_mark_read: [{name:"inbox_confirm", type:"boolean", default:false}],
    inbox_mark_unread: [{name:"inbox_confirm", type:"boolean", default:false}],
    inbox_read_phone: [demoTrackingPhone()],
    inbox_read_verify: [demoTrackingCode()],
    alarm_wifi: [{ name: "wifi_ssid" }, { name: "wifi_passphrase", selector: { text: { type: "password" } } }, { name: "wifi_confirm" }],
    wifi_status: [],
  }[step],
});
const element = document.querySelector("my-verisure-panel");
element.hass = {
  language: "es",
  fetchWithAuth: async (path, request) => {
    if (path === `/api/my_verisure/key_activity/synthetic-one/${demoKeyId}`) {
      requests++;
      receipt();
      if (!enabled || request.method !== "POST" || request.cache !== "no-store"
        || request.headers["X-My-Verisure-Scope"] !== demoActivityView) return new Response(null, { status: 404 });
      const page = JSON.parse(request.body);
      const offset = page.offset ?? 0;
      if (offset && (offset !== 30 || page.cursor !== demoActivityCursor)) return new Response(null, { status: 404 });
      return Response.json({entry_id: "synthetic-one", device_id: demoKeyId, scope: demoActivityView, alias: demoKeyAlias, offset,
        items: [{reference: (offset ? "7" : "8").repeat(64), title: offset ? "Segundo evento de ejemplo" : "Primer evento de ejemplo", kind: 41,
          signal_type: 41, occurred_at: "2026-03-01 09:00:00"}],
        unattributed: offset ? 0 : 1, next: offset ? null : {offset: 30, cursor: demoActivityCursor}});
    }
    if (path.startsWith("/api/my_verisure/keyring/")) {
      requests++;
      receipt();
      const entryId = path.slice("/api/my_verisure/keyring/".length);
      if (!enabled || request.method !== "POST" || request.cache !== "no-store") return new Response(null, { status: 404 });
      if (entryId === "synthetic-two") {
        return Response.json({entry_id: "synthetic-two", keyring_id: "4".repeat(32), items: [
          {device_id: partitionedKeyId, alias: partitionedKeyAlias, kind: "1", active: partitionedKeyActive, can_rename: false, can_change_activation: true, can_assign: true, can_read_activity: false, tracking: {...trackingSettings["synthetic-two"]}, can_change_tracking: partitionedKeyActive},
        ]});
      }
      if (entryId !== "synthetic-one") return new Response(null, { status: 404 });
      return Response.json({entry_id: "synthetic-one", keyring_id: demoKeyringId, items: [
        {device_id: demoKeyId, alias: demoKeyAlias, kind: "1", active: legacyKeyActive, can_rename: true, can_change_activation: legacyActivationDemo, can_assign: false, can_read_activity: legacyKeyActive && trackingSettings["synthetic-one"].controlled, tracking: {...trackingSettings["synthetic-one"]}, can_change_tracking: true},
        {device_id: demoInactiveKeyId, alias: "Otra llave sintética", kind: "0", active: false, can_rename: false, can_change_activation: false, can_assign: false, can_read_activity: false, tracking: unknownTracking, can_change_tracking: false},
        {device_id: null, alias: null, kind: null, active: null, can_rename: false, can_change_activation: false, can_assign: false, can_read_activity: false, tracking: unknownTracking, can_change_tracking: false},
      ]});
    }
    if (!enabled || !revisionObservation.date || path !== "/api/my_verisure/remote_revision_report/synthetic-one"
      || request.method !== "POST" || request.headers["X-My-Verisure-Observation"] !== reportReference) return new Response(null, { status: 404 });
    return new Response("%PDF-1.7\n1 0 obj\n<<>>\nendobj\n%%EOF\n", { headers: { "Content-Type": "application/pdf" } });
  },
  callWS: async (message) => {
    requests++;
    receipt();
    if (message.type === "my_verisure/keyring/activation") {
      const legacy = legacyActivationDemo && message.config_entry_id === "synthetic-one" && message.device_id === demoKeyId;
      const partitioned = message.config_entry_id === "synthetic-two" && message.device_id === partitionedKeyId;
      if (!enabled || !legacy && !partitioned) throw Error("Synthetic key unavailable");
      const active = legacy ? legacyKeyActive : partitionedKeyActive;
      const id = "demo-flow-" + ++flowSequence;
      flows.set(id, {step: active ? "key_activation_disable" : "key_activation_enable",
        entryId: message.config_entry_id, legacyActivation: legacy, targeted: true, targetActive: !active});
      return {type: "form", handler: "my_verisure", flow_id: id};
    }
    if (message.type === "my_verisure/keyring/assignment") {
      if (!enabled || message.config_entry_id !== "synthetic-two" || message.device_id !== partitionedKeyId) throw Error("Synthetic key unavailable");
      const id = "demo-flow-" + ++flowSequence;
      flows.set(id, {step: "key_assignment_user", entryId: "synthetic-two", targeted: true});
      return {type: "form", handler: "my_verisure", flow_id: id};
    }
    if (message.type === "my_verisure/keyring/tracking") {
      const expected = message.config_entry_id === "synthetic-one" ? demoKeyId : partitionedKeyId;
      if (!enabled || !Object.hasOwn(trackingSettings, message.config_entry_id) || message.device_id !== expected
        || expected === partitionedKeyId && !partitionedKeyActive) throw Error("Synthetic tracking unavailable");
      const id = "demo-flow-" + ++flowSequence;
      flows.set(id, {step:"key_tracking_review", entryId: message.config_entry_id, targeted:true});
      return {type:"form", handler:"my_verisure", flow_id:id};
    }
    if (message.type === "my_verisure/keyring/rename") {
      if (!enabled || message.config_entry_id !== "synthetic-one" || message.device_id !== demoKeyId) throw Error("Synthetic key unavailable");
      const id = "demo-flow-" + ++flowSequence;
      flows.set(id, {step: "key_rename", entryId: "synthetic-one", targeted: true});
      return {type: "form", handler: "my_verisure", flow_id: id};
    }
    if (message.type === "my_verisure/inbox/read_state") {
      if (!enabled || message.config_entry_id !== "synthetic-one") throw Error("Synthetic inbox unavailable");
      const {row} = historyFixture.select(message.config_entry_id, message.selection);
      const id = "demo-flow-" + ++flowSequence;
      flows.set(id, {step:row.unread ? "inbox_mark_read" : "inbox_mark_unread", entryId:message.config_entry_id,
        targeted:true, selection:message.selection, inboxMessage:row});
      return {type:"form", handler:"my_verisure", flow_id:id};
    }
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
              actions: enabled ? ["get_comfort", "get_wifi_configuration", "get_entry_exit_delays", "list_keys", "list_routines", ...historyFixture.actions(id), ...(id === "synthetic-one" ? ["rename_key", "set_routine_notifications", "rename_reminder", "get_contact_states", "get_last_remote_revision"] : []), id === "synthetic-one" ? "set_entry_exit_delays" : "set_partition_delays"] : [],
              contact_states: enabled && id === "synthetic-one" ? structuredClone(contactObservation) : {},
              last_remote_revision: enabled && id === "synthetic-one" ? structuredClone(revisionObservation) : {},
              remote_revision_report_ref: enabled && id === "synthetic-one" && revisionObservation.date ? reportReference : null,
              history: historyFixture.catalog(id, enabled),
              routine_sources: enabled ? routineSources(id) : [],
              routines: structuredClone(routineObservations[id] ?? {}),
              private_actions: enabled ? ["set_wifi_configuration", "codewords", "terminals", "visits", "batteries", "key_tracking", ...(visitsFixture.canManage() ? ["visits_manage"] : []), ...(id === "synthetic-two" ? ["key_activation", "key_assignment", "user_pin_read", ...(userPinFixture.changes ? ["user_pin_change"] : [])] : ["key_activity", "inbox_read_state", ...(legacyActivationDemo ? ["key_activation"] : [])])] : [],
              key_activity_view: enabled && id === "synthetic-one" ? demoActivityView : null,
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
                ...(id === "synthetic-one" ? contactDevices : []),
              ],
            }
          : null,
      };
    }
    if (message.type !== "call_service")
      throw Error("Unsupported synthetic command");
    commands++;
    receipt();
    if (historyFixture.supports(message.service)) {
      if (!enabled) throw Error("Synthetic management revoked");
      const { config_entry_id: id, ...values } = message.service_data;
      try { return await historyFixture.read(id, message.service, values); }
      finally { receipt(); }
    }
    if (["list_routines", "set_routine_notifications", "rename_reminder"].includes(message.service)) {
      const { config_entry_id: id, ...values } = message.service_data, model = routineRuntime(id), remote = remoteRoutines[id];
      if (!enabled) throw Error("Synthetic management revoked");
      const source = message.service === "list_routines" ? values.variant : message.service === "rename_reminder" ? "protect_me" : "legacy";
      if (!routineSources(id).includes(source)) throw Error("Synthetic source unavailable");
      if (message.service === "list_routines") routineReads++;
      if (fail || routineConflict && message.service !== "list_routines") {
        fail = false; routineConflict = false;
        if (message.service === "set_routine_notifications") model.notification_preference = { ...model.notification_preference, state: "unconfirmed", value: null, receipt: null };
        else model.sources[source] = { ...model.sources[source], state: "unconfirmed", value: null, receipt: null };
        throw Error("Synthetic routine result unconfirmed");
      }
      if (message.service === "list_routines") {
        const info = { description: "Rutina sintética <literal>", active: false, action: "ARMNIGHT", startDate: "2028-02-29", endDate: null, days: "1111100", time: "07:30", repeat: true };
        const response = { items: source === "legacy" ? [info] : source === "protect_me" ? [{ ...remote.reminder }] : source === "door_lock" ? [] : [
          { smartRoutineType: "DAY", schedulerType: "SCHEDULER", active: true, schedulerInfo: { ...info, active: true } },
          { schedulerType: "REMINDER", active: false, reminderInfo: { description: "Aviso sin horario confirmado", active: null, days: null, time: null, action: "TOTAL" } },
        ], ...(["legacy", "protect_me"].includes(source) ? { legal: routineLegal } : {}) };
        if (!routineLegal && source === "protect_me") for (const row of response.items) { delete row.reminder_ref; delete row.reminder_state; }
        model.sources[source] = routineObserved(id, response);
        if (source === "legacy") { model.notification_preference = routineObserved(id, remote.preference); response.notify_only_failures = remote.preference; }
        receipt(); return { response };
      }
      if (message.service === "set_routine_notifications") {
        if (values.expected !== remote.preference) throw Error("Synthetic preference changed");
        const changed = remote.preference !== values.only_failures;
        remote.preference = values.only_failures;
        routineWrites += Number(changed); model.notification_preference = routineObserved(id, remote.preference); receipt();
        return { response: { notify_only_failures: remote.preference, changed } };
      }
      if (!routineLegal || values.expected !== remote.reminder.reminder_state || values.reminder_ref !== remote.reminder.reminder_ref) throw Error("Synthetic reminder changed");
      const changed = remote.reminder.description !== values.name;
      remote.reminder.description = values.name; remote.reminder.reminder_state = remote.reminder.reminder_state === "b".repeat(64) ? "c".repeat(64) : "b".repeat(64);
      model.sources.protect_me = { ...model.sources.protect_me, state: "stale", value: null, receipt: null };
      const response = { name: values.name, changed, reminder_state: remote.reminder.reminder_state };
      model.reminder_change = routineObserved(id, { reminder_ref: values.reminder_ref, ...response });
      routineWrites += Number(changed); receipt(); return { response };
    }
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
    if (message.service === "get_contact_states") {
      if (!enabled || message.service_data.config_entry_id !== "synthetic-one") throw Error("Synthetic contact scope unavailable");
      contactReads++;
      const contacts = emptyContacts();
      if (fail) {
        fail = false;
        contactObservation = { state: "unconfirmed", observed_at: null, contacts };
        receipt();
        throw Error("Synthetic contact read unconfirmed");
      }
      contacts[contactDevices[0].reference] = { open: true, reported_at: "2026-12-03 14:10:00" };
      contacts[contactDevices[1].reference] = { open: false, reported_at: "2026-12-03 14:11:00" };
      const observed_at = Date.now() / 1000;
      contactObservation = { state: "confirmed", observed_at, contacts };
      receipt();
      return { response: { contacts, observed_at } };
    }
    if (message.service === "get_last_remote_revision") {
      if (!enabled || message.service_data.config_entry_id !== "synthetic-one") throw Error("Synthetic inspection scope unavailable");
      revisionReads++;
      if (fail) {
        fail = false;
        revisionObservation = { state: "unconfirmed", date: null, observed_at: null };
        throw Error("Synthetic inspection unavailable");
      }
      const observed_at = Date.now() / 1000, date = revisionReads === 1 ? "2026-09-10" : null;
      revisionObservation = { state: "confirmed", date, observed_at };
      return { response: { date, observed_at } };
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
      return { type:"menu", handler:"my_verisure", flow_id:id, step_id:"installation_management", menu_options:["key_rename", "alarm_wifi", "wifi_status", "codewords", "terminals", "visits", "batteries", ...(values.entry_id === "synthetic-two" ? ["user_pin"] : [])] };
    }
    const id = path.split("/").at(-1);
    if (method === "DELETE") { flows.delete(id); return {}; }
    const flow = flows.get(id), step = flow?.step;
    if (enabled && method === "GET" && flow?.targeted) return privateForm(id, step);
    if (!step || method !== "POST") throw Error("Synthetic flow unavailable");
    if (!enabled) { flows.delete(id); return { type:"abort", handler:"my_verisure", flow_id:id, reason:"management_disabled" }; }
    await new Promise((resolve) => setTimeout(resolve, 300));
    if (step === "key_activation_enable" || step === "key_activation_disable") {
      if (values.key_activation_confirm !== true) throw Error("Synthetic confirmation required");
      flow.step = "key_activation_phone";
      return privateForm(id, flow.step);
    }
    if (step === "key_activation_phone") {
      if (!["0", "1"].includes(values.phone_id)) throw Error("Synthetic phone unavailable");
      sms++; receipt();
      flow.step = "key_activation_verify";
      return privateForm(id, flow.step);
    }
    if (step === "key_activation_verify") {
      if (!/^\d{6}$/.test(values.otp_code)) throw Error("Synthetic code unavailable");
      if (flow.legacyActivation) {
        legacyKeyActive = flow.targetActive;
        flow.step = "key_activation_tracking_phone";
        return privateForm(id, flow.step);
      }
      flows.delete(id);
      partitionedKeyActive = flow.targetActive;
      sessionStorage.setItem("synthetic-key-state", partitionedKeyActive ? "active" : "inactive");
      return {type:"abort", handler:"my_verisure", flow_id:id,
        reason: partitionedKeyActive ? "key_activation_enabled" : "key_activation_disabled"};
    }
    if (step === "key_activation_tracking_phone") {
      if (values.phone_id !== "0") throw Error("Synthetic tracking phone unavailable");
      sms++; receipt();
      flow.step = "key_activation_tracking_verify";
      return privateForm(id, flow.step);
    }
    if (step === "key_activation_tracking_verify") {
      if (!/^\d{6}$/.test(values.otp_code)) throw Error("Synthetic tracking code unavailable");
      flows.delete(id);
      return {type:"abort", handler:"my_verisure", flow_id:id,
        reason: legacyKeyActive ? "key_activation_enabled" : "key_activation_disabled"};
    }
    if (step === "key_assignment_user") {
      const selected = assignmentUsers.find(user => user.value === values.assignment_user && user.label !== keyHolder);
      if (!selected) throw Error("Synthetic user unavailable");
      flow.destination = selected.label;
      flow.step = "key_assignment_review";
      return privateForm(id, flow.step);
    }
    if (step === "key_assignment_review") {
      if (values.assignment_confirm !== true) throw Error("Synthetic confirmation required");
      flow.step = "key_assignment_phone";
      return privateForm(id, flow.step);
    }
    if (step === "key_assignment_phone") {
      if (values.phone_id !== "0") throw Error("Synthetic phone unavailable");
      sms++; receipt();
      flow.step = "key_assignment_verify";
      return privateForm(id, flow.step);
    }
    if (step === "key_assignment_verify") {
      if (!/^\d{6}$/.test(values.otp_code)) throw Error("Synthetic code unavailable");
      keyHolder = flow.destination;
      flows.delete(id);
      return {type: "abort", handler: "my_verisure", flow_id: id, reason: "key_assignment_saved"};
    }
    if (step === "key_tracking_review") {
      const {tracking_confirm: confirmed, ...settings} = values;
      if (confirmed !== true) throw Error("Synthetic confirmation required");
      flow.tracking = {...trackingSettings[flow.entryId], ...settings};
      flow.step = "key_tracking_phone";
      return privateForm(id, flow.step);
    }
    if (step === "key_tracking_phone" || step === "key_tracking_followup_phone") {
      if (values.phone_id !== "0") throw Error("Synthetic phone unavailable");
      sms++; receipt();
      flow.step = step === "key_tracking_phone" ? "key_tracking_verify" : "key_tracking_followup_verify";
      return privateForm(id, flow.step);
    }
    if (step === "key_tracking_verify" || step === "key_tracking_followup_verify") {
      if (!/^\d{6}$/.test(values.otp_code)) throw Error("Synthetic code unavailable");
      if (step === "key_tracking_verify" && flow.entryId === "synthetic-one") {
        flow.step = "key_tracking_followup_phone";
        return privateForm(id, flow.step);
      }
      trackingSettings[flow.entryId] = flow.tracking;
      flows.delete(id);
      return {type:"abort", handler:"my_verisure", flow_id:id, reason:"key_tracking_saved"};
    }
    if (step === "inbox_mark_read" || step === "inbox_mark_unread") {
      if (values.inbox_confirm !== true) throw Error("Synthetic confirmation required");
      flow.step = "inbox_read_phone";
      return privateForm(id, flow.step);
    }
    if (step === "inbox_read_phone") {
      if (values.phone_id !== "0") throw Error("Synthetic phone unavailable");
      sms++; receipt();
      flow.step = "inbox_read_verify";
      return privateForm(id, flow.step);
    }
    if (step === "inbox_read_verify") {
      if (!/^\d{6}$/.test(values.otp_code)) throw Error("Synthetic code unavailable");
      await historyFixture.change(flow.entryId, flow.selection);
      flows.delete(id);
      receipt();
      return {type:"abort", handler:"my_verisure", flow_id:id, reason:"inbox_read_saved"};
    }
    if (step.startsWith("batteries")) {
      const result = batteriesFixture.step(id, flow, values);
      if (result.type === "abort") flows.delete(id);
      receipt(); return result;
    }
    if (step.startsWith("visits")) {
      const result = visitsFixture.step(id, flow, values);
      if (result.type === "abort") flows.delete(id);
      receipt(); return result;
    }
    if (step.startsWith("terminals")) {
      const result = terminalsFixture.step(id, flow, values);
      if (result.type === "abort") flows.delete(id);
      receipt(); return result;
    }
    if (step.startsWith("user_pin")) {
      const result = userPinFixture.step(id, flow, values);
      if (result.type === "abort") flows.delete(id);
      receipt(); return result;
    }
    if (step.startsWith("codewords")) {
      const result = codewordsFixture.step(id, flow, values);
      if (result.type === "abort") flows.delete(id);
      receipt(); return result;
    }
    if (step === "installation_management") {
      if (!["key_rename", "alarm_wifi", "wifi_status", "codewords", "user_pin", "terminals", "visits", "batteries"].includes(values.next_step_id)) throw Error("Synthetic selection unavailable");
      if (values.next_step_id === "user_pin" && flow.entryId !== "synthetic-two") throw Error("Synthetic PIN installation unavailable");
      flow.step = values.next_step_id;
      if (flow.step === "batteries") return { type: "menu", handler: "my_verisure", flow_id: id, step_id: "batteries", menu_options: ["batteries_read"] };
      if (flow.step === "visits") return { type: "menu", handler: "my_verisure", flow_id: id, step_id: "visits", menu_options: ["visits_read"] };
      if (flow.step === "terminals") return { type: "menu", handler: "my_verisure", flow_id: id, step_id: "terminals", menu_options: ["terminals_read"] };
      if (flow.step === "user_pin") return { type: "menu", handler: "my_verisure", flow_id: id, step_id: "user_pin", menu_options: ["user_pin_read", ...(userPinFixture.changes ? ["user_pin_change"] : [])] };
      if (flow.step === "codewords") return { type: "menu", handler: "my_verisure", flow_id: id, step_id: "codewords", menu_options: ["codewords_read", "codewords_change"] };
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
      flow.alias = values.key_alias;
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
    if (step === "key_rename_verify" && flow.targeted) demoKeyAlias = flow.alias;
    flows.delete(id);
    return { type: "abort", handler: "my_verisure", flow_id: id, reason: "key_rename_successful" };
  },
};
document.querySelector("#theme").onclick = () =>
  document.body.classList.toggle("dark");
document.querySelector("#wordScenario").onchange = event => { codewordsFixture.scenario = event.target.value; };
document.querySelector("#expireWords").onclick = () => {
  element._words.now = () => performance.now() + 300001;
  element._words.tick();
};
document.querySelector("#failure").onclick = () => {
  fail = true;
};
document.querySelector("#gate").onclick = () => {
  enabled = !enabled;
  for (const id of Object.keys(routineObservations)) delete routineObservations[id];
};
document.querySelector("#routineConflict").onclick = () => { routineConflict = true; };
document.querySelector("#routineConsent").onclick = () => { routineLegal = !routineLegal; };
document.querySelector("#expireRoutines").onclick = () => {
  for (const model of Object.values(routineObservations)) for (const row of [...Object.values(model.sources), model.notification_preference, model.reminder_change])
    if (row.observed_at) { row.state = "stale"; row.value = null; row.receipt = null; }
  element._controller.refresh();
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
document.querySelector("#historyFailure").onclick = () => { historyFixture.failure = true; };
document.querySelector("#historyChallenge").onclick = () => { historyFixture.challenge = true; };
document.querySelector("#historyCounts").onclick = () => { historyFixture.unknownCounts = !historyFixture.unknownCounts; };
document.querySelector("#historyCap").onclick = () => { historyFixture.cap = !historyFixture.cap; };
document.querySelector("#expireHistory").onclick = () => { historyFixture.expire(); element._controller.refresh(); };
document.querySelectorAll("aside a").forEach(link => link.addEventListener("click", event => {
  event.preventDefault();
  const target = new URL(link.href);
  history.pushState(null, "", target.pathname + target.search);
  window.dispatchEvent(new CustomEvent("location-changed"));
}));

document.querySelector("#pinScenario").onchange = event => { userPinFixture.scenario = event.target.value; };
document.querySelector("#pinChanges").onchange = event => { userPinFixture.changes = event.target.checked; element._controller.refresh(); };
document.querySelector("#expirePin").onclick = () => { element._pins.now = () => performance.now() + 300001; element._pins.tick(); };

document.querySelector("#pinRevoke").onclick = () => { enabled = false; flows.clear(); element._controller.refresh(); };

document.querySelector("#terminalScenario").onchange = event => { terminalsFixture.scenario = event.target.value; };
document.querySelector("#terminalRevoke").onclick = () => { enabled = false; flows.clear(); element._controller.refresh(); };

document.querySelector("#visitScenario").onchange = event => { visitsFixture.scenario = event.target.value; element._controller.refresh(); };
document.querySelector("#visitRevoke").onclick = () => { enabled = false; flows.clear(); element._controller.refresh(); };

document.querySelector("#batteryScenario").onchange = event => { batteriesFixture.scenario = event.target.value; element._controller.refresh(); };
document.querySelector("#batteryRevoke").onclick = () => { enabled = false; flows.clear(); element._controller.refresh(); };
