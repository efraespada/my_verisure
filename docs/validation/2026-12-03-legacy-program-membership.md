# FAST and FSW weekly program creation and deletion

## Public official web source

The 3.9.0 ordinary program form reads the legacy Scheduler action menu from
service 60's `attributes.attributes[].name`. It submits `AddScheduler` to
`xSAddScheduler` with the selected action, validity dates, local time, name
and Monday-first weekday mask. Weekly repetition and pre-alert are fixed to
true. The add request has no activation argument. The official editor uses
`xSGetSchedulerConfigurationStatus` for reference-based confirmation. The
ordinary delete form confirms separately and calls `xSDeleteScheduler`
with both the schedule ID and its action. The delete document returns an
acknowledgement without a configuration reference.
[Official web bundle](https://customers.verisure.es/3.9.0/static/js/main.92db4f09.js)

The main asset SHA-256 is
`08415ec41c6341df5a713a181153dadbf0cda380d3ba50e23f00a30722063b23`.

## Synthetic source and surface acceptance

- Both operations require an eligible FAST or FSW installation, the Verisure
  owner, HA administrator authority, active visible service 60 and positive
  Scheduler consent. Creation offers the supported partial-day, partial-night
  and perimeter actions only when listed by the installation. Deletion
  requires a complete reviewed program in one of those modes.
- The program roster binds every observed unique identity to the installation.
  HA retains identities of programs that it cannot edit for this check
  without exposing their provider identifiers. An incomplete or duplicate
  roster permits no membership change. A change to the roster, target
  definition, session or provider mode permissions invalidates the review.
- Creation uses the official date, time and weekday format. The start must
  be today or later on a selected weekday. A finite end follows the start.
  The provider determines activation, and HA verifies the complete new
  definition and observed activation. Exactly one new identity must appear
  with every prior identity still present. Deletion requires that only the
  reviewed identity disappear from the confirming roster.
- A changed roster uses one preflight, one write and one confirming read.
  Creation adds bounded status polls only when the provider supplies a
  configuration reference. An ambiguous acknowledgement or readback never
  triggers a replay. Recognized challenges require intervention, with an
  acceptance marker after confirmed receipt of the original request.
- The compiled Spanish panel opened from a synthetic installation-device
  link. It offered the entitled perimeter mode, required explicit
  confirmation and showed the activation reported by the fixture. The
  confirmed deletion removed only the newly added row, preserved the
  original rows and hid the superseded creation result. The total-arm
  program remained read-only.
- Automated creation and deletion have separate opt-ins. The synthetic tests
  cover the exact request variables, malformed or stale rosters, unsupported
  choices, consent, expiry, concurrency, strict receipts and intervention.
- The pinned HA Core 2026.11.2 suite passed 5,429 cases. The new policy,
  management query builder and client, routine state and HA observation
  wrapper covered every executable line and branch. All 250 frontend
  tests passed at complete coverage in the measured modules. The 263-file
  archive matched the staged runtime byte for byte. Isolated installation
  and rollback restored the 188 files from the prior candidate and preserved
  the synthetic HA configuration.

## Household status

This delivery has public-source and synthetic evidence. Household adoption,
authorized live changes, elapsed-time comparison and provider time-zone and
DST behavior remain open. Verisure's published operations have no verified
atomic roster precondition. Total-arm, disarm and partitioned-panel writes
remain outside these weekly program controls.
