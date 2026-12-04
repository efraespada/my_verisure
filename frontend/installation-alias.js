import { PrivateInstallationRead, privateInstallationScope } from "./private-installation-read.js";

const reviewId = /^[a-f0-9]{32}$/;
const nonprintable = /[\p{C}\p{Zl}\p{Zp}]|[^\S ]/u;
const unavailable = "installation_alias_unavailable";

export function installationAliasScope(selected) {
  return selected?.reason === null ? privateInstallationScope(selected, "installation_alias_scope") : null;
}

export function validInstallationAlias(value) {
  return typeof value === "string" && !!value.trim() && value.length <= 15 && !nonprintable.test(value);
}

function parse({ alias, review, changed }, target) {
  if (typeof review !== "string" || !reviewId.test(review)
    || alias !== null && (typeof alias !== "string" || !alias || alias.length > 128 || nonprintable.test(alias))
    || (target === undefined ? changed !== null : typeof changed !== "boolean" || alias !== target)) throw Error(unavailable);
  return { alias, review, changed };
}

export class InstallationAlias extends PrivateInstallationRead {
  constructor(send, changed, now) {
    super(send, changed, now, {
      scope: installationAliasScope,
      path: "installation_alias",
      fields: ["alias", "review", "changed"],
      errors: {
        409: "installation_alias_verification", 412: "installation_alias_unconfirmed",
        428: "installation_alias_verify_result", 503: "installation_alias_paused", unavailable,
      },
      project: parse,
    });
  }

  edit(selected, desired) {
    this.reconcile(selected);
    if (!this.state?.rows || typeof desired !== "string" || desired.length > 15) return;
    this.state.draft = desired;
    this.changed();
  }

  async save(selected, reference) {
    this.reconcile(selected);
    const state = this.state;
    if (!state?.rows || !validInstallationAlias(state.draft) || state.draft === state.rows.alias || reference !== state.rows.review) return;
    await this.exchange(selected, {
      method: "PUT", headers: { "Content-Type": "application/json", "X-My-Verisure-Review": reference },
      body: JSON.stringify({ alias: state.draft }),
    }, state.draft);
  }
}
