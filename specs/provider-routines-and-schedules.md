# Provider routines, reminders and schedules

- Status: Draft
- Date: 2026-11-24
- Catalog capability ID: provider-routines-and-schedules
- Delivery: Shared four-family observations, native read/preference controls, reviewed activation of configured Day/Night Smart Routines, creation, deletion, activation and definition edits of eligible FAST/FSW weekly programs, administrator Conéctame controls and private long-term connection schedule reads implemented in source. Household adoption remains open
- Last verified: 2026-12-03, synthetic scope, freshness, consent and conflict checks; household legacy preference read and same-value no-op remain dated 2026-12-01
- Owners: My Verisure maintainers
- Scope: Provider routines, reminders, calendar, vacation periods and hardware schedules
- Required review gates: behavior, architecture, testing, documentation, security/operations
- Open decisions blocking readiness: Effective time zone and DST rules, per-card Smart Routine changes, live confirmation by family, legal gates and hardware schedule scope

## 1. Executive summary

Expose provider-owned schedules and explicit changes in HA. Keep reminders and provider schedules distinct from HA automations. Confirm edits against the current remote definition.

## 2. Problem, current behavior and evidence

The branch lists Smart Routines, legacy routines, `protect_me` reminders and lock schedules by explicit source. `set_routine_notifications` reads legacy `notifOnlyKo`, writes the requested boolean as `notify` through `xSNotifyScheduler` and verifies it by reading again. In the household, the read returned false and applying that value returned `changed: false`. A changed-value write still needs live validation. [Household validation](../docs/validation/2026-12-01-installation-management-ha.md)

On supported FAST/FSW panels, `rename_reminder`, `set_reminder_active` and
`set_reminder_schedule` accept the selected Conéctame `reminder_ref`. Each
requires positive legal status, service 62 and a complete current definition.
Activation and schedule edits require the reviewed `reminder_state` digest. The official toggle supplies an
explicit active Boolean to `xSUpdateProtectMe` and preserves the name,
condition and schedule. HA confirms the complete resulting definition
before publishing a receipt.
[Activation evidence](../docs/validation/2026-12-03-conectame-activation.md)

Schedule edits use the same provider operation. The desired start and end are
calendar dates, the end may be indefinite, and a weekly mask identifies at least
one weekday from Monday through Sunday. The time represents a local minute.
A finite end must follow the start. HA preserves name, condition and activation.
[Schedule edit evidence](../docs/validation/2026-12-03-conectame-schedule-edit.md)

`create_reminder` takes a fresh, session-scoped `creation.expected` roster
digest from the Conéctame source. The official form offers total and partial
mode reminders, and perimeter when service 33 is present. The start must fall
on a selected weekday and cannot precede today's date in HA's configured time
zone. `xSAddProtectMe` acknowledges the request without a reminder ID. HA confirms
one new identity and the complete reviewed definition with a fresh roster read.
The provider reports the created reminder's activation state.
[Creation evidence](../docs/validation/2026-12-03-conectame-reminder-creation.md)

`delete_reminder` takes the selected row's current `deletion.reminder_ref` and
`deletion.expected`. Its review covers the displayed definition and every
reported override field. The owner confirms the selected target and HA checks
the review against a fresh consented roster before dispatching
`xSDeleteProtectMe`. HA confirms deletion when the next complete roster omits
the selected identity and retains every other prior identity.
[Deletion evidence](../docs/validation/2026-12-03-conectame-reminder-deletion.md)

`activate_smart_routine` supports a complete reviewed Day/Night group with a
configured scheduler. The official wizard activates one group through
`xSUpdateStateSmartRoutine` and immediately refetches Smart Routines after an
acknowledgement. HA requires an explicit consent flag and service 60, binds the
review to the same group and installation, and verifies that the group's
definition still matches and the reported group state is active. A confirmed
already-active group takes one preflight read. Individual card actions use
different mutations.
[Smart Routine activation evidence](../docs/validation/2026-12-03-smart-routine-activation.md)

