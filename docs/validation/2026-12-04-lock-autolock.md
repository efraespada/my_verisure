# Reviewed automatic locking settings

## Official web contract

The official 3.9.0 configuration component uses
`xSEditSmartlockAutolock`. Its partitioned automatic locking toggle and
delay controls send the selected value with the observed hold-back duration
and calibration type. The mutation identifies the installation and panel and
has no lock device selector. The software lists delays of 30, 60, 300, 600,
900, 1200 and 1800 seconds, and polls the existing automatic locking status
operation with the returned reference.
[Official settings component](https://customers.verisure.es/3.9.0/static/js/556.2d075a0c.chunk.js) · [Official presets](https://customers.verisure.es/3.9.0/static/js/main.92db4f09.js)

The source checksums are
`d8eb85eab40460856355e74559a53468c1a9a48db24e70d95ac1b370325ab517` and
`08415ec41c6341df5a713a181153dadbf0cda380d3ba50e23f00a30722063b23`.
The installation-wide field of effect warrants a fresh roster check. The
present controls require one positively identified lock on a partitioned
installation. Multi-lock behavior remains a separate acceptance case.

## HA admission and confirmation

- The existing native lock and installation links open the same settings card
  as the panel. An explicit review reads a lock-specific value and keeps the
  hold-back duration and calibration type bound to an administrator session,
  Verisure session, installation, lock and five-minute review.
- A confirmed edit requests one setting. The reviewed counterpart must still
  match before dispatch. An installation-wide write requires one fresh roster
  match by service, provider identity and device code. No-op reconciliation
  makes no mutation.
- The adapter attempts the settings mutation once and follows a returned
  reference. Fresh settings and roster reads confirm the requested value and
  preserved fields. Timeout, conflicting readback, verification or a changed
  roster require reconciliation before a new attempt.
- The aggregate fallback supplies read-only display values. It cannot grant an
  edit lease. The older door-assistant request retains its existing scoped
  response. The auto-lock mutation is interactive and exposes no ordinary HA
  action or motor command.

## Synthetic validation

- The pinned suite passed 6,386 Python tests and 358 frontend tests. The
  settings policy, private HTTP route and targeted management transport reached
  complete executable line and branch coverage. Core 2026.11.3 passed all
  100 focused lock settings and status cases.
- The fake provider received one explicit mutation with a fresh selected-lock
  preflight and roster, the returned status reference, and independent settings
  and roster readback. The tests cover genuine false and true inputs, a single
  delay, a no-op, authorization, other or replaced locks, changed preservation
  values, and verification before and after acceptance.
- In Chrome, changing either control before confirmation issued zero saves.
  The simulated confirmation enabled locking, preserved the 30-minute delay,
  then stored 30 seconds with locking still enabled. Adding a second simulated
  lock removed the automatic locking editor and preserved the targeted door
  assistant editor. The completed browser check reported zero console errors.

## Validation boundary

Provider and HA tests use invented locks. The household Matter-connected Nuki
offers no compatible Verisure target. Live entitlement, latency, settings
readback and provider challenge behavior remain open. No live lock, alarm,
camera or SMS operation was used for this slice.
[Household hardware readiness](2026-12-02-connected-hardware-readiness.md)
