# FAST and FSW weekly program activation

## Public official web source

The 3.9.0 Scheduler query includes the row identifier, activation, recurrence,
validity, pre-alert and override fields. The individual card dispatches the
type-specific edit mutation with the requested opposite activation and the
reviewed schedule values. For programs, `EditProgram` calls
`xSUpdateScheduler` with `active`, `idSch`, the action, the original
description, validity dates, local time and Monday-first weekday mask. Its
mutation document fixes weekly repetition and pre-alert to true. The official
serializer formats dates as `DD-MM-YYYY` and omits the end date for indefinite
validity. The program configuration hook has
`xSGetSchedulerConfigurationStatus` for reference-based confirmation.
[Official main](https://customers.verisure.es/3.9.0/static/js/main.92db4f09.js)
· [Official routines chunk](https://customers.verisure.es/3.9.0/static/js/1243.845e08be.chunk.js)

The main asset SHA-256 is
`08415ec41c6341df5a713a181153dadbf0cda380d3ba50e23f00a30722063b23`.
The routines chunk SHA-256 is
`7d18123ea2282b3e54d95a89a79f15426ce2da9647f7f9f67335cb636be004f9`.

## Synthetic source and surface acceptance

- The owner and administrator scope requires active, visible service 60 and
  positive Scheduler legal consent. FAST and FSW rows are eligible for
  partial-day, partial-night and perimeter activation. Other program actions,
  active or unknown overrides, invalid schedules and duplicate identifiers
  remain readable. Raw provider identifiers stay in the adapter.
- The panel and installation-device link share the current reviewed row and
  activation form. Month, day, time, weekdays, pre-alert, requested state and
  scope are reviewable. The result requires the same program and definition
  with the requested activation, including when a reference was polled.
- Synthetic transport measured three provider requests for an immediately
  acknowledged change and one for a current no-op, after the initial displayed
  roster. A reference adds bounded status polls. The official direct card
  path issues an edit and a refetch; HA adds a preflight to catch conflicts.
  HA does not repeat the write or confirmation roster. Actual elapsed times
  and accepted provider status transitions remain unmeasured.
- The compiled Spanish panel opened at Panel routines using a synthetic
  installation-device link. The partial program showed its Wednesday schedule
  and pre-alert. Submitting without confirmation made no request. One confirmed
  activation and one confirmed restoration each produced a single service
  dispatch. The total-arm program remained read-only.
- Tests cover malformed, expired or changed reviews, incomplete definitions,
  lost consent, same-request concurrency, missing confirmation, timeout,
  mismatched readback and independent automation consent. A verification
  challenge requires intervention. A challenged status check or readback after
  acknowledgement retains acceptance for recovery without replay.
- The pinned HA Core 2026.11.2 suite passed 5,335 cases. The new activation
  policy, management query builder and client, routine state and native
  controls covered every executable line and branch. All 244 frontend tests
  passed at complete coverage in the measured modules. A 262-file candidate
  archive matched the staged runtime byte for byte. An isolated replacement
  and restoration recovered all 188 files of the prior candidate and preserved
  synthetic HA configuration.

## Household status

This delivery has public-source and synthetic evidence. It has no household
deployment, changed-value provider receipt or live timing measurement. The
published mutation has no verified atomic version precondition. Total-arm,
disarm and partitioned-panel program changes have separate acceptance gates.
