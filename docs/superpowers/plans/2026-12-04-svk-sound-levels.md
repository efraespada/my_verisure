# Verisure SVK sound levels implementation plan

**Goal** — Expose the configured entry/exit, general and voice sound levels of a selected supported SVK keypad in Home Assistant.

**Architecture** — Retain the official `zoneId` in the existing device-list read. Resolve an active `VV` keypad with a unique provider zone and enabled HA device under service 508. A private panel/native read uses one `xSGetSVKConfig` request, verifies the returned identity, and projects the three recognized settings. Opening either entry point issues no provider request.

- [x] Preserve the optional wire identity and validate the owner, installation, session, hardware and selected reference. Cover duplicates, wrong identity, unknown levels and scope revocation.
- [x] Connect the private panel and native device links. Verify a selected read, bounded receipt, scope loss, challenge and backoff with invented data.
- [x] Record the official, isolated HA and browser evidence separately from household acceptance. Verify the local package and rollback before publishing for PR checks.
