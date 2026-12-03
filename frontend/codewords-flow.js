// Private REST presentation. HA owns words, scope, OTP and authoritative readback.
const root = "config/config_entries/flow";
const record = value => value !== null && typeof value === "object" && !Array.isArray(value);
const exact = (value, keys) => record(value) && Object.keys(value).sort().join() === [...keys].sort().join();
const safeId = value => typeof value === "string" && /^[A-Za-z0-9_-]{1,128}$/.test(value);
const kinds = ["coercion", "customer", "securitas"];
const fields = ["word_confirm", "word_kind", "word_repeat", "word_value"];
const phone = step => /^codewords_(read|preflight|write|readback)_phone$/.test(step);
const code = step => /^codewords_(read|preflight|write|readback)_verify$/.test(step) || step === "codewords_write_resume";
const escape = value => value.replace(/[\\`*_{}\[\]()#+\-.!<>|~:/]/g, ch => "\\" + ch);
const failures = new Set(["management_disabled", "codewords_unavailable", "codewords_expired", "codewords_unconfirmed", "codewords_conflict", "codewords_readback_unconfirmed", "codewords_paused", "codewords_paused_after_write"]);

function word(value) {
  if (value === "—") return null;
  if (typeof value !== "string" || value.length > 1024) throw Error("word_shape");
  const parsed = JSON.parse(value.replace(/\\([\\`*_{}\[\]()#+\-.!<>|~:/])/g, "$1"));
  if (typeof parsed !== "string" || [...parsed].length > 128 || /[\p{C}\p{Z}]/u.test(parsed.replaceAll(" ", ""))
    || escape(JSON.stringify(parsed)) !== value) throw Error("word_literal");
  return parsed;
}

export class CodewordsFlow {
  constructor(request, changed, now = () => performance.now()) {
    this.request = request; this.changed = changed; this.now = now;
    this.active = true; this.generation = 0; this.revision = 0; this.id = null; this.deadline = 0;
    this.state = this._empty();
  }
  _empty() { return { entryId: null, mode: null, step: null, receipt: 0, busy: false, options: [], words: null, error: "", notice: "" }; }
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
    if (this.state.entryId && this.now() >= this.deadline) { await this.cancel("codewords_expired"); return true; }
    return false;
  }
  _adopt(result) {
    if (!record(result) || result.handler !== "my_verisure" || !safeId(result.flow_id) || this.id !== null && result.flow_id !== this.id) throw Error("word_scope");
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
      for (const [step, choice] of [["installation_management", "codewords"], ["codewords", "codewords_" + mode]]) {
        if (result.type !== "menu" || result.step_id !== step || !Array.isArray(result.menu_options) || !result.menu_options.includes(choice)) throw Error("word_menu");
        result = await this.request("POST", root + "/" + this.id, { next_step_id: choice });
        if (!this._current(generation)) return;
        this._adopt(result);
      }
      this._receive(result, "open");
    } catch { if (this._current(generation)) await this.cancel("codewords_unconfirmed"); }
    finally { if (this._current(generation)) { this.state.busy = false; this.changed(); } }
  }
  _allowed(previous, next) {
    const transitions = {
      open: ["codewords_read_phone", this.state.mode === "read" ? "codewords_view" : "codewords_change"],
      codewords_change: ["codewords_preflight_phone", "codewords_write_phone", "codewords_readback_phone"],
      codewords_read_verify: [this.state.mode === "read" ? "codewords_view" : "codewords_change"],
      codewords_preflight_verify: ["codewords_write_phone", "codewords_readback_phone", "codewords_write_resume"],
      codewords_write_verify: ["codewords_preflight_phone", "codewords_readback_phone"],
      codewords_write_resume: ["codewords_readback_phone"],
    };
    return phone(previous) ? next === previous.replace(/_phone$/, "_verify") : (transitions[previous] ?? []).includes(next);
  }
  _receive(result, previous) {
    this._adopt(result);
    if (result.type === "abort") {
      const verified = this.state.mode === "change" && result.reason === "codewords_verified"
        && ["codewords_change", "codewords_preflight_verify", "codewords_write_verify", "codewords_write_resume", "codewords_readback_verify"].includes(previous);
      const hidden = this.state.mode === "read" && previous === "codewords_view" && result.reason === "codewords_closed";
      this.id = null;
      this.state = { ...this._empty(), notice: verified ? "codewords_verified" : "",
        error: verified || hidden ? "" : failures.has(result.reason) ? result.reason : "codewords_unconfirmed" };
      return;
    }
    const errors = record(result.errors) && Object.keys(result.errors).length > 0;
    if (result.type !== "form" || !Array.isArray(result.data_schema)
      || (previous === result.step_id ? !errors : !this._allowed(previous, result.step_id))) throw Error("word_step");
    const names = result.data_schema.map(field => field.name).sort().join(), step = result.step_id;
    let options = [], words = null;
    if (step === "codewords_view") {
      if (names || errors || !exact(result.description_placeholders, kinds)) throw Error("word_view");
      words = Object.fromEntries(kinds.map(kind => [kind, word(result.description_placeholders[kind])]));
    } else if (step === "codewords_change") {
      const options = result.data_schema.find(field => field.name === "word_kind")?.selector?.select?.options;
      if (names !== fields.join() || !Array.isArray(options) || [...options].sort().join() !== kinds.join()
        || ["word_value", "word_repeat"].some(name => result.data_schema.find(field => field.name === name).selector?.text?.type !== "password")) throw Error("word_edit");
    } else if (phone(step)) {
      options = result.data_schema[0]?.selector?.select?.options;
      if (names !== "phone_id" || !Array.isArray(options) || !options.length || options.length > 16) throw Error("word_phones");
      const ids = new Set(), labels = new Set();
      options = options.map(option => {
        if (!exact(option, ["value", "label"]) || typeof option.value !== "string" || !/^(?:[0-9]|1[0-5])$/.test(option.value) || ids.has(option.value)
          || typeof option.label !== "string" || !/^[•*xX…\s+-]+[0-9]{2,4}$/.test(option.label) || labels.has(option.label)) throw Error("word_phone");
        ids.add(option.value); labels.add(option.label); return [option.value, option.label];
      });
    } else if (!code(step) || names !== "otp_code" || result.data_schema[0].selector?.text?.type !== "password") throw Error("word_code");
    Object.assign(this.state, { step, receipt: ++this.revision, options, words, error: errors ? "codewords_input_invalid" : "",
      notice: code(step) ? step === "codewords_write_resume" ? "codewords_previous_sms" : "codewords_sms_sent" : "" });
  }
  _valid(values) {
    if (!record(values)) return false;
    const step = this.state.step;
    if (step === "codewords_view") return exact(values, []);
    if (step === "codewords_change") return exact(values, fields) && kinds.includes(values.word_kind)
      && typeof values.word_value === "string" && /^[A-Za-z]{2,20}$/.test(values.word_value)
      && values.word_repeat === values.word_value && values.word_confirm === true;
    if (phone(step)) return exact(values, ["phone_id"]) && this.state.options.some(([id]) => id === values.phone_id);
    return code(step) && exact(values, ["otp_code"]) && typeof values.otp_code === "string" && /^[0-9]{6,8}$/.test(values.otp_code);
  }
  async submit(values, expected = null) {
    if (!this.active || this.state.busy || !this.state.step) return;
    if (expected && (expected.entry !== this.state.entryId || expected.generation !== this.generation || expected.receipt !== this.state.receipt || expected.step !== this.state.step)) return;
    if (this.now() >= this.deadline) { await this.tick(); return; }
    if (!this._valid(values)) { this.state.error = "codewords_input_invalid"; this.changed(); return; }
    const generation = this.generation, previous = this.state.step;
    this.state.busy = true; this.state.error = ""; this.changed();
    try {
      const pending = this.request("POST", root + "/" + this.id, values); values = null;
      const result = await pending;
      if (!this._current(generation)) return;
      this._receive(result, previous);
    } catch { if (this._current(generation)) await this.cancel("codewords_unconfirmed"); }
    finally { if (this._current(generation)) { this.state.busy = false; this.changed(); } }
  }
}
