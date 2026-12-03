# Maintenance and battery contracts: source and synthetic boundaries

## Evidence and retained sources

This checkpoint continues the [health SDD](../../specs/system-health-and-maintenance.md)
and the [private workspace plan](../superpowers/plans/2026-12-03-maintenance-and-battery-workspace.md).
Anonymous public JavaScript from `customers.verisure.es` and invented visits are
the evidence. No authenticated account request, appointment, shipment, support
contact, physical replacement or protection operation was made in this campaign.
The last recorded household runtime remains `d0a9d00`, with management disabled;
the separately prepared terminal build `d1d0950` awaits the owner's deployment
decision. New source changes are outside that prepared build's approval scope.

Sources were downloaded with normal TLS, without cookies/authentication or
redirects, and inspected without executing the application. Only focused main
modules are retained; embedded environment configuration is excluded.

| Public source | Bytes | SHA256 |
|---|---:|---|
| [Main 3.9.0](https://customers.verisure.es/3.9.0/static/js/main.92db4f09.js) | 1,863,042 | `08415ec41c6341df5a713a181153dadbf0cda380d3ba50e23f00a30722063b23` |
| [Field maintenance 5608](https://customers.verisure.es/3.9.0/static/js/5608.f8c912da.chunk.js) | 9,148 | `e679ae312e884ab69dee78e78709248ded36571ae8eac2809eb2691050d6c0f6` |
| [Shared scheduling 9601](https://customers.verisure.es/3.9.0/static/js/9601.fff87577.chunk.js) | 13,151 | `286062bc786afc15215409cede16b5028cc55367c57edb48d904ae6177f520c2` |
| [History 4442](https://customers.verisure.es/3.9.0/static/js/4442.0558b6e8.chunk.js) | 2,696 | `a1f126e2890c1a87dce764008f3da53aeff7d4349fca431b8d3629cd6f278b58` |

Focused main modules are 58026 (visit queries), 69837 (route targets and helpers),
42477 (date/slot formatting), 87088 (DIY queries), 28796 (home projections),
73839 (device diagnostics), 654 (DIY routes/components) and 27457 (battery and
delivery states). Main 17155 describes a separate lock-calibration component.
These are static client contracts, not authenticated schema acceptance, grants,
hardware semantics or a production performance measurement.

## Field visits and DIY visits use distinct contracts

Main 69837 names `TARGET_FIELD` and `TARGET_DIY`. The field list in lazy5608
explicitly selects the field target. A display `type` value does not select a
transport, grant permission or prove that a resource is a DIY case.

| Intent | Fixed provider contract | Important distinction |
|---|---|---|
| Visit list | `xSListAppointment(numinst)` | ID, date, slot, duration, type, suspension, creation date and technician URL in the official projection. HA omits the private URL and creation metadata |
| Field capacity | `xSAppointmentCapacity(numinst, maintenanceId, dateFrom)` | Date is a `Datetime!` argument; high/low-priority offers are not bookings |
| DIY capacity | `xSAppointmentCapacityMaintenance(numinst, maintenanceId)` | No `dateFrom` argument; requires an independently eligible DIY resource |
| Field booking | `xSScheduleAppointment(numinst, maintenanceId, date, slot, isFlexible: false)` | The existing HA document uses this exact field contract |
| DIY booking | `xSScheduleDiyMaintenance(numinst, maintenanceId, date, slot)` | Different document; no implicit fallback from a field failure |
| Cancellation | `xSCancelAppointment(numinst, maintenanceId, reason)` | Official reasons are `canNot` and `dontWant`; requires its own confirmed human intent |
| Support contact | `xSMaintenanceCallMe(maintenanceId, reason, operation)` | No `numinst` argument in this document. `NO_AVAILABLE_SLOT`/`CALLME` is an explicit contact intent, not automatic recovery |

The field screen uses service 67; history uses service 95. The history page's
additional descriptive/technician fields do not authorize their publication in
Recorder. The existing HA history projection stays at date and call type.
Country/rollout cutoffs, provider timezone, duration units and attendance state
remain unverified. The official calendar-export helper includes private address
and reason and generates local-format date/time data; this is insufficient
evidence for a HA calendar entity. An offered slot creates no event.

The official short-slot formatter uses ASCII digits in its JavaScript regular
expression. Python's default `\d` also accepted non-ASCII digits. The pure HA
parser now uses explicit `[0-9]` for dates and slots while retaining each valid
provider slot's exact spelling. Normalized clocks are used only for readable
post-write comparison, so `9-13` may confirm as `09:00 - 13:00`.

## Observed visit baseline before an existing action

An optional `expected_revision` now accompanies the existing slot, booking and
cancellation actions. `list_maintenance` publishes `revision` only for a unique
valid resource, explicit `suspended: false`, a valid date/slot pair or two
explicit nulls, and bounded optional metadata. Unknown suspension, partial
schedules and malformed metadata offer no edit revision. The digest binds the
installation, normalized private ID, exact date/slot spelling, suspension and
presence/value of type and duration. Omitted, null, false, zero, integer and
float observations remain distinct. No private ID, technician link or address
is added to the service response.

The adapter compares that digest with the already-required fresh visit list
before a no-op, capacity query or mutation. Stale or unreadable selected data
stops there. The digest adds no provider call, entitlement or atomic server
precondition. Another client can still change a visit after the preflight; the
independent post-write list remains necessary. Existing callers without a
revision keep their original behavior. A revision never grants service 67 or
bypasses current owner, installation or management admission.

The pure intent parser now rejects unsupported operations and non-mapping
inputs explicitly. Previously an unsupported action passed directly to that
parser could enter its cancellation branch; the public adapter already had an
independent supported-action gate. This is a hardened application boundary,
not evidence that arbitrary HA services could previously cancel visits.

## Battery state, shipment and physical steps

Main 27457 defines these distinct DIY states:

| Value | Official state |
|---:|---|
| -1 | `PRE_DIY` |
| 0 | `PROCESSING` |
| 1 | `SENT` |
| 2 | `TIMEOUT` |
| 3 | `RECEIVED` |
| 4 | `MAINTENANCE_ENDED` |
| 5 | `REMOTE_ASSISTANCE_REQUIRED` |
| 6 | `ASSISTANCE_SCHEDULED` |
| 8 | `PENDING_VALIDATION` |

The official tracking helper considers states 1/2/3 and a separate rollout
selector. That selector is not a server authorization grant. Existing HA
tracking re-reads the exact opaque case and those three states before querying
its delivery; the account's rollout selection remains unknown. An unknown
state is not equivalent to completion, no task or permission to start work.

`xSDiyGetBatteriesTracking(maintenanceId)` has no installation variable. Its
official result also contains customer/address/tracking identifiers. The HA
fixed projection excludes them and checks the returned maintenance identity.
`xSDiyGetBatteriesTrackingDetails(maintenanceId)` returns courier and tracking
records without a `res` field. HA projects only bounded known event fields.
The observed delivery states include the provider spelling
`WHAREHOUSE_DEPARTURE`, `IN_PREPARATION`, `IN_DELIVERY`, `DELIVERED`, `INCIDENT`
and `DELIVERED_IN_PARCEL_SHOP`; known incident values are `ABSENT`,
`WRONG_ADDRESS` and `REJECTED`. These facts do not authorize an external tracking
origin, courier contact or shipment retry. No such origin was visited.

`xSDiyGetBatteriesAddress(numinst)`, `xSDiyAcceptance` and `xSDiyResend` have
separate contact/address scopes. Orders, resend and support require separately
reviewed intent and consent. The list's text steps do not authorize fetching
tutorial media or starting protection-affecting work.

The official tutorial component in main 654 invokes `xSDiyInit` on mount. HA
must not copy this behavior: opening a page must remain free of physical or
protection actions. `xSDiyGetTampers` is a query returning `deviceOK`.
`xSDiyCheck` is a mutation returning success, pending validation, attempt and
error information. A check acknowledgement, no tamper, pending validation and
restored protection are separate facts. The authoritative restoration and
failure/reload recovery contracts remain unverified. Guided replacement,
acceptance/resend and smart-lock calibration remain unavailable in HA until
their own acceptance gates are met. Missing household cases do not prevent
synthetic coverage of the independent observations and visit workflows.

## Diagnostics and Comfort remain evidence driven

Main 73839's `xSGetDSRDevicesInfo` has device/zone identity, versions, battery
voltage, RF signal, magnetic state, loss and nested timestamps. The document
alone proves neither units, timestamp basis nor a physical-device join.
Do not derive battery percentage, healthy status or an indoor entity from
those names. Device-category queries are separate observations.

The follow-up identified the official Home Status consumer and exact join for
MG/MR magnetic states. Other diagnostic fields still need consumer evidence.
[Magnetic contact validation](2026-12-03-magnetic-contact-state.md)

The owner's supplied welcome-screen crop remains consistent with the separate
outdoor forecast card, as recorded in the [hardware report](2026-12-02-connected-hardware-readiness.md).
It does not identify an indoor sensor. Provider locality selection is still
unverified; the private locality and original screenshot are not copied here.

## Verification boundary and remaining work

The initial nine regressions failed before production edits: four unsupported
operation inputs, four Unicode slot inputs, and the missing observed revision.
The subsequent focused run passed 409 cases across appointment baseline and
management client tests. `maintenance.py` measured all 93 executable statements
and 38 branches, with zero exclusions and no missing lines/branches. It is now
included in the repository's complete-coverage module gate. Matching-baseline
cases assert two packets for capacity, four for a booking and three for a
cancellation; a conflict or no-op uses one list packet. These are mocked call
counts, not equivalent official-app/HA elapsed-time measurements.

The final complete pinned HA run passed **3,818 tests in 97.16 seconds**.
All **50 critical modules**, **5,328 executable statements** and **1,854
branches** satisfy the complete-coverage gate; the new appointment policy has
no exclusions. Notification and project baseline coverage gates pass. All
**109** HA management-service cases pass, including the nine new optional-
revision forwarding/schema cases. Mypy passes **429 source files** after an
explicit numeric type-narrowing correction. Critical lint, architecture,
documentation, dependency consistency and distribution checks pass. The
unchanged compiled frontend matches its locked sources and licenses; its
**144 Node cases** and **12 measured policy/controller modules** retain complete
lines, branches and functions. No browser or household validation is claimed
for a new private appointment surface, which is not yet implemented.

The first instrumented command used a dotted import target and failed during
HA/native NumPy collection before running any test. The repository's path-based
coverage target in the normal test execution environment collected and passed;
the first failure is retained, not counted as a product test result.

At this boundary checkpoint, the shared private appointment dialogue, phase-
specific SMS, native/panel editors, private battery views and compiled-browser
acceptance remained planned. Subsequent [private visit acceptance](2026-12-03-private-maintenance-visits.md)
and [private battery acceptance](2026-12-03-private-battery-observations.md) record
their source/synthetic implementation. This checkpoint does not complete the health SDD or the broad
capability goal. Non-empty household visits/shipments, real read/write latency,
diagnostic semantics and protection restoration remain explicit acceptance gaps.
