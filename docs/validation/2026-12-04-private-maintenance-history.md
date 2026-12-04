# Private Verisure maintenance history

## Official source

The Spanish maintenance history page opens for the selected installation under
the `MAINTENANCEHIST` service. It sends one `xSGetMaintenanceHistory(numinst)`
read. Its visit cards use the reported number and date, plus the description
and technician for the expanded detail. The reviewed public 3.9.0 source is
2,696 bytes with SHA-256
`a1f126e2890c1a87dce764008f3da53aeff7d4349fca431b8d3629cd6f278b58`.
[Official History page](https://customers.verisure.es/3.9.0/static/js/4442.0558b6e8.chunk.js)
· [Service and visit contracts](2026-12-03-maintenance-and-battery-contracts.md)

## Home Assistant contract

The installation card links to the same section as the My Verisure sidebar.
Opening the section is local. An explicit read checks management opt-in, an
enabled installation device, a current positive service-95 owner grant,
and an active HA administrator session. Exactly one paced provider request
selects the four displayed fields. The entry and provider session are checked
again before publishing. The response is authenticated and uncacheable.

History keeps the provider's order and date spelling. The typed projection
preserves readable incomplete cards and counts unusable entries. A successful
empty collection has its own display. An absent, malformed or oversized
collection remains unavailable. Reported text is bounded and displayed as
literal text. The panel discards it on hide, navigation, scope loss or after
five minutes. A provider challenge or pause ends the attempt without retry.
The existing automation service keeps its date and call-type projection.

## Synthetic validation

- All 6,323 pinned Python tests passed, including the existing maintenance
  automation regressions. The project and notification coverage gates passed.
- The 14 focused Home Assistant and application cases passed. The history
  policy covered all 47 executable lines and all 14 branches. The HTTP view
  covered all 10 executable lines. The HTTP tests exercised one scoped
  request, concurrent reads, revoked administrator token and provider
  authority, temporary limits, challenges and unknown history. Invented visit
  details were absent from the debug log and management catalog.
- All 348 frontend tests passed with complete measured line, branch and
  function coverage. The rebuilt frontend matched its locked sources.
- The compiled Spanish panel opened at the native-style link with zero
  private calls. One explicit read showed the test visit and incomplete count.
  The work description rendered angle brackets literally. Hiding cleared the
  history, a fresh empty response showed the empty state, and a challenge
  requested official-app verification. Refresh after simulated owner
  revocation removed the populated section without another history read.
- All 75 selected history, visit and system-information cases passed with
  Core 2026.11.3. The 332 ZIP entries matched the staged runtime files.
  Isolated Core 2026.11.3 served exact panel bytes for the candidate and
  rollback. The unauthenticated history endpoint returned HTTP 401 on the
  candidate and HTTP 404 on the rollback.
  Candidate SHA-256 `5045c926c860cadb1bea359eab0236018bd237b9060dab9ca5d8c59265d35efd`.
  Panel SHA-256 `baeb21a0e3b8422968bfea1efb3110cd8c0a9e5464beae32d16937bc4afa6df5`.
  [Draft review](https://github.com/efraespada/my_verisure/pull/12)

## Household acceptance

Authenticated service-95 availability, actual non-empty history and equivalent
HA/official-app timing remain open. No household installation was queried or
changed for this delivery.