`set_program_active` supports existing FAST/FSW weekly partial-day,
partial-night and perimeter programs. It requires positive Scheduler consent,
service 60, a unique current row, weekly recurrence, pre-alert and an explicitly
clear override state. A new roster validates the reviewed digest and the
requested change. A successful write preserves the definition and confirms the
new activation with a subsequent roster read. Total-arm, disarm and partitioned
programs are read-only through this control.
[Weekly program activation evidence](../docs/validation/2026-12-03-legacy-program-activation.md)

`edit_program` uses that same review for a new name, local minute, validity
dates and Monday-first weekday mask. It preserves current activation, action,
weekly recurrence and pre-alert. A finite end follows the start. HA does not
interpret the local time as an instant or calculate the next run. The same
confirmed definition is required even if saving the current values.
[Weekly program edit evidence](../docs/validation/2026-12-03-legacy-program-edit.md)

`create_program` and `delete_program` require a reviewed consented roster
with complete, unique provider identities. Creation offers only eligible
partial or perimeter modes listed by service 60, and confirms one added
definition and its provider-set activation. Deletion also binds the reviewed
program state and confirms only the selected identity is absent afterward.
Both operations retain the other identities. The panel and installation link
offer the same explicit confirmation, with separate automation grants.
[Weekly program membership evidence](../docs/validation/2026-12-03-legacy-program-membership.md)

The private long-term connection read requires active visible service 505 in
addition to administrator, current owner and installation scope. It projects
one period or an explicit absence from `xSLongTermSchedule`. Dates and times
remain provider civil values. A configured period does not imply a verified
current alarm state. Provider conditions and alarm behavior are open gates
for mutations.
[Long-term connection evidence](../docs/validation/2026-12-03-long-term-schedule-read.md)

The official `ProtectMe` query also reports `onFly`, `cancel`, `postpone` and `postponeTime`; its name-edit mutation does not carry those fields. Eligible name edits now require all three flags explicitly false and a reported null postponement time. Missing/active override state is readable but not editable through this bounded form; preservation of those variants remains unverified. Duplicate provider identities have no edit reference. An eligible list row includes `reminder_state`, a digest of its complete supported definition scoped to the installation. Supplying it as `expected` compares against a new read before either mutation or a same-name no-op. A successful response includes the resulting digest. The notification setter likewise accepts an optional exact boolean `expected` before mutation or no-op. Existing explicit callers without a baseline remain supported. [Contract regression evidence](../docs/validation/2026-12-02-routine-contract-guards.md)

The source candidate presents four independently dated family reads, observed consent, a separate notification preference and the last verified reminder change. It discovers native read buttons and a nullable preference switch on the existing installation device from cached positive entitlements. The device link opens the same administrator panel and eligible reminder controls. Definitions stay in the administrator catalog, outside HA entity states, recorder and browser storage. The state model, HA expiry wrapper and native controls are complete executable line/branch coverage gates. [Surface acceptance evidence](../docs/validation/2026-12-02-routine-surfaces.md)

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

HA reads one chosen family per request. Supported edits verify the applicable schedule contract and require conflict detection and independent readback.

Each explicit read publishes a bounded five-minute observation. An unknown value, false flag, empty list and missing list differ. Local refresh, expiry and native discovery issue no provider query. Changing the preference updates its own receipt. A reminder edit invalidates the displayed reminder collection and publishes a separate verified-change receipt. Another row edit requires another explicit read. A scope/session/permission change clears the observations. Unload cancels owned notifications and expiry. Restart starts without cached definitions.

## 6. Functional behavior and state model

