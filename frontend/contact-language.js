import { PrivateInstallationRead, privateInstallationScope } from "./private-installation-read.js";
import { exact } from "./private-rest-flow.js";

const code = /^[A-Za-z0-9][A-Za-z0-9_-]{0,31}$/;
const reviewId = /^[a-f0-9]{32}$/;
const unavailable = "contact_language_unavailable";
const statuses = new Set([null, "UNKNOWN", "SOFT_VALIDATED", "IN_PROGRESS", "FAILED"]);

export function contactLanguageScope(selected) {
  return selected?.reason === null ? privateInstallationScope(selected, "contact_language_scope") : null;
}

function parse({ current, options, channels, review, changed }, target) {
  if (!Array.isArray(options) || options.length > 40
    || !exact(channels, ["email", "phone"]) || !statuses.has(channels.email) || !statuses.has(channels.phone))
    throw Error(unavailable);
  const seen = new Set(), choices = [];
  for (const row of options) {
    if (!exact(row, ["id", "label"]) || typeof row.id !== "string" || !code.test(row.id) || seen.has(row.id)
      || typeof row.label !== "string" || !row.label.trim() || Array.from(row.label).length > 80
      || /[\p{C}\p{Zl}\p{Zp}]/u.test(row.label)) throw Error(unavailable);
    seen.add(row.id);
    choices.push({ id: row.id, label: row.label });
  }
  if (current === null ? review !== null : !seen.has(current) || typeof review !== "string" || !reviewId.test(review))
    throw Error(unavailable);
  if (target === undefined ? changed !== null : typeof changed !== "boolean" || current !== target) throw Error(unavailable);
  return { current, choices, channels: { ...channels }, review, changed };
}

export class ContactLanguage extends PrivateInstallationRead {
  constructor(send, changed, now) {
    super(send, changed, now, {
      scope: contactLanguageScope,
      path: "contact_language",
      fields: ["current", "options", "channels", "review", "changed"],
      errors: {
        409: "contact_language_verification", 412: "contact_language_unconfirmed",
        428: "contact_language_verify_result", 503: "contact_language_paused", unavailable,
      },
      project: parse,
    });
  }

  choose(selected, desired) {
    this.reconcile(selected);
    const state = this.state;
    if (!state?.rows?.choices.some(row => row.id === desired) || state.rows.current === null) return;
    state.choice = desired;
    this.changed();
  }

  async save(selected, reference) {
    this.reconcile(selected);
    const state = this.state;
    if (!state?.choice || state.choice === state.rows.current || reference !== state.rows.review) return;
    await this.exchange(selected, { method: "PUT", headers: {
      "X-My-Verisure-Review": reference, "X-My-Verisure-Language": state.choice,
    } }, state.choice);
  }
}
