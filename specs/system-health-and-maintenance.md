# System health, Comfort, maintenance and battery replacement

- Status: Draft
- Date: 2026-11-24
- Catalog capability ID: system-health-and-maintenance
- Delivery: Reported panel power from the existing alarm poll, on-demand magnetic contact diagnostics, latest remote inspection date and private PDF download, Comfort, private visits and battery task/shipment observations
- Last verified: 2026-12-04, official panel power mapping and synthetic HA acceptance. Previous contact, inspection and household observations retain their separate evidence.
- Owners: My Verisure maintainers
- Scope: Device health, environment, support visits and battery replacement
- Required review gates: behavior, architecture, testing, documentation, security/operations
- Open decisions blocking readiness: Authenticated System Status and Home Status entitlement and timing, real report availability and verification behavior, additional telemetry and timestamp semantics, live Comfort validation, eligible appointment and battery cases, protection restoration through DIY

## 1. Executive summary

Expose health and maintenance observations with source and age. Keep low-battery notices, battery levels, environmental measurements, forecasts and confirmed repairs as distinct observations.

## 2. Problem, current behavior and evidence

The branch implements Comfort and forecast reads, Comfort threshold settings, visit listing, history, slots, booking, rescheduling and cancellation, and battery tasks, shipment and delivery history. Household tests found forecast data and empty Comfort sensor, appointment and battery task lists. The account lacked the maintenance-history entitlement during the recorded test. Non-empty appointment and shipment cases remain unverified. [Household validation](../docs/validation/2026-12-01-installation-management-ha.md)

Fresh HA and official native Comfort reads on 2026-12-02 both returned an empty environmental-device list; HA returned a forecast. An eligible Verisure environmental resource has not been identified. Appointment and battery replacement cases are still unavailable. Support, entitlement and measurement contracts remain acceptance gates. [Hardware readiness](../docs/validation/2026-12-02-connected-hardware-readiness.md)

The owner's native welcome-screen crop shows the outdoor-weather card. Its locality matches `forecast.city`; the captured response also contains current temperature/humidity and five forecast days. The inspected public client builds this separately from indoor device cards. Preserve provider locality provenance and keep it separate from HA areas. Additional sensor sources remain open to evidence; an empty `xSComfort.devices` list is not proof of their absence elsewhere.

The branch panel now exposes this existing read on demand, with separate indoor and outdoor cards, bounded values, explicit unknown/empty states and five-minute current-observation expiry with dated history. The inspected official module formats the implemented temperature and humidity fields as °C and %. The UI reports query receipt time, not an unverified sensor measurement time. Synthetic transport, scope, revocation, failure, desktop/mobile and keyboard acceptance are recorded in the [Comfort panel report](../docs/validation/2026-12-02-comfort-panel.md). Household deployment/read, non-empty hardware and native device mapping remain open.

The installation card opens that same Comfort section. The panel and card
share the service-68 owner and administrator grant, with no request when
opening the view. An explicit read sends one display-only `xSComfort` request
through authenticated uncacheable HTTP, revalidates the HA and provider
sessions, and handles verification or a service pause without repetition. The
separate automation action keeps its existing response. Household acceptance
of the private route and matched timing remain open. [Private Comfort validation](../docs/validation/2026-12-04-private-comfort.md)

An eligible indoor row now offers a shared private threshold editor. The
explicit review checks the installation-scoped zone and all four provider
values. Saving consumes a five-minute review bound to the HA refresh token and
Verisure session, verifies the baseline against fresh inventory and settings,
and issues one mutation followed by independent readback. A changed baseline,
duplicate zone, expired review or uncertain save requires a new read. Verified
interactive SMS behavior for this mutation, indoor hardware and provider timing
remain open. [Comfort threshold validation](../docs/validation/2026-12-04-comfort-thresholds.md)

The inspected app showed system health, Comfort and climate, device information, maintenance and guided battery replacement. The health detail did not finish loading. The official battery flow can temporarily alter protection while the physical detector is serviced. [Screen audit](../docs/technical/2026-11-24-configuration-screen-audit.md)

