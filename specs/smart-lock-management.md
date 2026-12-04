# Smart lock status, actions and settings

- Status: Draft
- Date: 2026-11-24
- Catalog capability ID: smart-lock-management
- Delivery: Private on-demand lock state and settings reads, eligible lock program listings, and reviewed door assistant and single-lock automatic locking settings. Physical and household acceptance remains open for compatible Verisure hardware.
- Last verified: 2026-12-04, official web read contract and synthetic HA acceptance. Household hardware provenance verified on 2026-12-02.
- Owners: My Verisure maintainers
- Scope: Door lock state, explicit actuation, settings, auto-lock, calibration and schedules
- Required review gates: behavior, architecture, testing, documentation, security/operations
- Open decisions blocking readiness: Exact hardware and entitlement, distinct actions, state freshness, physical confirmation and calibration process

## 1. Executive summary

Expose a lock entity only for identified, entitled hardware with confirmed semantics. Treat lock, unlock, unlatch/open, calibration and scheduled automation as independent intents.

## 2. Problem, current behavior and evidence

The official client declares Smartlock and Danalock discovery, state, mode changes, configuration, auto-lock and calibration. The app describes remote opening and closing and lock-specific permissions. The audit established static contracts. It did not verify physical actions. The branch lists eligible door lock programs through the routines adapter. It has no HA lock entity or lock actuation implementation. [App capability audit](../docs/technical/2026-11-24-app-capability-audit.md) · [Provider routines](provider-routines-and-schedules.md)

The household hardware check identified a Nuki Smart Lock Ultra, model 161, exposed through Matter. The owner confirmed this is the previously reported lock and belongs to another HA integration. It provides no target for validating Verisure Smartlock/Danalock. An eligible provider resource, permissions and authoritative state read remain unverified. Physical actuation needs its own authorized test and restoration conditions. [Hardware readiness](../docs/validation/2026-12-02-connected-hardware-readiness.md)

The public 3.9.0 web client discovers the devices of service 519, updates the roster from `xSDeviceList` rows of type `DR` and gates its current-mode query on service 52. The HA candidate reuses its installation's existing `xSDeviceList` snapshot and makes one new provider call per explicit read. A selected HA administrator, current Verisure owner scope, both service grants and a unique active `DR` slot with an enabled HA device are required. The panel and the native installation and lock-device cards open the same view. [Status contract and verification](../docs/validation/2026-12-04-smart-lock-status.md)

The service-519 settings route resolves one selected `DR` lock. The partitioned
Smartlock read returns the configuration directly. The FAST/FSW Danalock read
starts a query and polls its exact reference for the result. Both project the
reported door assistant setting and auto-lock enablement and delay. [Settings
contract and verification](../docs/validation/2026-12-04-smart-lock-settings.md)

## 3. Actors, surfaces and terminology

Door state, bolt state, motor state, alarm state and app access are different observations. Distinguish the lock owner and an authorized actor or service. Provider door-opening contacts have separate rights.

## 4. Goals, non-goals and fixed invariants

- LOCK-1. Discover supported hardware and entitlement. Scope identity to the installation and device.
- LOCK-2. Map only verified state enums and timestamps. Preserve unknown, stale and previous confirmed observations.
- LOCK-3. Expose lock, unlock and open only according to verified hardware and command semantics.
- LOCK-4. Send one explicit intent, confirm it and reconcile ambiguous results before another attempt.
- LOCK-5. Separate auto-lock, configuration, motor mode and calibration. Validate each physical procedure.
- LOCK-6. Keep alarm composition explicit and independently authorized. Preserve existing alarm mappings.
- LOCK-7. Validate actor, permission, device scope and generation. Keep private identifiers out of diagnostics.

## 5. Current versus intended journey

```mermaid
flowchart LR
    A[Discover eligible lock] --> B[Read authoritative state]
    B --> C[Confirm explicit action]
    C --> D[Await provider outcome]
    D --> E[Reconcile physical state]
```

