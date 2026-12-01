# Implementing the app capabilities in Home Assistant

The [configuration audit](../../technical/2026-11-24-configuration-screen-audit.md)
and [capability catalog](../../../specs/CATALOG.md) define the work. Start with
independently testable changes that reuse the installation snapshot, session
and provider admission already owned by each entry.

- [x] Register physical hardware from the full installation device list.
  Keep the existing hub and its entity associations available to current
  automations. Use the HA registry for devices without entities. Test duplicate
  names, late discovery, partial snapshots, user customizations and reload.
- [x] Expose confirmed read contracts through Home Assistant's action UI.
  Begin with account-scoped maintenance and device capabilities where response
  fields are established. Keep long operations outside routine polling.
- [x] Implement remote settings separately from HA names. Confirm the
  target identifier, permitted input and result per device, panel and field.
- [x] Expose confirmed routine, comfort, and maintenance reads under demand.
- [ ] Verify and implement remaining routine, activity and maintenance workflows.
- [ ] Resolve authorization and transport for connected hardware, protected
  administration and personal services before making those actions available.

Use built-in HA controls where they fit. Any custom UI that follows HA's component
patterns will use `vypdev/ha-ui`. The household total arming test is excluded.
