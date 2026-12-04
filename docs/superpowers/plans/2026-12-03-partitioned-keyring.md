# Partitioned Keyring inventory implementation plan

**Goal**

Use the same explicit Keyring read and native device identities on positively
entitled legacy and partitioned installations. Retain the verified legacy
alias transport and preserve the separate verification gates for access changes.

**Architecture**

`ManagementContext` admits the same `xSKeys` inventory for supported panel
families with service 40. The coordinator requires current owner authority for
the private projection and separately checks legacy alias admission. Native
cards and the frontend share those grants, and device IDs remain scoped to the
entry and physical identity.

## Tasks

- [ ] In `tests/test_keyring.py`, exercise an SDVECU owner with service 40.
  Assert one `LIST_KEYRING` call, two registry IDs, false `can_rename` on each
  row, no native alias button and rejection of a direct rename link. Revoke
  service 40 and assert no extra call. In `test_keyring_projection.py`, use the
  existing management fixture with SDVECU and assert the exact `xSKeys` root.
- [ ] Amend `core/application/management.py` so `LIST_KEYRING` requires a known
  legacy or partitioned panel and service 40. Keep `KEY_RENAME_ACTIONS` on the
  legacy predicate. Use `keyring_form_context(rename=True)` in the native
  control and selected-resource form. Gate private row edit flags, registration
  and the rename WebSocket on the same legacy action.
- [ ] In `frontend/keyring.js` and `frontend/panel.js`, render the inventory
  using the `list_keys` capability. Use `rename_key` for the two alias entry
  points. Extend the demo with a separate invented partitioned inventory and
  test the read-only capability and permission loss in `frontend/keyring.test.js`.
- [ ] Verify `test_keyring.py`, `test_keyring_projection.py` and the Node suite.
  Rebuild and check the frozen panel. Run pinned HA, the critical coverage
  gates, documentation, distribution and draft PR checks. Record separately
  the official read and activation observations, synthetic execution and
  household hardware availability in the SDD and validation report.

## Follow-on activation contract

An activation change requires a distinct intent that binds the requested state
and reviewed baseline. The official editor emits `1` for activation and `2` for
deactivation, while its status selector carries a fixed `1`. A partitioned
activation needs an existing user selected or a separately confirmed assignment.
The legacy tracking rollout changes the completion path. Use a fresh roster
and before/after preservation checks, with any independently required tracking
step reported as its own outcome. The household legacy-slot restoration,
production permissions and approval for a real change remain separate evidence.
