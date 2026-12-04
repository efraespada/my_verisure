# Reviewed Verisure door assistant setting

## Official source

The Spanish 3.9.0 lock settings view uses 0, 3, 5, 10 and 15 seconds
for door assistance. The partitioned editor passes only
`input.holdBackLatchTime` to `xSEditSmartlockConfig`, with the selected
installation, panel, lock code and `deviceType: "DR"`. Its shared
partitioned status hook polls `xSEditSmartlockAutolockStatus` for exactly
the returned reference. FAST/FSW selects a different document that resends
broader Danalock settings. The automatic locking card and calibration
use separate requests.
[Official settings component](https://customers.verisure.es/3.9.0/static/js/556.2d075a0c.chunk.js)
· [Official shared hooks](https://customers.verisure.es/3.9.0/static/js/main.92db4f09.js)

The public component and shared source match SHA-256
`d8eb85eab40460856355e74559a53468c1a9a48db24e70d95ac1b370325ab517` and
`08415ec41c6341df5a713a181153dadbf0cda380d3ba50e23f00a30722063b23`.

## Home Assistant contract

The existing installation and lock card links open the same on-demand
settings view as the panel. Its read offers a private five-minute review
when the targeted eligible partitioned lock reports a supported current
duration. The review binds the authenticated HA session, Verisure session,
installation, admitted device, displayed duration and observed auto-lock
settings. Choosing a value locally opens explicit confirmation.

The save consumes that review and reads the selected lock again. A conflict
stops before dispatch. A matching value completes on that fresh read. A
changed value sends only the official duration field, follows a supplied
status reference and requires an independent read of the same lock with
the requested value and unchanged observed auto-lock settings. Unknown
auto-lock values remain unknown. A post-acceptance challenge, pause or
failed read requires reconciliation, without resending the edit.
The operation is interactive. An unexpected verification challenge uses
the official-app continuation while operation-specific SMS remains
unverified. The provider packet does not exercise the motor or calibration.

## Synthetic validation

- All 6,354 pinned Python tests passed. The project and notification
  coverage gates passed.
- The 63 focused HA and application cases passed. The settings policy
  covered all 87 executable lines and 24 branches. The HTTP view covered
  all 45 executable lines and 10 branches. The targeted transport covered
  every measured executable line and branch.
- The provider harness verified the exact device and patch, same-value
  behavior, bounded status and fresh readback. It exercised competing
  submissions, expired and foreign browser reviews, legacy denial, pauses
  and challenges before and after acceptance. An unchanged duration or
  altered auto-lock readback after the mutation produced an unconfirmed
  result.
- Core 2026.11.3 passed all 95 selected lock settings and status cases.
  The 355 frontend cases passed with complete measured line, branch
  and function coverage.
- The compiled Spanish panel opened with zero provider requests. Reading
  the first simulated lock showed 5 seconds. Choosing 10 seconds opened
  an explicit review while the write count remained zero. Confirming
  issued one save and displayed 10 seconds with the observed automatic
  closing fields preserved. Reading a second lock with an unrecognized
  duration showed its report with no editor.
- The 334 ZIP entries matched the staged runtime files. Isolated Core
  2026.11.3 served exact panel bytes for the candidate and household
  rollback; an unauthenticated write returned HTTP 401 on the candidate
  and HTTP 404 on the rollback.
  Candidate SHA-256 `1c55b28432624c3d9212a19e316b6dd3773202e923c7e7586aed9bfc248c2c6a`.
  Panel SHA-256 `b206ab8faf51242f3704152d6bc76e65b0a90ed1e63a4fd212016a8abd08411c`.
  [Draft review](https://github.com/efraespada/my_verisure/pull/12)

## Household acceptance

The real household lock is a Matter-connected Nuki. Eligible Verisure lock
hardware, real field readback and effects, live challenge behavior and
equivalent HA and official-app timing remain open. No household lock was
queried or changed for this delivery.
