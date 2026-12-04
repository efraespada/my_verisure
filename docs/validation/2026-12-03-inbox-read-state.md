# Private inbox read-state transport

## Public official-client evidence

The pinned 3.9.0 mailbox and message-detail modules declare the same
`xSUpdateNotifications` mutation. It accepts `operation: OperationNotifEnum!`
and `notifications: [String!]!` and selects `res`. The detail code uses READ on
entry for ALARM/EVENT and sends UNREAD from the explicit unread action. Each
sends the one selected notification identity. The unread action uses
`res == "OK"` as its acknowledgement. NEWS remains on the native bridge.
[Official mailbox](https://customers.verisure.es/3.9.0/static/js/6558.cbb92d5b.chunk.js) ·
[Official detail](https://customers.verisure.es/3.9.0/static/js/1078.ac8ebec0.chunk.js)

The exact retained source hashes and read behavior are documented in the
[mailbox transport report](2026-12-02-private-history-contracts.md). These
public expressions establish the client packet and effect. Authenticated
installation compatibility and the provider's possible challenge shapes remain
separate acceptance checks.

## Synthetic transport and recovery

- The typed request is limited to ALARM or EVENT, one zero-based page, one
  reviewed opaque message reference and the inverse of a positively observed
  Boolean unread state. The fresh provider page must still contain the same
  unique eligible string ID and reviewed content, creation date and state.
- The mutation has no installation variable. The paced management wire uses
  the current authenticated headers and the preflight uses the exact scoped
  installation, category and page. The ID is excluded from the projected
  result. Unknown or duplicate identity and conflicting state stop the change.
- A well-formed ordinary SMS challenge on the mutation admits a private
  masked-phone selection. The dialogue checks send acknowledgement before
  allowing one proof, does a fresh preflight and replays the original mutation
  with `Security`. Unsupported or read-stage verification requires
  intervention. Tests use fictitious numbers, hashes and codes.
- An accepted mutation has a fresh same-page readback. A changed or unavailable
  provider page leaves an accepted result awaiting reconciliation. The dialogue
  never retries an accepted write. The scope expires five minutes after review
  opens and each active transport phase has a 65-second bound.
- A normal change takes one preflight query, one mutation and one independent
  read. Challenge handling adds the acknowledged send, fresh preflight and
  exact-packet submission. There is no counter prefetch, full mailbox scan,
  ordinary write service, historical replay or SMS from a normal inbox read.

## Verification

The full pinned Home Assistant Core 2026.11.2 suite passed 4,728 tests, including
52 new policy and transport cases. The new policy and adapter cover all 212
executable statements and 42 branches. The repository's 70 critical modules
cover all 8,832 executable statements and 2,906 branches. All 196 frontend
tests passed and the frozen bundle matches the locked sources. Mypy checked
476 files. The staged distribution contains 244 runtime files.

The first hosted run found an expiry fixture tied to the runner's uptime.
The fixture now uses an explicit opening time and tests its exact deadline.
The fix changes only test and evidence files.

## Release boundary

This checkpoint covers application policy and the actual paced adapter against
invented provider replies. The shared HA controls, current receipt admission,
compiled panel acceptance and real app timing are tracked in the
[implementation plan](../superpowers/plans/2026-12-03-inbox-read-state.md).
This iteration contacted no private Verisure session or household HA, sent no
live SMS and changed no remote mailbox state.

The subsequent [HA surface checkpoint](2026-12-03-inbox-read-ha.md) records
synthetic native device, REST and compiled panel acceptance.
