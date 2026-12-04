import { privateInstallationScope } from "./private-installation-read.js";
import { exact, record } from "./private-rest-flow.js";

const referencePattern = /^[a-f0-9]{32}$/;
const codePattern = /^[0-9]{6,8}$/;
const errors = { 409: "contract_intervention", 503: "contract_paused" };
const maxBytes = 8 * 1024 * 1024;

export function contractScope(selected) {
  return privateInstallationScope(selected, "contract_scope");
}

function challenge(result, state, action) {
  if (!exact(result, ["entry_id", "scope", "reference", "step", "phones"]) || result.entry_id !== state.entry
      || result.scope !== state.scope || typeof result.reference !== "string" || !referencePattern.test(result.reference)
      || !record(result.phones)) throw Error("contract_unavailable");
  const options = Object.entries(result.phones);
  if (action === "send" && result.step === "code" && result.reference === state.reference && options.length === 0) return result;
  if (action !== "read" || result.step !== "phone" || !options.length || options.length > 16) throw Error("contract_unavailable");
  if (!options.every(([id, label], index) => id === String(index) && typeof label === "string" && /^••••[0-9]{2,4}$/.test(label))
      || new Set(options.map(([, label]) => label)).size !== options.length) throw Error("contract_unavailable");
  return result;
}

export class ContractDocument {
  constructor(send, changed, now = () => performance.now()) {
    this.send = send;
    this.changed = changed;
    this.now = now;
    this.state = null;
  }

  _request(state, body) {
    const headers = { "X-My-Verisure-Scope": state.scope };
    const options = { method: "POST", cache: "no-store", redirect: "error", headers };
    if (body) {
      headers["Content-Type"] = "application/json";
      options.body = JSON.stringify(body);
    }
    return this.send(`/api/my_verisure/contract_document/${state.entry}`, options);
  }

  async _cancel(state, reference) {
    try { await this._request(state, { action: "cancel", reference }); } catch { /* The lease also expires on the server. */ }
  }

  clear() {
    const state = this.state;
    if (!state) return;
    this.state = null;
    this.changed();
    if (state.reference) void this._cancel(state, state.reference);
  }

  reconcile(selected) {
    const state = this.state;
    if (state && (contractScope(selected) !== state.scope || selected.entry_id !== state.entry || this.now() >= state.expiry)) this.clear();
  }

  async read(selected, current, save) {
    if (!current() || this.state?.pending || this.state?.reference) return;
    const scope = contractScope(selected);
    if (!scope) return;
    this.state = { entry: selected.entry_id, scope, expiry: this.now() + 300000,
      reference: null, step: null, phones: {}, pending: false, error: "", notice: "" };
    return this._exchange(this.state, "read", null, current, save);
  }

  async submit(selected, action, value, current, save) {
    if (!current()) return;
    this.reconcile(selected);
    const state = this.state;
    if (!state || state.pending || !state.reference) return;
    const sending = action === "send" && state.step === "phone" && typeof value === "string" && Object.hasOwn(state.phones, value);
    const confirming = action === "verify" && state.step === "code" && typeof value === "string" && codePattern.test(value);
    if (!sending && !confirming) {
      state.error = "contract_input_invalid";
      this.changed();
      return;
    }
    return this._exchange(state, action, value, current, save);
  }

  async _exchange(state, action, value, current, save) {
    const available = () => this.state === state && this.now() < state.expiry && current();
    state.pending = true;
    state.error = "";
    this.changed();
    try {
      const request = this._request(state, action === "read" ? null : { action, reference: state.reference, value });
      value = null;
      const response = await request;
      if (response.status === 202) {
        const reply = challenge(await response.json(), state, action);
        if (!available()) { await this._cancel(state, reply.reference); return; }
        Object.assign(state, { reference: reply.reference, step: reply.step, phones: reply.phones });
        return;
      }
      if (!available()) return;
      Object.assign(state, { reference: null, step: null, phones: {} });
      if (response.status === 204 && action !== "send") { state.notice = "contract_empty"; return; }
      if (response.status !== 200 || action === "send") {
        state.error = errors[response.status] ?? "contract_unavailable";
        return;
      }
      if (response.headers.get("Content-Type") !== "application/pdf") throw Error("contract_unavailable");
      const blob = await response.blob();
      if (!available()) return;
      if (!(blob.size > 0 && blob.size <= maxBytes)) throw Error("contract_unavailable");
      save(blob, "my-verisure-contract.pdf");
      state.notice = "contract_downloaded";
    } catch {
      if (available()) {
        const reference = state.reference;
        Object.assign(state, { reference: null, step: null, phones: {}, error: "contract_unavailable" });
        if (reference) void this._cancel(state, reference);
      }
    } finally {
      if (this.state === state) {
        if (!available()) this.clear();
        else { state.pending = false; this.changed(); }
      }
    }
  }
}