| Resource | Contract and constraints |
|---|---|
| Lists | `xSScheduler`, `Scheduler` and `xSSmartRoutines`. A summary may contain only an ID and active flag |
| Program changes | `AddScheduler` and `EditProgram` use the weekly definition, fixed recurrence and pre-alert, and a reference-based status fallback. Editing preserves action and activation; creation reads provider-set activation. `DelProgram` supplies both the schedule identity and action and confirms removal with a roster read |
| Reminders | `AddReminder`, `EditReminder`, `DelReminder` and `ProtectMe`. Preserve the observed “mode is different” condition |
| Activation | Conéctame uses `xSUpdateProtectMe` with a desired Boolean. The Smart Routine wizard uses `xSUpdateStateSmartRoutine` to activate a reviewed Day/Night group and refetches its state |
| Conéctame schedule edit | `xSUpdateProtectMe` receives day-month-year dates, local `HH:MM` and the Monday-first weekday mask. An indefinite end omits `endDate`. Readback accepts the chosen minute with or without explicit zero seconds |
| Conéctame creation | `xSAddProtectMe` creates a weekly reminder with pre-alert disabled. A new complete definition and one unambiguous addition to the prior roster are required to report success |
| Conéctame deletion | `xSDeleteProtectMe` receives the reviewed schedule identity. The next complete consented roster must omit only the selected prior identity |
| Legacy notification preference | `notifOnlyKo` is read from `xSScheduler` and `SetSchedulerNotification` writes through `xSNotifyScheduler` |
| Vacation and long periods | One private `xSLongTermSchedule` read projects a single period and known alarm modes. Contact data belongs to the protected plan. Add, update and delete have separate evidence and confirmation gates |
| Lock and sensor schedules | `DoorlockScheduler`, `AddDoorlockScheduler`, `UpdateDoorlockScheduler`, `DelDoorlockProgram` and `DeviceScheduler`. Require verified hardware capabilities |
| Pet mode | `xSGetPetMode`, `xSCreatePetMode` and `xSUpdatePetMode`. Verify whether the effect is scheduling or protection configuration |

Official forms expose names, time, individual weekdays, weekday/weekend/all-day shortcuts, start and end dates and optional indefinite validity. Distinguish validity from activation. A suggestion card supplies no active schedule. Preserve type-specific fields and dates across edits. Map pet-mode protection effects to [sensor settings](installation-and-device-settings.md) when applicable.

## 7. User-facing configuration

The administrator panel and installation-device read buttons offer only
positively entitled families. The native configuration switch and panel
preference actions share a current Boolean baseline. The installation-device
Conéctame link opens the same creation, name, activation, schedule and deletion forms.
Creation requires a current eligible roster. Existing reminder edits require
a current eligible row. Each form binds the reviewed digest and requires explicit
confirmation.

The installation-device **Review Smart Routines** link opens the Smart Routines
section. An eligible inactive group presents its member schedules, mode
conditions and explicit confirmation in the same scope as the panel.

The installation-device **Manage weekly programs** link opens Panel routines.
Each eligible row shows its action, validity, time, weekdays, pre-alert and the
confirmation for enabling or disabling that program. **Edit program** preloads
its currently reviewed name, local time, weekdays and validity and confirms
the complete submitted definition. A new list is required to review a
subsequent change.
**New weekly program** previews the entitled modes, schedule and possible
immediate activation. **Delete program** names the selected row and states
that removal is permanent. Both bind confirmation to the current roster.

**Open long-term connection schedule** on the installation device links to
the panel's private schedule section. The administrator selects **Read schedule**
after opening either surface. Neither opening the view nor the normal
catalog refresh reads the schedule. The panel keeps the result for at most
five minutes and offers an explicit hide control.

## 8. Clean Architecture design

`management.py` and `management_client.py` own current eligibility and fixed provider access. `reminders.py`, `smart_routine_activation.py`, `legacy_program_activation.py` and `legacy_program_membership.py` handle intent validation, canonical reviewed definitions and result confirmation. `routine_settings_state.py` owns bounded volatile observations, intent identity, receipts and monotonic expiry. `routine_settings_results.py` adapts its single timer and listeners to HA. `routine_management_entities.py` reuses service handlers and original caller context. `frontend/routines.js` validates presentation, baselines and results for the Lit/ha-ui renderer. Future recurrence and time-zone policy belong to the application layer.

