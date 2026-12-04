# Download a Smart Notifications occupancy report

**Goal** — Offer the provider's occupancy PDF only for the current authorized incident selection.

**Architecture** — Prepare the report descriptions from a bounded incident detail, retain the prepared request in its existing browser-bound lease, and send the report mutation only after an explicit download. Keep the report data and its source fields out of the roster response. Reuse the private PDF validator and browser download mechanism.

- [x] Verify the official template, filter, placeholder and rollout contracts.
- [x] Implement a pure report builder and verify its line and branch coverage.
- [x] Bind the private download to the selected incident, browser refresh token and provider session. Verify admission, expiry, failure and retry.
- [x] Verify the compiled panel and native-device entry, the pinned Core package and rollback, and the English SDD.

[Draft review into develop](https://github.com/efraespada/my_verisure/pull/12)