The public Home Status consumer supplies the magnetic state and reported
timestamp contract for active, unambiguously matched MG and MR contacts.
The HA panel and device diagnostics share one on-demand observation.
[Magnetic contact validation](../docs/validation/2026-12-03-magnetic-contact-state.md)

The official System Status screen derives the panel's power state from
`powerStatus` in `xSStatus`. HA selects that same field during its existing
alarm read. A fresh, entitled service-97 owner view presents the reported state
and HA receipt time through the dashboard and installation card. Opening the
view adds no provider request. [Panel power validation](../docs/validation/2026-12-04-panel-power-status.md)

## 3. Actors, surfaces and terminology

A system owner authorizes administration. A device supplies a measurement or diagnostic. An appointment slot, booking, review report, battery shipment, tamper indication and temporary replacement session each have their own authority and lifecycle.

## 4. Goals, non-goals and fixed invariants

- HEALTH-1. Publish explicit device diagnostics with age and scope. Missing diagnostics remain unknown.
- HEALTH-2. Require a verified source, unit, device and timestamp for each indoor measurement. Show outdoor forecast separately.
- HEALTH-3. Separate battery notices, measured levels and tamper status. Confirm a state change from authoritative data.
- HEALTH-4. Require eligibility, explicit intent and confirmation for DIY start, extension, completion and any protection change.
- HEALTH-5. Expose authorized shipment details privately. Orders, support calls and bookings require their own human intent.
- HEALTH-6. Separate available slots, confirmed visits and reports. Re-read after appointment changes.
- HEALTH-7. Restore age and reconcile active processes on reload. Preserve confirmed outcomes and avoid automatic restart, cancellation or extension.

Household validation excludes interior-total arming. A sensor notice never initiates a physical maintenance workflow.

## 5. Current versus intended journey

```mermaid
flowchart LR
    A[Authorized resource] --> B[Read source and current status]
    B --> C[Show timestamped observation]
    B --> D[Present explicit eligible operation]
    D --> E[Confirm and reconcile result]
```

The implemented branch reads supported fields on demand and validates an explicit appointment or threshold change. A future guided replacement also tracks eligibility, verified steps and protection restoration.

## 6. Functional behavior and state model

| Area | Contract and evidence |
|---|---|
| Magnetic contacts | With service 531 and a compatible panel, one `xSGetDSRDevicesInfo` query reads the exact MG/MR magnetic projection. HA distinguishes open, closed and unknown and expires current observations at five minutes |
| Panel power | With service 97 and management enabled, the existing `xSStatus` poll reports mains power, power restored, operating on battery or mains unavailable. Missing or unsupported codes remain unknown. The receipt expires after one configured poll interval plus one minute |
| Panel exceptions | The same poll optionally selects `exceptions { status deviceType alias }`. The authenticated owner view shows the reported alerts and HA receipt time. Explicit empty, missing, expired and incomplete lists are distinct. Opening the panel or the installation card introduces no provider request |
| Panel type, version and installation date | A private service-94 read uses the official System Information route. This is installation metadata. Sensor health and observed age have separate contracts. [System information](installation-and-device-settings.md) |
| Remote inspection | A Spanish installation with System Status service 97 and an eligible maintenance source can read its latest `xSGetLastRemoteRevision` calendar date. One paced query uses its existing scoped IBS identity. The native installation card and panel show the date and a separate HA query receipt |
| Remote inspection report | A recent `xSGetLastRemoteRevision` receipt authorizes a separate explicit `xSGetRemoteRevisionReport` request for exactly its observed date. The authenticated attachment is bounded to 8 MiB and requires current HA administrator, installation owner and service permissions |
| Additional system health | Independently validate the remaining DSR and review semantics before exposing them |
| Comfort | `xSComfort` and `xSComfortConfig` with service 68 and a selected resource. Confirm all four thresholds by readback |
| Appointments | `xSListAppointment`, `xSAppointmentCapacity`, `xSScheduleAppointment` and `xSCancelAppointment`. Validate slots or reason and confirm the resulting visit list |
| Battery tasks | `xSDiyList` may return remaining days, media type, written steps and counts of non-digital tasks. Empty results indicate no current tasks in that source |
| Delivery | `get_battery_delivery` and `get_battery_delivery_history` revalidate the opaque `case_ref`. Eligible shipment states include sent, timed out and received. `xSDiyGetBatteriesTracking` and `xSDiyGetBatteriesTrackingDetails` return expected date, courier, stages and incidents |
| Guided replacement | `DIYInit` and `DIYCheck` are mutations. The inspected flow reads `xSDiyGetTampers` until `deviceOK`. Acknowledgement can precede physical completion |
| Support | `mkCallMeMutation` and official channels require an explicit human action |