## 9. UI/UX and content contract

Identify where a program executes, whether it is enabled and its next occurrence when determinable. Show “Time zone unverified” or “Review provider terms” where appropriate. Preview exact schedule and target before deletion or activation changes.

## 10. Failure, recovery and cleanup

After an ambiguous create or toggle, read current definitions before offering another operation. Preserve separately dated history without presenting it as current. A failed edit is not retried. Fresh pre-write comparisons detect edits since the displayed baseline; the official mutation has no verified atomic version precondition, so a change between that read and the write remains a limitation. Post-write reads verify the result. A restart discards observations and leaves provider schedules unchanged. Drain owned operations and cancel local timers on unload.

## 11. Security, permissions and privacy

Require active provider permission and HA administrative context. Keep calendar projections to consented fields and omit vacation contacts. A legal prompt prevents activation until the owner completes the official step. Apply shared operation and retention rules.

The long-term schedule is delivered only by authenticated, uncacheable
administrator HTTP. Recent installation authority and the owner session are
checked before dispatch and before delivery. The catalog contains an opaque
resource scope. Schedule dates are excluded from entity state, recorder,
automation outputs and logs. Calendar export and availability of an explicit
automation consent grant are open.

Automation writes require the exact action opt-in in addition to provider authority. A recognized verification challenge ends as intervention required without sending SMS or retrying. Routine-specific interactive SMS transport is unverified; panel/native guidance leads to the official app. Existing key/Wi-Fi private flows do not authorize a routine challenge. A reminder condition or displayed arm-mode description never dispatches an alarm command.

## 12. Observability and operations

Read explicit families on demand and coalesce supported refreshes. A changed
ordinary reminder uses one preflight, one update and one confirming read.
A creation or deletion uses one preflight, one write and one confirming read.
Smart group activation uses the same three-request budget for an acknowledged write.
Weekly program operations use three requests on immediate acknowledgement.
Creation, activation and definition edits add only the bounded status checks
required by a configuration reference.
A validated no-op uses one read. Record sanitized duration, result and local
reason. An explicit long-term read takes one schedule-only provider request.
The official page co-queries its plan and schedule in one request. Actual
HA/app elapsed-time comparison remains pending.

## 13. Compatibility, migration, rollout and rollback

Roll out reads before edits by panel and schedule family. Preserve remotely configured programs and existing HA automations. Rollback removes local support while provider schedules remain authoritative.

## 14. Testing strategy and numeric budget

Current tests cover adapter-to-model projections, independent freshness, consent, nullable flags, displayed baselines, duplicate and concurrent calls, cancellation, session and role revocation, unload and recovery, two HA entries, native registry overrides, automation opt-in and intervention, and compiled synthetic forms. The full pinned suite passes 5,477 cases. The Smart Routine activation, legacy program, reminder and private long-term schedule policies, routine observation policy and management query builder and client cover every executable line and branch. The frontend passes 255 Node tests with complete line, branch and function coverage in the measured modules. Remaining recurrence, DST and live provider writes have their own acceptance gates.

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
| SCHED-6 read | An entitled owner explicitly reads one vacation period. HA displays validated civil dates and modes only on the private panel, and removes the result on scope loss |
| SCHED-7 | Pending legal terms prevent activation and a reminder emits no arm command |
| SCHED-8 | A preference change preserves existing program schedules and HA filters |
| SCHED-9 | An eligible ordinary reminder accepts a reviewed calendar and weekday change and reports success only after matching the complete provider definition |
| SCHED-10 | An eligible owner confirms a new reminder. An acknowledged creation is verified only when one new identity carries the reviewed definition and previous identities remain present |
| SCHED-11 | An eligible owner reviews and confirms one reminder's deletion. A stale definition stops before write. A complete later roster shows only the selected prior identity absent |
| SCHED-12 | An eligible owner reviews a configured Day/Night group. HA verifies that its definition stayed the same and that the group became active. An ambiguous acknowledgement is never replayed |
| SCHED-13 | An eligible owner reviews one FAST/FSW weekly partial or perimeter program. HA verifies its exact activation without changing the schedule, and ends any uncertain result without repeating the write |
| SCHED-14 | An eligible owner edits the name and timing of a reviewed weekly program. HA preserves its action and activation, confirms the resulting definition and retains the existing digest on a same-value edit |
| SCHED-15 | An eligible owner confirms a new weekly program in a mode available to the installation. HA verifies exactly one new definition and its provider-set activation |
| SCHED-16 | An eligible owner confirms removal of one reviewed weekly program. HA verifies that only its identity disappeared and retains every other prior identity |

