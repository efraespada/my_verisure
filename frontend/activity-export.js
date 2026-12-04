import { privateInstallationScope } from "./private-installation-read.js";

const unavailable = "activity_export_unavailable";
const errors = { 409: "activity_export_verification", 503: "activity_export_paused" };
const maxBytes = 1024 * 1024;
const same = (left, right) => left?.entry === right?.entry && left?.scope === right?.scope
  && left?.instance === right?.instance && left?.receipt === right?.receipt;

export function activityExportSelection(selected, model) {
  const scope = selected?.reason === null ? privateInstallationScope(selected, "activity_export_scope") : null;
  const page = model.sources.find(item => item.source === "activity")?.observation.current;
  if (!scope || !page?.value.items.length || !/^[a-f0-9]{32}$/.test(model.instance)
    || !Number.isSafeInteger(page.receipt) || page.receipt < 1) return null;
  return { entry: selected.entry_id, scope, instance: model.instance, receipt: page.receipt };
}

export class ActivityExport {
  constructor(send, changed) {
    this.send = send;
    this.changed = changed;
    this.state = null;
  }

  clear() {
    if (!this.state) return;
    this.state = null;
    this.changed();
  }

  reconcile(selection) {
    if (this.state && !same(this.state.selection, selection)) this.clear();
  }

  async download(selection, current, save) {
    this.reconcile(selection);
    if (!selection || this.state?.pending || !current()) return;
    const state = { selection, pending: true, error: "", downloaded: false };
    const active = () => this.state === state && current();
    this.state = state;
    this.changed();
    try {
      const response = await this.send(`/api/my_verisure/activity_export/${selection.entry}`, {
        method: "POST",
        headers: {
          "X-My-Verisure-Scope": selection.scope,
          "X-My-Verisure-Activity-Instance": selection.instance,
          "X-My-Verisure-Activity-Receipt": String(selection.receipt),
        },
        cache: "no-store",
        redirect: "error",
      });
      if (!active()) return;
      if (!response.ok) {
        state.error = errors[response.status] ?? unavailable;
        return;
      }
      if (response.headers.get("Content-Type") !== "text/csv; charset=utf-8") throw Error(unavailable);
      const blob = await response.blob();
      if (!active()) return;
      if (!(blob.size > 0 && blob.size <= maxBytes)) throw Error(unavailable);
      save(blob, "my-verisure-activity.csv");
      state.downloaded = true;
    } catch {
      if (active()) state.error = unavailable;
    } finally {
      if (this.state === state) {
        if (current()) { state.pending = false; this.changed(); }
        else this.clear();
      }
    }
  }
}
