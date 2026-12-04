# Verisure activity event descriptions implementation plan

**Goal** — Make the private installation timeline and focused key activity understandable while preserving their reported data and existing read permissions.

**Architecture** — Project the existing `type`/`kind` into original English or Spanish display labels using the official timeline code meanings. Keep the provider value visible, preserve actor/device/source/date fields, and use the same presentation in both views. Conflicting or unsupported values stay visible as reported. The existing queries, outputs and history lifecycle keep their current contracts.

- [x] Check the official timeline renderer, event table and language catalogs. Record the reliable meanings and ambiguous cases before assigning labels.
- [x] Render and test the descriptions in private activity and focused key history, including unknown types, duplicated meanings and numeric strings.
- [x] Verify the compiled panel, coverage and local package. Update the English SDD and catalog with distinct public-source, synthetic and household evidence for the PR.
