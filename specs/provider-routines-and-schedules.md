# Provider routines, reminders and schedules

- Status: Draft
- Date: 2026-11-24
- Catalog capability ID: provider-routines-and-schedules
- Delivery: Routine listings, legacy notification preference and supported reminder renames implemented; displayed-state conflict and ordinary-reminder policy hardening in the next source checkpoint
- Last verified: 2026-12-02, synthetic provider-contract regressions; household legacy preference read and same-value no-op remain dated 2026-12-01
- Owners: My Verisure maintainers
- Scope: Provider routines, reminders, calendar, vacation periods and hardware schedules
- Required review gates: behavior, architecture, testing, documentation, security/operations
- Open decisions blocking readiness: Effective time zone and DST rules, activation semantics, confirmation by family, legal gates and hardware schedule scope

## 1. Executive summary

Expose provider-owned schedules and explicit changes in HA. Keep reminders and provider schedules distinct from HA automations. Confirm edits against the current remote definition.

## 2. Problem, current behavior and evidence

The branch lists Smart Routines, legacy routines, `protect_me` reminders and lock schedules by explicit source. `set_routine_notifications` reads legacy `notifOnlyKo`, writes the requested boolean as `notify` through `xSNotifyScheduler` and verifies it by reading again. In the household, the read returned false and applying that value returned `changed: false`. A changed-value write still needs live validation. [Household validation](../docs/validation/2026-12-01-installation-management-ha.md)

On supported FAST/FSW panels, `rename_reminder` accepts `reminder_ref` for a Conéctame reminder. It requires positive legal status, service 62 and a complete current definition. Preserve its condition, enabled state, interval, time, weekdays and recurrence. Refuse ambiguous dates or a pre-alert or value the mutation cannot round-trip. This write has synthetic coverage. Creation, schedule changes and deletion remain open. [Management guide](../docs/user-guide/installation-management.md)

The official `ProtectMe` query also reports `onFly`, `cancel`, `postpone` and `postponeTime`; its name-edit mutation does not carry those fields. Eligible name edits now require all three flags explicitly false and a reported null postponement time. Missing/active override state is readable but not editable through this bounded form; preservation of those variants remains unverified. Duplicate provider identities have no edit reference. An eligible list row includes `reminder_state`, a digest of its complete supported definition scoped to the installation. Supplying it as `expected` compares against a new read before either mutation or a same-name no-op. A successful response includes the resulting digest. The notification setter likewise accepts an optional exact boolean `expected` before mutation or no-op. Existing explicit callers without a baseline remain supported. [Contract regression evidence](../docs/validation/2026-12-02-routine-contract-guards.md)

## 3. Actors, surfaces and terminology

A provider routine executes on Verisure. A reminder tests a condition and informs the user. An HA automation is local. Suggestions, an existing schedule, a current activation state, a pre-alert and a calendar projection are distinct.

## 4. Goals, non-goals and fixed invariants

- SCHED-1. Preserve type, action, mode, schedule, recurrence, pre-alert, validity and enabled state.
- SCHED-2. Treat state changes without a desired-state input as non-idempotent until verified. Serialize, read back and handle ambiguity without repeating the action.
- SCHED-3. Validate dates, time zone and DST. Detect concurrent changes to the definition.
- SCHED-4. Keep provider execution authoritative. Setup, migration and restart do not copy, activate or remove schedules.
- SCHED-5. Validate panel and hardware scope and supported modes. Exclude interior-total and door actuation from automatic household testing.
- SCHED-6. Keep vacation periods, vacation contacts and schedule calendars separate.
- SCHED-7. Confirm creation, edits and deletion. Keep legal acceptance explicit and reminders free of arm commands.
- SCHED-8. Treat the provider's failure-only preference independently of routine state, HA filters and subscriptions.

## 5. Current versus intended journey

```mermaid
flowchart LR
    A[Choose schedule family] --> B[Read current definition]
    B --> C[Present schedule or validate explicit edit]
    C --> D[Confirm provider result]
    D --> E[Read back and update HA]
```

Current HA reads one chosen family per request. Future editing needs a verified schedule contract, conflict detection and post-write reconciliation.

## 6. Functional behavior and state model

| Resource | Contract and constraints |
|---|---|
| Lists | `xSScheduler`, `Scheduler` and `xSSmartRoutines`. A summary may contain only an ID and active flag |
| Program changes | `AddScheduler`, `EditProgram` and `DelProgram`. Verify references, recurrence and readback |
| Reminders | `AddReminder`, `EditReminder`, `DelReminder` and `ProtectMe`. Preserve the observed “mode is different” condition |
| Activation | `UpdateAllSmartRoutines` uses `xSUpdateStateSmartRoutine` and takes a routine ID without an explicit desired state. Verify semantics before exposing toggles |
| Legacy notification preference | `notifOnlyKo` is read from `xSScheduler` and `SetSchedulerNotification` writes through `xSNotifyScheduler` |
| Vacation and long periods | `LongTermSchedule` and its add, update and delete variants. Contact data belongs to the protected plan |
| Lock and sensor schedules | `DoorlockScheduler`, `AddDoorlockScheduler`, `UpdateDoorlockScheduler`, `DelDoorlockProgram` and `DeviceScheduler`. Require verified hardware capabilities |
| Pet mode | `xSGetPetMode`, `xSCreatePetMode` and `xSUpdatePetMode`. Verify whether the effect is scheduling or protection configuration |