## 17. Requirements traceability

| Requirements | Ownership and evidence |
|---|---|
| SCHED-1, SCHED-4, SCHED-8 | Adapter/reminder policy, shared routine state, HA dispatch/native controls and frontend policy tests; compiled synthetic UI receipt; older scoped household read/no-op receipt |
| SCHED-2, SCHED-3, SCHED-7 (bounded name/preference slice) | Fresh baseline/readback, serialized dispatch, intervention, expiry and consent regression cases; external read/write race and broader scheduling remain open |
| SCHED-2–3, SCHED-5–7 | Proposed recurrence, confirmation and permissions policies and the tests in §14 and §16 |
| SCHED-9 | Schedule input and provider variable policy, adapter call count and readback tests, HA receipt and frontend form tests |
| SCHED-10 | Roster identity and reminder creation policy, exact adapter transport, HA date and permission gates, scoped receipt and compiled form |
| SCHED-11 | Deletion review and receipt policies, adapter identity and readback checks, HA dispatch and compiled form |
| SCHED-12 | Smart group definition and receipt policies, fixed activation packet, HA and native discovery, compiled form and synthetic uncertain-outcome cases |
| SCHED-13 | Legacy program definition and mutation policies, authenticated adapter order and call budget, HA receipt/native discovery, compiled activation/restoration and synthetic uncertainty cases |
| SCHED-14 | Legacy program edit policy and complete readback, shared HA receipt and editor, independent automation consent, compiled definition edit/restoration and no-op |
| SCHED-15, SCHED-16 | Legacy program membership policy, fixed creation and deletion packets, approved mode selection, scoped HA receipts and compiled synthetic creation/deletion |
| SCHED-6 read | Long-term schedule scope and projection, schedule-only GraphQL selection, authenticated admin response and native/panel acceptance |

## 18. Implementation or maintenance sequence

Review and adopt the shared observation/native/panel candidate, then confirm an authorized reversible reminder edit and changed preference value on an eligible installation. Compare equivalent official/HA operations before claiming a live timing improvement. Validate versions, time zone, DST and activation before complete schedule editing or calendars. Add vacation, hardware scheduling and pet mode after their scope and effect are understood.

## 19. Definition of Done

- [ ] Supported routine families have documented permission, time-zone, validity and confirmation behavior.
- [ ] CI covers duplicates, concurrent writes, cancellation, rollback and privacy.
- [ ] Available live reads and authorized reversible edits have dated receipts.
- [ ] The user guide states which options control provider schedules or HA presentation.

## 20. References and decisions

[Official scheduling guide](https://www.verisure.es/cliente/configuracion-sistema) · [Official legacy notification setting](https://customers.verisure.es/3.9.0/static/js/3315.bcff70c2.chunk.js) · [Alarm modes](alarm-modes-and-confirmation.md) · [Protected plans](protected-account-administration.md)
