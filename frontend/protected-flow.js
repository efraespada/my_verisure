// Private REST presentation only. The existing config flow owns authorization,
// session/resource/change binding, SMS acknowledgement, single use and readback.
const root = "config/config_entries/flow";
const steps = {
  key_rename: ["key_alias", "key_confirm", "key_ref"],
  key_rename_phone: ["phone_id"],
  key_rename_verify: ["otp_code"],
};
const failures = {
  management_disabled: "management_disabled",
  wifi_installation_unavailable: "protected_unavailable",
  key_rename_unavailable: "protected_unavailable",
  key_rename_expired: "protected_expired",
  key_rename_provider_blocked: "protected_paused",
};
const flowId = (id) => typeof id === "string" && /^[a-zA-Z0-9_-]{1,128}$/.test(id);

export class KeyAliasFlow {
  constructor(request, changed, now = () => performance.now(), startDevice = null) {
    this.request = request;
    this.changed = changed;
    this.now = now;
    this.startDevice = startDevice;
    this.active = true;
    this.generation = 0;
    this.id = null;
    this.deadline = 0;
    this.state = this._empty();
  }
  _empty() {
    return { entryId: null, deviceId: null, step: null, options: [], busy: false, error: "", notice: "" };
  }
  _current(generation) {
    return this.active && generation === this.generation;
  }
  async _delete(id) {
    if (!flowId(id)) return;
    try { await this.request("DELETE", root + "/" + id); }
    catch { /* No retry: expiry and backend single-use rules remain authoritative. */ }
  }
  async cancel(error = "") {
    const id = this.id;
    this.generation++;
    this.id = null;
    this.state = { ...this._empty(), error };
    this.changed();
    await this._delete(id);
  }
  async dispose() {
    this.active = false;
    await this.cancel();
  }
  async tick() {
    if (this.state.entryId && this.now() >= this.deadline) {
      await this.cancel("protected_expired");
      return true;
    }
    return false;
  }
  _adopt(result) {
    if (!result || result.handler !== "my_verisure" || !flowId(result.flow_id)) throw Error("flow_scope");
    if (this.id !== null && result.flow_id !== this.id) throw Error("flow_scope");
    this.id = result.flow_id;
  }
  async start(entryId, deviceId = null) {
    if (!this.active || this.state.entryId || typeof entryId !== "string" || !entryId || entryId.length > 128) return;
    if (deviceId !== null && (typeof deviceId !== "string" || !/^[a-f0-9]{32}$/.test(deviceId) || !this.startDevice)) return;
    const generation = ++this.generation;
    this.deadline = this.now() + 300000;
    this.state = { ...this._empty(), entryId, deviceId, busy: true };
    this.changed();
    try {
      let result = deviceId === null
        ? await this.request("POST", root, { handler: "my_verisure", entry_id: entryId })
        : await this.startDevice(entryId, deviceId);
      if (!this._current(generation)) { await this._delete(result?.flow_id); return; }
      // This response was created by our start request; own its cleanup even if
      // its handler/schema is incompatible. Never adopt a later foreign flow.
      if (flowId(result?.flow_id)) this.id = result.flow_id;
      this._adopt(result);
      if (deviceId !== null && result.type === "form") {
        result = await this.request("GET", root + "/" + this.id);
        if (!this._current(generation)) return;
      } else if (result.type === "menu" && deviceId === null) {
        if (result.step_id !== "installation_management" || !Array.isArray(result.menu_options) || !result.menu_options.includes("key_rename")) throw Error("flow_menu");
        result = await this.request("POST", root + "/" + this.id, { next_step_id: "key_rename" });
        if (!this._current(generation)) return;
      }
      this._receive(result, "open");
    } catch {
      if (this._current(generation)) await this.cancel("protected_unconfirmed");
    } finally {
      if (this._current(generation)) { this.state.busy = false; this.changed(); }
    }
  }
  _receive(result, previous) {
    this._adopt(result);
    if (result.type === "abort") {
      const confirmed = result.reason === "key_rename_successful" && ["key_rename", "key_rename_verify"].includes(previous);
      this.id = null;
      this.state = { ...this._empty(),
        notice: confirmed ? "protected_confirmed" : "",
        error: confirmed ? "" : (Object.hasOwn(failures, result.reason) ? failures[result.reason] : "protected_unconfirmed"),
      };
      return;
    }
    const next = { open: ["key_rename"], key_rename: ["key_rename", "key_rename_phone"], key_rename_phone: ["key_rename_verify"], key_rename_verify: ["key_rename_verify"] };
    if (result.type !== "form" || !next[previous].includes(result.step_id) || !Array.isArray(result.data_schema)) throw Error("flow_step");
    const names = result.data_schema.map((field) => field.name).sort();
    if (names.join() !== steps[result.step_id].join()) throw Error("flow_schema");
    const hasErrors = Object.keys(result.errors ?? {}).length > 0;
    if (previous === result.step_id && !hasErrors) throw Error("flow_repeat");
    let options = [];
    if (result.step_id !== "key_rename_verify") {
      const name = result.step_id === "key_rename" ? "key_ref" : "phone_id";
      options = result.data_schema.find((field) => field.name === name).options;
      if (!Array.isArray(options) || !options.length || options.length > 512) throw Error("flow_options");
      if (name === "key_ref" && this.state.deviceId !== null && options.length !== 1) throw Error("flow_device_scope");
      const seen = new Set();
      options = options.map((option) => {
        if (!Array.isArray(option) || option.length !== 2 || !option.every((value) => typeof value === "string" && value.length > 0 && value.length <= 256) || seen.has(option[0])) throw Error("flow_options");
        if (name === "phone_id" && !/^[•*xX…\s+-]+\d{1,4}$/.test(option[1])) throw Error("unmasked_phone");
        seen.add(option[0]);
        return [option[0], option[1]];
      });
    } else if (result.data_schema[0].selector?.text?.type !== "password") throw Error("private_code_required");
    this.state.step = result.step_id;
    this.state.options = options;
    this.state.error = hasErrors ? "protected_input_invalid" : "";
    this.state.notice = result.step_id === "key_rename_verify" ? "protected_sms_sent" : "";
  }
  _valid(values) {
    if (!values || typeof values !== "object" || Array.isArray(values)) return false;
    if (Object.keys(values).sort().join() !== steps[this.state.step].join()) return false;
    if (this.state.step === "key_rename_verify") return typeof values.otp_code === "string" && /^\d{6}$/.test(values.otp_code);
    const choice = this.state.step === "key_rename" ? values.key_ref : values.phone_id;
    if (!this.state.options.some(([id]) => id === choice)) return false;
    return this.state.step !== "key_rename" || (values.key_confirm === true && typeof values.key_alias === "string" && values.key_alias.length <= 25 && !!values.key_alias.trim());
  }
  async submit(values) {
    if (!this.active || this.state.busy || !this.state.step) return;
    // Acquire the busy flag without yielding, so two clicks cannot both pass it.
    if (this.now() >= this.deadline) { await this.tick(); return; }
    if (!this._valid(values)) { this.state.error = "protected_input_invalid"; this.changed(); return; }
    const generation = this.generation;
    const previous = this.state.step;
    this.state.busy = true;
    this.state.error = "";
    this.changed();
    try {
      const result = await this.request("POST", root + "/" + this.id, values);
      if (!this._current(generation)) return;
      this._receive(result, previous);
    } catch {
      if (this._current(generation)) await this.cancel("protected_unconfirmed");
    } finally {
      if (this._current(generation)) { this.state.busy = false; this.changed(); }
    }
  }
}
