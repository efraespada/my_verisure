import { exact } from "./private-rest-flow.js";

const deviceId = value => typeof value === "string" && /^[a-f0-9]{32}$/.test(value);
const allowed = (selected, entry) => selected?.entry_id === entry && selected.reason === null && selected.actions.includes("list_keys");

export class Keyring {
  constructor(fetch, changed, now = () => performance.now()) {
    this.fetch = fetch;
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
    if (this.state && (!allowed(selected, this.state.entry) || this.now() >= this.state.deadline)) this.clear();
  }

  async read(selected) {
    const entry = selected?.entry_id;
    if (!entry || !allowed(selected, entry) || this.state?.busy) return;
    const generation = ++this.generation;
    const deadline = this.now() + 300000;
    this.state = { entry, deadline, busy: true, keyringId: null, items: null, error: false };
    this.changed();
    try {
      const response = await this.fetch(`/api/my_verisure/keyring/${encodeURIComponent(entry)}`, { method: "POST", cache: "no-store" });
      if (!response.ok) throw Error("keyring_result");
      const result = await response.json();
      if (generation !== this.generation) return;
      if (!exact(result, ["entry_id", "keyring_id", "items"]) || result.entry_id !== entry || !deviceId(result.keyring_id)
        || !Array.isArray(result.items) || result.items.length > 256) throw Error("keyring_result");
      const identifiers = new Set();
      for (const row of result.items) {
        if (!exact(row, ["device_id", "alias", "kind", "active", "can_rename", "can_change_activation", "can_assign", "can_read_activity", "tracking", "can_change_tracking"])
          || row.device_id !== null && (!deviceId(row.device_id) || identifiers.has(row.device_id) || row.device_id === result.keyring_id)
          || row.alias !== null && (typeof row.alias !== "string" || row.alias.length > 256)
          || ![null, "0", "1"].includes(row.kind) || row.active !== null && typeof row.active !== "boolean"
          || typeof row.can_rename !== "boolean" || typeof row.can_change_activation !== "boolean" || typeof row.can_assign !== "boolean"
          || typeof row.can_read_activity !== "boolean"
          || !exact(row.tracking, ["controlled", "email", "push"])
          || Object.values(row.tracking).some(value => value !== null && typeof value !== "boolean")
          || typeof row.can_change_tracking !== "boolean"
          || (row.can_rename || row.can_change_activation || row.can_assign || row.can_read_activity || row.can_change_tracking) && row.device_id === null
          || row.can_change_tracking && (row.active !== true || Object.values(row.tracking).includes(null))
          || row.can_read_activity && row.active !== true
          || (row.can_change_activation || row.can_assign) && row.active === null) throw Error("keyring_row");
        if (row.device_id !== null) identifiers.add(row.device_id);
      }
      if (this.now() >= deadline) { this.clear(); return; }
      Object.assign(this.state, { keyringId: result.keyring_id, items: result.items });
    } catch {
      if (generation === this.generation) this.state.error = true;
    } finally {
      if (generation === this.generation) { this.state.busy = false; this.changed(); }
    }
  }
}
