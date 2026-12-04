# Reported sensor suspensions implementation plan

**Goal** — Expose the service-98 suspension overview and selected detector read through the same My Verisure panel and native device links.

**Architecture** — Check owner and administrator scope, resolve exact provider zones from the current registry, and make one paced query for the requested view. Keep the results in an uncacheable authenticated response and bounded frontend memory.

- [x] Implement a pure zone and schedule projection for the aggregate and per-device results. Match the official sensor families and zone construction. Preserve missing dates, unknown active flags and unmapped rows. Keep results separate from alarm state.
- [x] Route native installation and detector links to the same explicit private panel read. Opening a link checks local eligibility and adds no provider request.
- [x] Verify ordinary, partial and malformed replies, permissions, changes during a read and expiry. Build and verify the supported Core package and rollback.
- [x] Document the public contracts and synthetic acceptance in the English SDD and catalog. Carry forward the separate real service and protection-effect gates.
