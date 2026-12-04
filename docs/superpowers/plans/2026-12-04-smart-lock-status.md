# Verisure smart lock status implementation plan

**Goal** — Read reported bolt state for entitled, identifiable Verisure locks in Home Assistant.

**Architecture** — Reuse the saved physical inventory and private owner admission. Bind the read to the exact enabled lock roster, session and installation. Use one fixed, paced provider query and project only the alias, reported state and observation time.

**Verification** — Use the pinned Home Assistant suite, frontend tests and a synthetic compiled panel. Keep official source observations and physical acceptance distinct.

- [x] Derive `DR` targets from `xSDeviceList` inventory. Require the lock and status services, a current owner context, an active device and an unambiguous ASCII slot. Recognize numeric and `DR`-prefixed status IDs through exact slot equality.
- [x] Implement `xSGetLockCurrentMode` through the private read transport. Cover duplicate identities, missing rows, provider errors, timestamp format, access revocation, contention and verification requests.
- [x] Add the same explicit read to the My Verisure panel and through native links on the installation and eligible lock devices. Keep results in authenticated private HTTP and clear the panel view on expiry or loss of scope.
- [x] Verify and document the new behavior in the English smart-lock SDD, catalog and evidence. Record the household Matter lock and the separate live requirements for model and command validation.
