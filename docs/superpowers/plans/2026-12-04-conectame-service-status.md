# Conéctame installation service status implementation plan

**Goal** — Let the authorized installation owner read the provider-reported Conéctame service status from the My Verisure panel or installation device.

**Architecture** — Reuse the private installation read and the shared request gate. Select only `status` from the official `xSGetUnprotectedHomeConf` query for the selected installation. Bind the read to active visible service 82, the HA administrator and the current provider owner session. Treat phone enrolment and presence as separate scopes.

- [x] Confirm the official `status` values and mobile-specific selection. Implement the minimal read and strict status projection. Test scope, unknown values, permission changes and challenges using invented data.
- [x] Add matching native installation and panel entry points. Require an explicit read and clear the result on expiry, hide, or scope loss. Verify that neither entry point can change the service or request mobile permissions.
- [x] Record public source, isolated HA and browser evidence separately from household acceptance. Check coverage, distribution and compatibility before updating the draft PR.