Comfort separates indoor readings, outdoor weather and app display preferences. “Show on home screen” and “Show forecast” correspond to local presentation choices. A future weather entity needs a verified source and attribution. An operation name such as `xSAllInOne` provides insufficient measurement evidence.

The panel exception list is installation-scoped and private to a current HA
administrator with an active session, Verisure owner access, service 97 and
management enabled. Display the bounded provider alias and device type as hints.
The provider rows supply no stable device identifier in this operation. Preserve
the reported order and repeated aliases. Separate low battery, battery fault, AC
fault, tamper, supervision and open-zone indications. Keep unrecognized codes
as unclassified alerts. The expiry uses the existing poll interval plus one
minute. Its receipt remains in memory, separate from saved alarm state and
automation. [Panel exceptions evidence](../docs/validation/2026-12-04-panel-exceptions.md)

The latest remote inspection date shares the same on-demand administrator
action on both surfaces. A separate local receipt expires at five minutes.
The calendar date and receipt have different meanings. The date read makes no
automatic report request. An explicit download uses the same panel route from
the sidebar and native installation card. Eligibility requires a date later
than the three-calendar-month cutoff and no later than today. The receipt is
replaced on each date read. Before and after the paced report request, verify
the exact receipt, current HA administrator and entry, owner grant and
provider session. A verification challenge directs the administrator to the
official app. An absent or invalid document is a download error. Report bytes
are available only in the authenticated no-store attachment response.
[Remote inspection evidence](../docs/validation/2026-12-03-last-remote-revision.md)

