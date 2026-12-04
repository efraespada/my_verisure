// Shared private HA REST lifetime; consumers validate operation-specific forms.
const root = "config/config_entries/flow";
export const record = value => value !== null && typeof value === "object" && !Array.isArray(value);
export const exact = (value, keys) => record(value) && Object.keys(value).length === keys.length && Object.keys(value).sort().every((key, index) => key === [...keys].sort()[index]);
const safeId = value => typeof value === "string" && /^[A-Za-z0-9_-]{1,128}$/.test(value);

export class PrivateRestFlow {
  constructor(request, changed, now, namespace) {
    this.namespace = namespace;
    this.request = request; this.changed = changed; this.now = now;
    this.active = true; this.generation = 0; this.revision = 0; this.id = null; this.deadline = 0;
    this.state = this._empty();
  }
  _current(generation) { return this.active && generation === this.generation; }
  async _delete(id) {
    if (!safeId(id)) return;
    try { await this.request("DELETE", root + "/" + id); } catch { /* No retry or provider effect. */ }
  }
  async cancel(error = "") {
    const id = this.id; this.generation++; this.id = null;
    this.state = { ...this._empty(), error }; this.changed(); await this._delete(id);
  }
  async dispose() { this.active = false; await this.cancel(); }
  async tick() {
    if (this.state.entryId && this.now() >= this.deadline) { await this.cancel(`${this.namespace}_expired`); return true; }
    return false;
  }
  _adopt(result) {
    if (!record(result) || result.handler !== "my_verisure" || !safeId(result.flow_id) || this.id !== null && result.flow_id !== this.id) throw Error("private_scope");
    this.id = result.flow_id;
  }
  async start(entryId, mode) {
    if (!this.active || this.state.entryId || !safeId(entryId) || !["read", "change"].includes(mode)) return;
    const generation = ++this.generation;
    this.deadline = this.now() + 300000;
    this.state = { ...this._empty(), entryId, mode, busy: true }; this.changed();
    try {
      let result = await this.request("POST", root, { handler: "my_verisure", entry_id: entryId });
      if (!this._current(generation)) {
        if (record(result) && result.handler === "my_verisure") await this._delete(result.flow_id);
        return;
      }
      this._adopt(result);
      for (const [step, choice] of [["installation_management", this.namespace], [this.namespace, this.namespace + "_" + mode]]) {
        if (result.type !== "menu" || result.step_id !== step || !Array.isArray(result.menu_options) || !result.menu_options.includes(choice)) throw Error("private_menu");
        result = await this.request("POST", root + "/" + this.id, { next_step_id: choice });
        if (!this._current(generation)) return;
        this._adopt(result);
      }
      this._receive(result, "open");
    } catch { if (this._current(generation)) await this.cancel(`${this.namespace}_unconfirmed`); }
    finally { if (this._current(generation)) { this.state.busy = false; this.changed(); } }
  }
  async startTarget(entryId, deviceId, open) {
    if (typeof deviceId !== "string" || !/^[a-f0-9]{32}$/.test(deviceId)) return;
    return this.startSelection(entryId, deviceId, open, { deviceId });
  }
  async startSelection(entryId, target, open, metadata = {}) {
    if (!this.active || this.state.entryId || !safeId(entryId)) return;
    const generation = ++this.generation;
    this.deadline = this.now() + 300000;
    this.state = { ...this._empty(), ...metadata, entryId, busy: true }; this.changed();
    try {
      let result = await open(entryId, target);
      if (!this._current(generation)) {
        if (record(result) && result.handler === "my_verisure") await this._delete(result.flow_id);
        return;
      }
      this._adopt(result);
      if (result.type === "form") {
        result = await this.request("GET", root + "/" + this.id);
        if (!this._current(generation)) return;
      }
      this._receive(result, "open");
    } catch { if (this._current(generation)) await this.cancel(`${this.namespace}_unconfirmed`); }
    finally { if (this._current(generation)) { this.state.busy = false; this.changed(); } }
  }
  async submit(values, expected = null) {
    if (!this.active || this.state.busy || !this.state.step) return;
    if (expected && (expected.entry !== this.state.entryId || expected.generation !== this.generation || expected.receipt !== this.state.receipt || expected.step !== this.state.step)) return;
    if (this.now() >= this.deadline) { await this.tick(); return; }
    if (!this._valid(values)) { this.state.error = `${this.namespace}_input_invalid`; this.changed(); return; }
    const generation = this.generation, previous = this.state.step;
    this.state.busy = true; this.state.error = ""; this._submitted?.(values); this.changed();
    try {
      const pending = this.request("POST", root + "/" + this.id, values); values = null;
      const result = await pending;
      if (!this._current(generation)) return;
      this._receive(result, previous);
    } catch { if (this._current(generation)) await this.cancel(`${this.namespace}_unconfirmed`); }
    finally { if (this._current(generation)) { this.state.busy = false; this.changed(); } }
  }
}