Official forms expose names, time, individual weekdays, weekday/weekend/all-day shortcuts, start and end dates and optional indefinite validity. Distinguish validity from activation. A suggestion card supplies no active schedule. Preserve type-specific fields and dates across edits. Map pet-mode protection effects to [sensor settings](installation-and-device-settings.md) when applicable.

## 7. User-facing configuration

Expose read-only schedules through on-demand actions; a calendar is a future option. Use separate forms for a routine, a reminder and vacation periods. Require permission, the exact resource and a confirmed action for each write.

## 8. Clean Architecture design

`management.py` and `management_client.py` own current eligibility and fixed provider access. `reminders.py` handles supported intent, canonical displayed-state digests and provider variables; it is a complete executable line/branch coverage gate. Future recurrence, time-zone and reconciliation policies belong to the application layer. Wrap provider scheduling in semantic ports and keep HA presentation independent of recurrence policy.

## 9. UI/UX and content contract

Identify where a program executes, whether it is enabled and its next occurrence when determinable. Show “Time zone unverified” or “Review provider terms” where appropriate. Preview exact schedule and target before deletion or activation changes.

## 10. Failure, recovery and cleanup

After an ambiguous create or toggle, read current definitions before offering another operation. Preserve confirmed stages. A restart can restore observations and resume reads without mutating provider schedules. Drain owned writes and pollers on unload.

## 11. Security, permissions and privacy

Require active provider permission and HA administrative context. Keep calendar projections to consented fields and omit vacation contacts. A legal prompt prevents activation until the owner completes the official step. Apply shared operation and retention rules.

## 12. Observability and operations

Read explicit families on demand and coalesce supported refreshes. Record sanitized duration, result and local reason. Avoid schedule reads on every calendar tick and writes used only to discover current state.

## 13. Compatibility, migration, rollout and rollback

Roll out reads before edits by panel and schedule family. Preserve remotely configured programs and existing HA automations. Rollback removes local support while provider schedules remain authoritative.

## 14. Testing strategy and numeric budget

Current tests cover list projections, notification no-op and write confirmation, and safe reminder names. Plan 32 distinct cases for remaining roles, scope, DST boundaries, validity, duplicate or concurrent toggles, ambiguous submissions, privacy and separation of reminders from commands.

## 15. Documentation and discoverability

Document each source selector, the provider failure-only preference and differences among routine, reminder and schedule families. [Management guide](../docs/user-guide/installation-management.md) · [Screen audit](../docs/technical/2026-11-24-configuration-screen-audit.md)

## 16. Acceptance scenarios

| Requirement | Given / When / Then |
|---|---|
| SCHED-1 | An indefinite schedule retains its activation state separately |
| SCHED-2 | A lost toggle response causes reconciliation without a repeated request |
| SCHED-3 | An ambiguous DST local time is resolved using verified provider rules |
| SCHED-4 | Restart restores observations without creating or changing remote schedules |
| SCHED-5 | CI simulates total with a fake repository and never contacts the household |
| SCHED-6 | A calendar request uses schedule-only data and omits vacation contacts |
| SCHED-7 | Pending legal terms prevent activation and a reminder emits no arm command |
| SCHED-8 | A preference change preserves existing program schedules and HA filters |

## 17. Requirements traceability

| Requirements | Ownership and evidence |
|---|---|
| SCHED-1, SCHED-4, SCHED-8 | Existing list, reminder and preference behavior in management tests and the scoped household receipt |
| SCHED-2–3, SCHED-5–7 | Proposed recurrence, confirmation and permissions policies and the tests in §14 and §16 |

## 18. Implementation or maintenance sequence

Confirm a supported reversible reminder edit and a changed preference value. Add complete routine definitions and read-only calendar projection. Validate versions, DST and confirmation before allowing scheduling writes. Add vacation, hardware scheduling and pet mode after their scope and effect are understood.

## 19. Definition of Done

- [ ] Supported routine families have documented permission, time-zone, validity and confirmation behavior.
- [ ] CI covers duplicates, concurrent writes, cancellation, rollback and privacy.
- [ ] Available live reads and authorized reversible edits have dated receipts.
- [ ] The user guide states which options control provider schedules or HA presentation.

## 20. References and decisions

[Official scheduling guide](https://www.verisure.es/cliente/configuracion-sistema) · [Official legacy notification setting](https://customers.verisure.es/3.9.0/static/js/3315.bcff70c2.chunk.js) · [Alarm modes](alarm-modes-and-confirmation.md) · [Protected plans](protected-account-administration.md)
