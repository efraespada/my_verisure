# Shared management presentation catalog

Date: 2026-12-02. Backend implementation follows `df41cb5` on
`feature/app-capability-implementation`. Synthetic verification is complete. This
is preparation for the panel delivery; the household runtime remains `6ef06d0`.
No rendered My Verisure panel or new native device controls are claimed here.

## Contract and architecture

`core/application/management_view.py` projects the cached installation and the
existing `ManagementContext` permissions. The payload contains a recognized
panel code, fixed denial reason, public action codes and bounded physical-device
labels. It excludes raw provider IDs, zone codes, capabilities, credentials and
service configuration. Device references reuse the exact deployed SHA-256
algorithm, now owned by pure inventory policy; existing registry IDs are stable.

Executable actions require explicitly enabled management, fresh data, recognized
panel/session capabilities and the provider owner role. Devices also require an
unambiguous code and the existing per-family/service eligibility. Private Wi-Fi
and SMS phases are excluded. Stale or denied views retain cached inventory while
offering no executable actions. More than 512 normalized rows produce an
`inventory_unavailable` result rather than an incomplete executable list.

The synchronous HA command `my_verisure/management/catalog` requires an HA
administrator. Without `config_entry_id`, it returns local entry choices and no
selection. An explicit selection must resolve to its own loaded coordinator,
matching installation and available device-registry records. A bad selection
never falls back to another entry. Disabled, removed and foreign registry targets
are omitted. Current options and lifecycle state are checked on each request.
The HA-owned registration holds no entry reference, timer or task.

The catalog performs no authentication refresh, provider read or mutation. A
visual consumer will execute existing typed services through HA's authenticated
service path, preserving its administrator, origin, target, concurrency,
permission and confirmation checks. This catalog is not a new mutation API.

## Privacy boundaries

The WebSocket command validates endpoint-specific fields after administrator
admission and sends a fixed invalid-request response. This avoids HA's generic
schema error formatter echoing a misplaced value in an error or error-level log.
Regression cases include unexpected code and malformed selection fields.

HA can log raw incoming WebSocket bodies at DEBUG before command dispatch. The
catalog does not control that framework boundary. It accepts no private-form
fields; the future panel must keep codes, phone destinations, passwords and other
protected values on the private workflow transport. Tests distinguish fixed
responses and adapter/error logs from HA's pre-dispatch DEBUG logging. No global
logger configuration or security monitoring is changed.

## Synthetic verification

- Focused policy, WebSocket and registry suite: 69 passed.
- Pure projection: 45 executable statements and 18 branches, zero misses.
- HA catalog adapter: 50 executable statements and 16 branches, zero misses.
- Cases cover administrator/member access, invalid requests, per-entry isolation,
  stale snapshots, permission revocation, closing/unloaded/foreign runtimes,
  absent/disabled/foreign registry targets, bounded output and stable identity.
- Provider authentication calls remain unawaited in the WebSocket cases.

The isolated tests open an authenticated HTTP/WebSocket server on loopback. The
managed filesystem/network sandbox initially rejected the local bind; running
the same test server with the required local-network permission resolved that
environment restriction. The fake coordinator also needed its cleanup method
mocked and the synthetic member refresh token needed a client ID, matching the
pinned HA fixture contract. These test-fixture corrections changed no production
permission or provider behavior.

| Complete check | Result |
|---|---|
| Pinned HA Core 2026.11.2 suite | 2,183 passed |
| Full contextual coverage suite | 2,183 passed; notification and project gates passed |
| Type checking | Passed, 345 source files |
| Critical lint, architecture, documentation and dependency checks | Passed |
| Installable distribution | Passed; both catalog runtime modules are required |
| New policy and adapter | 95 executable statements, 34 branches, zero misses |

No household request or private screenshot was used for this backend acceptance.

## Visual dependency and remaining work

The official npm registry now publishes `@vypdev/ha-ui@0.1.0-next.5`. Its archive
matches integrity
`sha512-MFwp3Jdk+8RjGNtZwpUnVlV67noDZOTSH/yDSdY2HdiMZbyqUR/r4lzbXuvBM4JGlgWgLDFZoYKyTyx7RhkqBg==`.
All 33 source files inspected in the package match Git blobs at upstream
`d7495ca304e0aaece0ddd499e792094fa41e5f53`. A compiled consumer, license/notices,
component registration, mobile behavior and visual/browser acceptance still need
verification. No dependency or package source has yet been shipped by My Verisure.

Continue the panel renderer, entry selection, supported device forms, native
device controls, shared results and private verification presentation. Preserve
the distinction between outdoor forecast and indoor Comfort hardware. Complete
browser and household deployment acceptance before closing the panel delivery.
The [implementation plan](../superpowers/plans/2026-12-02-management-panel-catalog.md)
and [shared foundation SDD](../../specs/app-management-foundation.md) retain this
scope; missing hardware and provider contracts remain independent blockers.
