import { PrivateInstallationRead, privateInstallationScope } from "./private-installation-read.js";

export function legacyUsersScope(selected) {
  return selected?.reason === null ? privateInstallationScope(selected, "legacy_users_scope") : null;
}

export class LegacyUsers extends PrivateInstallationRead {
  constructor(send, changed, now) {
    super(send, changed, now, {
      scope: legacyUsersScope,
      path: "legacy_users",
      fields: ["users", "omitted"],
      errors: { 409: "legacy_users_intervention", unavailable: "legacy_users_unavailable" },
      project({ users, omitted }) {
        if (!Array.isArray(users) || users.length + omitted > 256
          || users.some(label => typeof label !== "string" || label.length === 0 || [...label].length > 254)
          || new Set(users).size !== users.length) throw Error("legacy_users_unavailable");
        return { accounts: users.slice(), omitted };
      },
    });
  }
}
