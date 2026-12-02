# Smart lock status, actions and settings

- Status: Draft
- Date: 2026-11-24
- Catalog capability ID: smart-lock-management
- Delivery: Research only for physical lock operations. The management branch can list eligible lock schedules
- Last verified: 2026-12-02, household hardware provenance; Smartlock/Danalock contracts remain based on the 2026-11-24 audit
- Owners: My Verisure maintainers
- Scope: Door lock state, explicit actuation, settings, auto-lock, calibration and schedules
- Required review gates: behavior, architecture, testing, documentation, security/operations
- Open decisions blocking readiness: Exact hardware and entitlement, distinct actions, state freshness, physical confirmation and calibration process

## 1. Executive summary

Expose a lock entity only for identified, entitled hardware with confirmed semantics. Treat lock, unlock, unlatch/open, calibration and scheduled automation as independent intents.

## 2. Problem, current behavior and evidence

The official client declares Smartlock and Danalock discovery, state, mode changes, configuration, auto-lock and calibration. The app describes remote opening and closing and lock-specific permissions. The audit established static contracts. It did not verify physical actions. The branch lists eligible door lock programs through the routines adapter. It has no HA lock entity or lock actuation implementation. [App capability audit](../docs/technical/2026-11-24-app-capability-audit.md) · [Provider routines](provider-routines-and-schedules.md)

The household hardware check identified a Nuki Smart Lock Ultra, model 161, exposed through Matter. The owner confirmed this is the previously reported lock and belongs to another HA integration. It provides no target for validating Verisure Smartlock/Danalock. An eligible provider resource, permissions and authoritative state read remain unverified. Physical actuation needs its own authorized test and restoration conditions. [Hardware readiness](../docs/validation/2026-12-02-connected-hardware-readiness.md)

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
| State | `xSGetLockCurrentMode`. Verify `lockStatus`, device and timestamp semantics for the exact family |
| Actuation | `xSChangeSmartlockMode` and status variants. A `lock:Boolean` input leaves the separate open capability unproven |
| Configuration | Smartlock and Danalock get/edit operations and status variants |
| Auto-lock | Configuration and `xSEditSmartlockAutolockStatus`. Confirm supported settings and readback |
| Calibration | `xSCalibrateSmartlock` and status. Use an authorized guided procedure |
| Schedules | DoorlockScheduler, scoped to hardware and [provider routines](provider-routines-and-schedules.md) |

Keep operation status idle, submitting, pending, confirmed, ambiguous or failed separate from physical state. A late read cannot override a newer verified result. An unsupported open action must be absent.

## 7. User-facing configuration

Proposed lock support is opt-in after model verification. Present only supported HA lock features and configuration controls. Authorize manual and automated writes separately. Keep calibration in the official flow pending review.

## 8. Clean Architecture design

Propose `LockObservation`, `LockCommand` and `LockSettings` with a semantic repository. Keep provider enums and request documents in Smartlock/Danalock adapters. HA and CLI consume the same verified intent boundaries. Share installation ordering with alarm commands.

## 9. UI/UX and content contract

Show “Locked”, “Unlocked”, “State unknown” and “Command sent. Result unconfirmed” with observation time. Explain physical presence requirements and keep alarm display separate. Identify the exact door and action before submission.

## 10. Failure, recovery and cleanup

A motor error, timeout or lost receipt keeps its uncertainty. Read before further actuation. Avoid automatic opposite commands or calibration. Cancel local follow-up and drain owned tasks on unload.

## 11. Security, permissions and privacy

Resolve lock permissions independently of alarm and roster roles. A notification alone never authorizes actuation. Have the owner set allowed actions, occupied-door conditions and restoration for physical tests. Avoid exposing identifiers or credentials.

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
| LOCK-6 | An ordinary Night command sends no lock action |
| LOCK-7 | An entry cannot address another installation's lock |

## 17. Requirements traceability

| Requirements | Ownership and planned evidence |
|---|---|
| LOCK-1–3 | Lock discovery, typed observation and action capacity, with per-family fixtures and authorized state reads |
| LOCK-4–7 | Shared ordering, confirm/reconcile workflow and role/privacy policies, with §16 cases and separately authorized physical tests |

## 18. Implementation or maintenance sequence

Read and identify the available lock. Correlate state and timestamp with the official interface. Implement the supported read-only entity. Verify explicit commands and restoration separately, then add safe configuration and schedule integration.

## 19. Definition of Done

- [ ] Each advertised model and capability has evidence.
- [ ] Physical outcomes and permissions are verified separately from HTTP acknowledgement.
- [ ] Commands, cleanup, concurrency and rollback pass tests.
- [ ] Documentation names supported states and calibration, scheduling and automation limits.

## 20. References and decisions

[Official lock users and permissions](https://www.verisure.es/smart-lock/usuarios-permisos) · [Provider routines](provider-routines-and-schedules.md) · [Existing alarm mode mapping](alarm-modes-and-confirmation.md) · [Management foundation](app-management-foundation.md)
