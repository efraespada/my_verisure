# Last remote revision implementation plan

**Goal** — Provide the latest provider-reported remote inspection date in the
My Verisure panel and native installation card after an explicit read.

**Architecture** — The owner context supplies the already fetched installation
identity. A typed, session-bound read selects only the date. Both surfaces use
the current entry's volatile observation and the existing paced service.

**Tools** — Python, Home Assistant 2026.11.2, pytest, Node, ha-ui.

- [x] Pin the official service, installation argument, date and display rules.
  Keep the appointment, battery cases and private downloadable report separate.
- [x] Exercise strict calendar parsing, entitlement and exact scope. Make the
  adapter send one fixed date query with the selected installation's own IBS
  argument and project only the validated date.
- [x] Publish a fresh local receipt only for the same entry, permissions,
  session and installation identity. Clear it on failure, expiry or scope loss.
- [x] Wire one administrator read to the panel and native installation
  devices. Verify unavailable, missing date, confirmed and stale observations.
- [x] Run the local and distribution checks and publish the versioned evidence.
  Record public-source, synthetic and remaining household acceptance in the
  English SDD. Check the published PR's exact source through CI.
