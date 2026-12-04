# Confirm physical device aliases through the provider inventory

**Goal** — Confirm a shared FAST/FSW device rename against the same physical device in a fresh Verisure inventory.

**Architecture** — Keep the existing panel, native device entity and opted-in automation entry points. The management adapter reads the minimally scoped roster before the mutation and after command completion. A pure application policy matches the exact device identity and code and rejects ambiguous or stale edits.

- [x] Record the official camera naming branches and device-list identity fields.
- [x] Add exact-target inventory projection and alias preflight, mutation and independent readback.
- [x] Verify conflict, same-value, permission, scope and uncertain outcomes in the existing client and HA entry points.
- [x] Update the English SDDs and catalog and verify the package and rollback.

The draft evidence and hosted checks are tracked in [PR #12](https://github.com/efraespada/my_verisure/pull/12).