Calendar events require confirmed appointment date, time window, duration, type and status. An available slot does not imply a booking. Keep `technicianUrl` and addresses private. The official client documents distinct slot and visit operations. [Appointments](https://customers.verisure.es/3.9.0/static/js/5608.f8c912da.chunk.js) · [Availability](https://customers.verisure.es/3.9.0/static/js/9601.fff87577.chunk.js)

The existing field-visit actions accept an optional observed `expected_revision`.
The list offers `revision` only for a unique readable non-suspended resource.
Compare it with the already-required fresh visit list before capacity, a no-op
or a mutation; a conflict adds no provider lookup or automatic retry. This is
an optimistic local observation, not an atomic server version or permission.
Legacy callers remain supported. Field and DIY scheduling use distinct route
targets and documents. ASCII slot/date validation, exact spelling, unknown
metadata and missing/null distinctions are covered by the complete critical
coverage gate. See the [contract and regression report](../docs/validation/2026-12-03-maintenance-and-battery-contracts.md).

Native Reconfigure and the panel now share a private field-visit workflow:
explicit read, local choice, offers, review, one accepted mutation and independent
readback. Each failed packet owns its ordinary OTP; write replay refreshes the
visit and offer first. Nested read proof requires separate current-read and
original-save password inputs in one uninterrupted continuation. Accepted writes
never replay because confirmation needs SMS or fails. Native proof ends in
official-app intervention. Automation never sends SMS and preserves a known
appointment mutation ACK when confirmation requires intervention. Bounded
identity leases, per-entry serialization, competing-form cleanup, scope loss
and original five-minute expiry are exercised synthetically. This is source
acceptance, not household booking acceptance. [Private visit report](../docs/validation/2026-12-03-private-maintenance-visits.md)

The two surfaces also share private battery-task and shipment observations.
Service 66 and current owner/entry/session admission are required. Fixed overview
queries omit instructions, media, contacts and addresses. Unique integer-state
1/2/3 resources must be freshly resolved before each tracking request, including
SMS replay. Basic tracking verifies returned identity; history is bound to the
exact fresh source/request. Nested source proof discards inputs and requires two
separately acknowledged private codes in one continuation. Explicit semantic
state/availability metadata prevents JavaScript numeric normalization from
granting tracking to unknown float states. All nine states, unknown/empty data,
foreign/duplicate identity, actual HA REST, lifecycle and the exact compiled
panel have synthetic coverage. This is not non-empty household or physical DIY
acceptance. [Private battery report](../docs/validation/2026-12-03-private-battery-observations.md)

A DIY workflow progresses from eligible to prepared, active and confirmed complete or requiring intervention. Measure closing behavior, attempt limits and panel protection on failure, cancellation, connection loss and restart. Acceptance, receipt, rejection, resend and contingency remain distinct steps. Time passing supplies insufficient proof of restoration.

The My Verisure panel and installation card share a private completed-visit
history for the current service-95 owner and HA administrator. An explicit read
uses one paced request for the reported visit number, date, work description
and technician. A bounded, uncached HTTP response keeps details out of the
management catalog, entity state and automation responses. Empty, incomplete,
unavailable and changed scope have distinct behavior. The existing automation
continues to return only date and call type.
[Private history evidence](../docs/validation/2026-12-04-private-maintenance-history.md)

Public source shows the official tutorial invokes `DIYInit` on mount. HA must
require a separate explicit eligible intent instead. `deviceOK`, successful
check and pending validation do not establish restored protection. These
physical steps remain unavailable until restoration and recovery are verified.

## 7. User-facing configuration

Current reads and writes require enabled management and relevant entitlement.
The compatible installation and contact cards have a read button and compatible
contacts have a read-only opening diagnostic. The panel and the opt-in read
action use the same permission and transport. Future guided replacement is
opt-in and interactive. Keep shipping details private and administrative actions
separate from sensor automations.

## 8. Clean Architecture design

`management.py` validates thresholds and operation eligibility. `maintenance.py`
defines legacy appointment intent and observed revisions. `protected_visits.py`
owns immutable private snapshots, fixed constructors and scope authority;
`visit_dialogue.py` owns phase/proof/reconciliation transitions. A private semantic
port uses the existing paced management client. `visits_config_flow.py` and the
panel share that application boundary. `contact_states.py` projects known
inventory and interprets the bounded DSR response. The fixed paced management
query owns transport. The HA entry publishes a volatile, scope-bound result
through native entities and the panel catalog. `remote_revision.py` projects
a bounded provider calendar date and validates service grants and the previously
observed IBS scope. The native and panel observations share one entry-owned
receipt. The panel power policy binds accepted `xSStatus` observations to the
installation, provider session, service grant and the existing publication
generation. Other system health, environment and guided replacement still need
their own validated semantic ports.

## 9. UI/UX and content contract

Show “Forecast”, “Indoor measurement unavailable”, “Available slot”, “Visit confirmed”, “Replacement in progress” or “Protection status requires confirmation” as appropriate. Show device identity, units and age. During a future replacement, explain which step needs the user and how to verify completion.

## 10. Failure, recovery and cleanup

Clear the current magnetic contact projection on expiry, failure, scope loss
or reload. Power expires against its own receipt. A new accepted poll without
a usable value shows unknown, while command confirmation leaves the original
receipt time intact. Preserve timestamps where the observation is still valid. Reconcile a
possible appointment change after timeout. On restart during DIY, read the current
authorized panel state and surface unfinished work. Avoid restarting or extending
physical steps automatically. Clean incomplete local downloads.

## 11. Security, permissions and privacy

Resolve account, installation and resource under the current owner session. Keep addresses, technician links, photos and signed URLs out of events, diagnostics and Recorder. Treat protection changes as explicit operations. Report and follow the official support path when restoration cannot be confirmed.

## 12. Observability and operations

Read visit and radio-backed health data on demand under shared admission. Track freshness, case progress, deadlines and sanitized completion codes. Flag missed deadlines for human verification. Bound report and tutorial downloads before presentation.

## 13. Compatibility, migration, rollout and rollback

Validate Comfort types and supported panels independently. Ship read-only observations before management. Preserve identity, existing events and provider cases during HA reload or rollback. Retain the official procedure for unsupported replacement stages.

## 14. Testing strategy and numeric budget

Current tests include thresholds, slot validation, appointment confirmation and shipment reference validation. The planned 28-case matrix covers seven risk families and includes missing or stale units, forecast-only, alerts without levels, unsupported or suspended visits, time-zone slots, privacy, ambiguous writes and DIY restart/protection restoration. The household currently verifies forecast-only Comfort responses. Use synthetic environmental, battery-replacement and appointment cases until eligible resources exist.

## 15. Documentation and discoverability

Document supported Comfort sources, visit permissions, valid shipment states and what requires the official process. [Management guide](../docs/user-guide/installation-management.md) · [Capability catalog](CATALOG.md)

## 16. Acceptance scenarios

| Requirement | Given / When / Then |
|---|---|
| HEALTH-1 | One authorized read updates the panel and eligible device cards. An omitted or duplicate contact stays unknown. Failed, stale or revoked observations lose their current value |
| HEALTH-1, HEALTH-3 (panel exceptions) | A regular poll returns the alert list. An eligible administrator can open it in either HA surface without another Verisure request. A missing, malformed or expired list cannot render the clear message |
| HEALTH-2 | Forecast-only data produces no indoor sensor observation |
| HEALTH-3 | A low-battery hint never establishes a battery percentage or clears tamper |
| HEALTH-4 | Opening HA sends no DIY initialization or protection change |
| HEALTH-5 | A battery notice produces no order, support escalation or delivery address disclosure |
| HEALTH-6 | A slot search creates no calendar booking. A confirmed change survives readback |
| HEALTH-7 | Restart during replacement shows the reconciled state without starting another process |

## 17. Requirements traceability

| Requirements | Ownership and evidence |
|---|---|
| HEALTH-2, HEALTH-5–6 | Management client, typed thresholds and appointment intent. See `test_management_client.py`, `test_management_services.py` and the household receipt |
| HEALTH-1 (magnetic state) | `contact_states.py`, `contact_results.py`, `contact_entities.py`, and the panel. Pure policy, native HA, browser and coverage evidence in the magnetic contact report |
| HEALTH-1 (panel power) | `panel_power.py`, the existing alarm status client and coordinator, the administrator catalog and native installation link. Reported state, distinct alarm-command ordering, cached/restart behavior, partial provider errors and exact request count have synthetic evidence |
| HEALTH-1, HEALTH-3 (panel exceptions) | `panel_exceptions.py`, the existing alarm status client and coordinator, the private HA response and native link. The application policy, private endpoint and native link require complete line and branch coverage |
| HEALTH-1, HEALTH-6 (remote inspection) | `remote_revision.py`, `remote_revision_results.py`, `remote_revision_download.py` and the native and panel surfaces. Official date/PDF contracts, exact wire packets, receipt scope and synthetic acceptance in the remote inspection evidence |
| HEALTH-1 (other diagnostics), HEALTH-3–4, HEALTH-7 | Proposed health and replacement policies, tested against the §14 and §16 cases as contracts are collected |

## 18. Implementation or maintenance sequence

Verify Home Status on an entitled installation with eligible hardware and
measure an equivalent read in both apps. Verify an eligible Comfort device with
read-only observation when available, followed by an authorized reversible
setting. Confirm further diagnostic fields independently. Exercise non-empty
visit and shipment workflows when eligible cases exist. Establish DIY
protection restoration before implementation of its interactive steps.

## 19. Definition of Done

- [ ] Every health and environmental entity has a confirmed source, units and age semantics.
- [ ] Appointment and shipment acceptance records cover supported states.
- [ ] Guided replacement verifies protection through success, cancellation, timeout and reload.
- [ ] Tests, authorization, privacy, lifecycle and rollback are reviewed.

## 20. References and decisions

[Household evidence](../docs/validation/2026-12-01-installation-management-ha.md) · [Screen audit](../docs/technical/2026-11-24-configuration-screen-audit.md) · [Official device maintenance guidance](https://www.verisure.es/cliente/dispositivos) · [Shared management foundation](app-management-foundation.md) · [Provider schedules](provider-routines-and-schedules.md)
