# Protected physical key assignment implementation plan

**Goal**

Prepare assignment and transfer of one identified physical key to an existing
eligible user on the partitioned key editor contract.

**Architecture**

The private roster combines fresh key and user observations. The change binds
to a complete hardware identity, a reviewed owner, a destination with a free
compatible slot, current permissions and the installation session. The provider
packet uses the key editor's old and new user fields and preserves activation,
alias and tracking. Readback reconciles the key plus both affected users.

- [x] Implement the bounded roster and typed intent in `core/application/key_assignment.py`,
  reusing the strict private user and permission parsers. Test moves, first
  assignment, missing fields, duplicates, unknown roles, incompatible or
  occupied destinations, foreign references and changed permissions.
- [x] Project the exact hardware and unchanged wire fields in `core/api/access_keys.py`.
  Add a fixed `xSUsers` projection in `core/api/management_queries.py`. Stage
  the private authenticated adapter in `ManagementClient` with current-scope
  preflight, exact-request proof, delegated status and independent readback.
- [x] Exercise the provider adapter with invented records. Cover plain and
  challenged writes, stale baselines, one-use SMS, no fallback write and a
  reconciled result only when target assignment and unrelated fields agree.
- [ ] Connect the private review to the same entry-owned HA and panel
  admission as key activation. Verify permissions, cancellation, expiry,
  targeted confirmation and native/panel behavior. A replacement needs its
  own reviewed displacement and restoration contract.
- [ ] Publish the verified checkpoint to the develop draft PR. Record the
  official-client observations, synthetic tests and remaining household access
  acceptance separately.
