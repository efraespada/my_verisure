import { historyGroups } from "./history.js";
import { exact } from "./private-rest-flow.js";

const digest = value => typeof value === "string" && /^[a-f0-9]{64}$/.test(value);
const deviceId = value => typeof value === "string" && /^[a-f0-9]{32}$/.test(value);
const entryId = value => typeof value === "string" && /^[A-Za-z0-9_-]{1,128}$/.test(value);
const text = (value, limit) => typeof value === "string" && [...value].length <= limit && !/[\p{C}\p{Z}]/u.test(value.replaceAll(" ", ""));
const nullable = (value, limit) => value === null || text(value, limit);
const smallInteger = value => Number.isSafeInteger(value) && value >= 0 && value <= 999999;
const item = row => exact(row, ["reference", "title", "kind", "signal_type", "occurred_at"])
  && (row.reference === null || digest(row.reference)) && nullable(row.title, 128) && historyGroups.keys.includes(row.kind)
  && (smallInteger(row.signal_type) || nullable(row.signal_type, 64)) && nullable(row.occurred_at, 64);

export const keyActivityAllowed = selected => selected?.reason === null && entryId(selected.entry_id)
  && digest(selected.key_activity_view) && Array.isArray(selected.private_actions) && selected.private_actions.includes("key_activity");

export class KeyActivity {
  constructor(fetch, changed, now = () => performance.now()) {
    this.fetch = fetch;
    this.changed = changed;
    this.now = now;
    this.generation = 0;
    this.state = null;
  }

  clear() {
    if (!this.state) return;
    this.generation++;
    this.state = null;
    this.changed();
  }

  reconcile(selected) {
    const state = this.state;
    if (state && (!keyActivityAllowed(selected) || selected.entry_id !== state.entryId
      || selected.key_activity_view !== state.scope || this.now() >= state.deadline)) this.clear();
  }

  async read(selected, device, next = false) {
    if (!keyActivityAllowed(selected) || !deviceId(device) || this.state?.busy) return;
    this.reconcile(selected);
    const previous = this.state;
    const cursor = previous?.deviceId === device ? previous.result?.next : null;
    if (next && !cursor) return;
    const page = next ? cursor : {};
    const generation = ++this.generation;
    const entryId = selected.entry_id, scope = selected.key_activity_view, deadline = this.now() + 300000;
    this.state = { entryId, deviceId: device, scope, deadline, busy: true, result: null, error: null };
    this.changed();
    try {
      const response = await this.fetch(`/api/my_verisure/key_activity/${entryId}/${device}`, {
        method: "POST", cache: "no-store", headers: { "Content-Type": "application/json", "X-My-Verisure-Scope": scope },
        body: JSON.stringify(page),
      });
      if (response.status === 409) {
        if (generation === this.generation) this.state.error = "key_activity_verification_required";
        return;
      }
      if (!response.ok) throw Error("key_activity_unavailable");
      const answer = await response.json();
      if (generation !== this.generation) return;
      if (this.now() >= deadline) { this.clear(); return; }
      if (!exact(answer, ["entry_id", "device_id", "scope", "alias", "offset", "items", "unattributed", "next"])
        || answer.entry_id !== entryId || answer.device_id !== device || answer.scope !== scope || answer.offset !== (page.offset ?? 0)
        || !text(answer.alias, 128) || !answer.alias.trim() || next && answer.alias !== previous.result.alias
        || !Array.isArray(answer.items) || answer.items.length > 30 || !answer.items.every(item)
        || !smallInteger(answer.unattributed) || answer.items.length + answer.unattributed > 30
        || answer.next !== null && (!exact(answer.next, ["offset", "cursor"]) || answer.next.offset !== answer.offset + 30
          || answer.next.offset > 9990 || !digest(answer.next.cursor))) throw Error("key_activity_result");
      this.state.result = answer;
    } catch {
      if (generation === this.generation) this.state.error = "key_activity_unavailable";
    } finally {
      if (generation === this.generation) { this.state.busy = false; this.changed(); }
    }
  }
}