Start with the model and read-only state. Add each actuation only when provider result and physical observation agree. Offer calibration through the official user workflow while its acceptance remains open.

## 6. Functional behavior and state model

| Function | Candidate contract and constraint |
|---|---|
| State | `xSGetLockCurrentMode` reads provider codes, device slots and the provider observation time. Codes 1 and 2 mean unlocked and locked. Unknown, blocked, busy, connection, battery and timeout remain distinct. Missing, ambiguous and unrelated replies never produce a lock state. Live identity and timing are pending by family |
| Actuation | `xSChangeSmartlockMode` and status variants. A `lock:Boolean` input leaves the separate open capability unproven |
| Configuration | The private selected-device read uses `xSGetSmartlockConfig` on partitioned panels and `xSGetDanalockConfig` followed by its status query on FAST/FSW. A result must identify the selected lock slot |
| Door assistant | The eligible partitioned selected-lock read prepares a five-minute private review. A confirmed change uses `xSEditSmartlockConfig` for one lock and independently checks the reported duration and unchanged observed auto-lock settings. FAST/FSW edits and household acceptance remain open |
| Auto-lock | The selected-device configuration supplies enablement and the reported timeout. When its auto-lock member is absent, a partitioned installation with exactly one identified lock can use the installation-wide `xSGetAutolockConfig` fallback for display. A reviewed `xSEditSmartlockAutolock` change requires an authoritative selected-lock baseline and a fresh roster with exactly one matching lock. It edits enablement or an official delay preset and preserves the other setting, hold-back duration and calibration. The installation-wide contract and synthetic behavior are verified. Compatible household hardware and multi-lock behavior remain open |
| Calibration | `xSCalibrateSmartlock` and status. Use an authorized guided procedure |
| Schedules | DoorlockScheduler, scoped to hardware and [provider routines](provider-routines-and-schedules.md) |

Keep operation status idle, submitting, pending, confirmed, ambiguous or failed separate from physical state. A late read cannot override a newer verified result. An unsupported open action must be absent.

## 7. User-facing configuration

The status and settings views require the installation-management opt-in. In
both views the installation and lock-device cards link to the same private
read as the panel. The settings section shows the admitted lock cards and
requires an explicit read for one lock. A HA lock entity requires confirmed
model and device behavior. Present only supported HA lock features and
configuration controls. Authorize manual and automated writes separately.
Keep calibration in the official flow pending review.

The partitioned door assistant editor uses the same selected lock on both
entry surfaces. The permitted durations are 0, 3, 5, 10 and 15 seconds.
The review binds the displayed baseline to the current HA and Verisure
sessions. A conflicting or expired review stops before any mutation.
After a submitted change, independent settings readback is required to
show a confirmed result. The automatic locking editor requires a single
registered lock on the partitioned installation. An explicit review shows and
saves either enablement or delay. The available delays are 30 seconds and 1,
5, 10, 15, 20 or 30 minutes. A fresh roster must match the selected lock
before dispatch and after readback. [Door assistant evidence](../docs/validation/2026-12-04-lock-door-assistant.md) · [Automatic locking evidence](../docs/validation/2026-12-04-lock-autolock.md)

## 8. Clean Architecture design

`SmartLockStatusScope` binds the status repository to the current session, installation and enabled lock roster. The adapter owns the fixed query and shares the installation lock and transport pacing. Additional commands and settings require their own semantic ports and confirmation flow.

`SmartLockSettingsScope` binds the settings repository to service 519 and
the current registered targets. The separate private endpoint accepts an
opaque target on a current authenticated administrator session. It checks
authority before transmission, around each provider packet and before
publishing. Settings expire in the frontend after five minutes. The
application policy and both native and HTTP entry points require complete
line and branch coverage.

## 9. UI/UX and content contract

The private view shows the last reported lock state and observation time when supplied. Physical door position is a separate observation. Any future command review must identify the exact lock and action before submission and distinguish ambiguous outcomes.

