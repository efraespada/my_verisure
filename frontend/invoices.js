import { PrivateInstallationRead, privateInstallationScope } from "./private-installation-read.js";
import { exact } from "./private-rest-flow.js";
import { calendarDate } from "./routines.js";

const errors = { 409: "invoices_verification", 503: "invoices_paused", unavailable: "invoices_unavailable" };
const maxBytes = 8 * 1024 * 1024;
const referencePattern = /^[a-f0-9]{32}$/;

export function invoiceScope(selected) {
  return privateInstallationScope(selected, "invoice_scope");
}

function project({ invoices, omitted }) {
  if (!Array.isArray(invoices) || invoices.length + omitted > 256) throw Error(errors.unavailable);
  const references = new Set();
  for (const row of invoices) {
    if (!exact(row, ["date", "reference"])
        || (row.date !== null && (typeof row.date !== "string" || calendarDate(row.date) !== row.date))
        || typeof row.reference !== "string" || !referencePattern.test(row.reference) || references.has(row.reference)) {
      throw Error(errors.unavailable);
    }
    references.add(row.reference);
  }
  return { invoices, omitted };
}

export class InvoicesRead extends PrivateInstallationRead {
  constructor(send, changed, now) {
    super(send, changed, now, { scope: invoiceScope, path: "invoices", fields: ["invoices", "omitted"], errors, project });
  }

  async read(selected) {
    if (!this.state?.downloading) return super.read(selected);
  }

  async download(selected, reference, current, save) {
    if (!current()) return;
    this.reconcile(selected);
    const state = this.state;
    if (!state?.rows?.invoices.some(row => row.reference === reference) || state.downloading) return;

    const available = () => this.state === state && this.now() < state.expiry && current();
    state.downloading = true;
    state.error = "";
    this.changed();
    try {
      const response = await this.send(`/api/my_verisure/invoice_document/${state.entry}`, {
        method: "POST",
        headers: { "X-My-Verisure-Scope": state.scope, "X-My-Verisure-Invoice": reference },
        cache: "no-store",
        redirect: "error",
      });
      if (!available()) return;
      if (!response.ok) {
        state.error = errors[response.status] ?? "invoice_download_unavailable";
        return;
      }
      if (response.headers.get("Content-Type") !== "application/pdf") throw Error("invoice_download_unavailable");
      const blob = await response.blob();
      if (!available()) return;
      if (!(blob.size > 0 && blob.size <= maxBytes)) throw Error("invoice_download_unavailable");
      save(blob, "my-verisure-invoice.pdf");
    } catch {
      if (available()) state.error = "invoice_download_unavailable";
    } finally {
      if (this.state === state) {
        if (this.now() >= state.expiry) this.clear();
        else { state.downloading = false; this.changed(); }
      }
    }
  }
}
