// Private REST presentation. HA owns session/entry leases, permissions and readback.
const root = "config/config_entries/flow";
const record = value => value !== null && typeof value === "object" && !Array.isArray(value);
const safeId = value => typeof value === "string" && /^[A-Za-z0-9_-]{1,128}$/.test(value);
const fields = ["wifi_confirm", "wifi_passphrase", "wifi_ssid"];
const failures = {
  management_disabled: "management_disabled", management_unavailable: "wifi_unavailable",
  wifi_installation_unavailable: "wifi_unavailable", wifi_form_expired: "wifi_expired",
  wifi_provider_blocked: "wifi_paused", wifi_read_unconfirmed: "wifi_unconfirmed", wifi_change_unconfirmed: "wifi_unconfirmed",
};
const escapeName = value => value.replace(/[\\`*_{}\[\]()#+\-.!<>|~]/g, character => "\\" + character);
const networkName = value => typeof value === "string" && !!value.trim() && !/[\p{C}]/u.test(value) && new TextEncoder().encode(value).length <= 32;

function displayName(value) {
  if (typeof value !== "string" || value.length > 256) throw Error("wifi_name");
  const decoded = value.replace(/\\([\\`*_{}\[\]()#+\-.!<>|~])/g, "$1");
  if (!networkName(decoded) || escapeName(decoded) !== value) throw Error("wifi_name");
  return decoded;
}

export class WifiFlow {
  constructor(request, changed, now = () => performance.now()) {
    this.request = request; this.changed = changed; this.now = now;
    this.active = true; this.generation = 0; this.id = null; this.deadline = 0;
    this.state = this._empty();
  }
  _empty() {
    return { entryId: null, mode: null, step: null, busy: false, ssid: null, error: "", notice: "" };
  }
  _current(generation) { return this.active && generation === this.generation; }
  async _delete(id) {
    if (!safeId(id)) return;
    try { await this.request("DELETE", root + "/" + id); }
    catch { /* No retry; HA's scope deadline remains authoritative. */ }
  }
  async cancel(error = "") {
    const id = this.id;
    this.generation++; this.id = null;
    this.state = { ...this._empty(), error }; this.changed();
    await this._delete(id);
  }
  async dispose() { this.active = false; await this.cancel(); }
  async tick() {
    if (this.state.entryId && this.now() >= this.deadline) { await this.cancel("wifi_expired"); return true; }
    return false;
  }
  _adopt(result) {
    if (!record(result) || result.handler !== "my_verisure" || !safeId(result.flow_id)
        || this.id !== null && result.flow_id !== this.id) throw Error("wifi_scope");
    this.id = result.flow_id;
  }
  async start(entryId, mode) {
    if (!this.active || this.state.entryId || !safeId(entryId) || !["read", "change"].includes(mode)) return;
    const generation = ++this.generation;
    this.deadline = this.now() + 300000;
    this.state = { ...this._empty(), entryId, mode, busy: true }; this.changed();
    try {
      let result = await this.request("POST", root, { handler: "my_verisure", entry_id: entryId });
      if (!this._current(generation)) { await this._delete(result?.flow_id); return; }
      if (safeId(result?.flow_id)) this.id = result.flow_id;
      this._adopt(result);
      if (result.type === "menu") {
        const step = mode === "read" ? "wifi_status" : "alarm_wifi";
        if (result.step_id !== "installation_management" || !Array.isArray(result.menu_options) || !result.menu_options.includes(step)) throw Error("wifi_menu");
        result = await this.request("POST", root + "/" + this.id, { next_step_id: step });
        if (!this._current(generation)) return;
      }
      this._receive(result, "open");
    } catch { if (this._current(generation)) await this.cancel("wifi_unconfirmed"); }
    finally { if (this._current(generation)) { this.state.busy = false; this.changed(); } }
  }
  _receive(result, previous) {
    this._adopt(result);
    if (result.type === "abort") {
      const confirmed = result.reason === "reconfigure_successful" && ["alarm_wifi", "reconfigure"].includes(previous) && this.state.mode === "change";
      this.id = null;
      this.state = { ...this._empty(), notice: confirmed ? "wifi_confirmed" : "",
        error: confirmed ? "" : Object.hasOwn(failures, result.reason) ? failures[result.reason] : "wifi_unconfirmed" };
      return;
    }
    if (result.type !== "form" || !Array.isArray(result.data_schema)) throw Error("wifi_form");
    const hasErrors = record(result.errors) && Object.keys(result.errors).length > 0;
    if (this.state.mode === "read") {
      if (previous !== "open" || result.step_id !== "wifi_status" || result.data_schema.length || hasErrors
          || !record(result.description_placeholders) || Object.keys(result.description_placeholders).join() !== "ssid") throw Error("wifi_read");
      this.state.ssid = displayName(result.description_placeholders.ssid);
      this.state.step = "wifi_status"; this.state.notice = "wifi_read_received";
      return;
    }
    if (!["alarm_wifi", "reconfigure"].includes(result.step_id) || previous !== "open" && previous !== result.step_id
        || result.data_schema.map(field => field.name).sort().join() !== fields.join()
        || result.data_schema.find(field => field.name === "wifi_passphrase").selector?.text?.type !== "password"
        || previous !== "open" && !hasErrors) throw Error("wifi_schema");
    this.state.step = result.step_id;
    this.state.error = hasErrors ? "wifi_input_invalid" : "";
  }
  _valid(values) {
    return record(values) && Object.keys(values).sort().join() === fields.join()
      && values.wifi_confirm === true && networkName(values.wifi_ssid)
      && typeof values.wifi_passphrase === "string" && (/^[ -~]{8,63}$/.test(values.wifi_passphrase) || /^[a-fA-F0-9]{64}$/.test(values.wifi_passphrase));
  }
  async submit(values) {
    if (!this.active || this.state.busy || this.state.mode !== "change" || !this.state.step) return;
    if (this.now() >= this.deadline) { await this.tick(); return; }
    if (!this._valid(values)) { this.state.error = "wifi_input_invalid"; this.changed(); return; }
    const generation = this.generation, previous = this.state.step;
    this.state.busy = true; this.state.error = ""; this.changed();
    try {
      const pending = this.request("POST", root + "/" + this.id, values);
      values = null;
      const result = await pending;
      if (!this._current(generation)) return;
      this._receive(result, previous);
    } catch { if (this._current(generation)) await this.cancel("wifi_unconfirmed"); }
    finally { if (this._current(generation)) { this.state.busy = false; this.changed(); } }
  }
}
