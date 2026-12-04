import { exact } from "./private-rest-flow.js";

export function privateInstallationScope(selected, field) {
  if (typeof selected?.entry_id !== "string" || !/^[A-Za-z0-9_-]{1,128}$/.test(selected.entry_id)) return null;
  const scope = selected[field];
  return typeof scope === "string" && /^[a-f0-9]{64}$/.test(scope) ? scope : null;
}

export class PrivateInstallationRead {
  constructor(send, changed, now, source) {
    this.send = send;
    this.changed = changed;
    this.now = now ?? (() => performance.now());
    this.source = source;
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
    if (state && (this.source.scope(selected) !== state.scope || selected.entry_id !== state.entry || this.now() >= state.expiry)) this.clear();
  }

  async read(selected) {
    return this.exchange(selected, { method: "POST" });
  }

  async exchange(selected, request, target, fields = this.source.fields) {
    const scope = this.source.scope(selected);
    if (scope === null || this.state?.pending) return;
    const generation = ++this.generation;
    const expiry = this.now() + 300000;
    const entry = selected.entry_id;
    const { path, errors, project } = this.source;
    this.state = { entry, scope, expiry, pending: true, rows: null, error: "" };
    this.changed();
    try {
      const response = await this.send(`/api/my_verisure/${path}/${entry}`, {
        ...request,
        headers: { ...request.headers, "X-My-Verisure-Scope": scope },
        cache: "no-store",
        redirect: "error",
      });
      if (generation !== this.generation) return;
      if (this.now() >= expiry) { this.clear(); return; }
      if (!response.ok) {
        this.state.error = errors[response.status] ?? errors.unavailable;
        return;
      }
      const result = await response.json();
      if (generation !== this.generation) return;
      if (this.now() >= expiry) { this.clear(); return; }
      if (!exact(result, ["entry_id", "scope", ...fields]) || result.entry_id !== entry || result.scope !== scope) throw Error(errors.unavailable);
      if (fields.includes("omitted") && (!Number.isInteger(result.omitted) || result.omitted < 0 || result.omitted > 256)) throw Error(errors.unavailable);
      this.state.rows = project(result, target);
    } catch {
      if (generation === this.generation) this.state.error = errors.unavailable;
    } finally {
      if (generation === this.generation) { this.state.pending = false; this.changed(); }
    }
  }
}
