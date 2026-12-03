import { exact } from "./private-rest-flow.js";

const limits = { rows: 256, label: 254 };

export function legacyUsersScope(selected) {
  if (selected?.reason !== null || typeof selected.entry_id !== "string" || !/^[A-Za-z0-9_-]{1,128}$/.test(selected.entry_id)) return null;
  const scope = selected.legacy_users_scope;
  return typeof scope === "string" && /^[a-f0-9]{64}$/.test(scope) ? scope : null;
}

export class LegacyUsers {
  constructor(send, changed, now = () => performance.now()) {
    this.send = send;
    this.changed = changed;
    this.now = now;
    this.generation = 0;
    this.state = null;
  }

  clear() {
    if (this.state === null) return;
    this.generation++;
    this.state = null;
    this.changed();
  }

  reconcile(selected) {
    const state = this.state;
    if (state && (legacyUsersScope(selected) !== state.scope || selected.entry_id !== state.entry || this.now() >= state.expiry)) this.clear();
  }

  async read(selected) {
    const scope = legacyUsersScope(selected);
    if (scope === null || this.state?.pending) return;
    const generation = ++this.generation;
    const expiry = this.now() + 300000;
    const entry = selected.entry_id;
    this.state = { entry, scope, expiry, pending: true, rows: null, error: "" };
    this.changed();
    try {
      const response = await this.send(`/api/my_verisure/legacy_users/${entry}`, {
        method: "POST",
        headers: { "X-My-Verisure-Scope": scope },
        cache: "no-store",
        redirect: "error",
      });
      if (generation !== this.generation) return;
      if (this.now() >= expiry) { this.clear(); return; }
      if (response.status === 409) { this.state.error = "legacy_users_intervention"; return; }
      if (!response.ok) throw Error("legacy_users_unavailable");
      const result = await response.json();
      if (generation !== this.generation) return;
      if (this.now() >= expiry) { this.clear(); return; }
      if (!exact(result, ["entry_id", "scope", "users", "omitted"]) || result.entry_id !== entry || result.scope !== scope || !Array.isArray(result.users)
        || !Number.isInteger(result.omitted) || result.omitted < 0 || result.users.length + result.omitted > limits.rows
        || result.users.some(label => typeof label !== "string" || label.length === 0 || [...label].length > limits.label)
        || new Set(result.users).size !== result.users.length) throw Error("legacy_users_unavailable");
      this.state.rows = { accounts: result.users.slice(), omitted: result.omitted };
    } catch {
      if (generation === this.generation) this.state.error = "legacy_users_unavailable";
    } finally {
      if (generation === this.generation) { this.state.pending = false; this.changed(); }
    }
  }
}