## 10. Failure, recovery and cleanup

A motor error, timeout or lost receipt keeps its uncertainty. Read before further actuation. Avoid automatic opposite commands or calibration. Cancel local follow-up and drain owned tasks on unload.

## 11. Security, permissions and privacy

Resolve the exact lock and status grants independently of alarm and roster roles. The authenticated status response uses `Cache-Control: no-store`. State and observation time stay out of the management WebSocket, entity state and diagnostics. The panel clears the display on navigation, grant loss, an unsuccessful refresh or five-minute expiry. A notification alone never authorizes actuation. Have the owner set allowed actions, occupied-door conditions and restoration for physical tests.

## 12. Observability and operations

Use on-demand reads or a confirmed lock-specific push hint. Share admission and bound confirmation polls. Record sanitized duration, result and freshness. Avoid repeated motor operations and account-wide reconciliation for unrelated notifications.

## 13. Compatibility, migration, rollout and rollback

Start with authorized reads on one family. Add manual actions and settings after controlled verification. Maintain existing alarm targets, FCM and provider auto-lock settings through removal, rollback and reload.

## 14. Testing strategy and numeric budget

Plan 28 cases over seven risk families covering unknown state, unsupported open, lost response, missing roles, duplicate actions, alarm/lock concurrency, entry isolation and restart. Use fake transport in CI. Run physical acceptance separately against permitted hardware.

## 15. Documentation and discoverability

Document supported models and capabilities, state freshness, readback, automation permissions and calibration limits. [Capability catalog](CATALOG.md)

## 16. Acceptance scenarios

| Requirement | Given / When / Then |
|---|---|
| LOCK-1 | An installation without an eligible lock gets no lock entity |
| LOCK-2 | A new provider code projects unknown |
| LOCK-3 | A verified boolean lock contract alone exposes no open action |
| LOCK-4 | A lost unlock response causes a read and no repeated actuation |
| LOCK-5 | Startup performs no calibration or motor work |
| LOCK-5, LOCK-7 | An authorized administrator reads settings for one lock. A foreign slot or grant revocation discards the result. An absent auto-lock value triggers the aggregate fallback only for one unambiguous partitioned lock |
| LOCK-4–5, LOCK-7 | One reviewed automatic locking setting sends at most one installation-wide mutation. A missing, replaced or extra lock stops dispatch, and a conflicting roster or setting after dispatch keeps the result unconfirmed |
| LOCK-6 | An ordinary Night command sends no lock action |
| LOCK-7 | An entry cannot address another installation's lock |

## 17. Requirements traceability

| Requirements | Ownership and planned evidence |
|---|---|
| LOCK-1–3 | Lock discovery, typed observation and action capacity, with per-family fixtures and authorized state reads |
| LOCK-4–7 | Shared ordering, confirm/reconcile workflow and role/privacy policies, with §16 cases and separately authorized physical tests |
| LOCK-5, LOCK-7 (settings read) | `smart_lock_settings.py`, the paced management adapter, private endpoint and native links. Wire, expiry and changed-authority evidence use an invented Verisure lock |

## 18. Implementation or maintenance sequence

Read and identify the available lock. Correlate state and timestamp with the official interface. Implement the supported read-only entity. Verify explicit commands and restoration separately, then add safe configuration and schedule integration.

## 19. Definition of Done

- [ ] Each advertised model and capability has evidence.
- [ ] Physical outcomes and permissions are verified separately from HTTP acknowledgement.
- [ ] Commands, cleanup, concurrency and rollback pass tests.
- [ ] Documentation names supported states and calibration, scheduling and automation limits.

## 20. References and decisions

[Official lock users and permissions](https://www.verisure.es/smart-lock/usuarios-permisos) · [Provider routines](provider-routines-and-schedules.md) · [Existing alarm mode mapping](alarm-modes-and-confirmation.md) · [Management foundation](app-management-foundation.md)
