# Inbox read state in Home Assistant

The installation device links to the private inbox for that HA entry. Navigation
issues no provider read. After an explicit alarm or event inbox read, an
eligible current message offers **Mark as read** or **Mark as unread**.
Both surfaces use the same administrator-only WebSocket opener and private HA
configuration flow. The form displays the reviewed title and reported date as
literal text. Confirming the direction is a separate action from viewing.

## Scope and reconciliation

- The panel submits a collection instance, category, receipt and scoped
  message reference. HA resolves the original page and keeps its original
  five-minute lifetime when subsequent pages arrive. Overlapping copies,
  replaced receipts, expired observations and unknown read states are
  ineligible for editing. A fresh query still resolves the unique provider ID
  and current state immediately before any mutation or replay.
- The native link and the form require an active HA administrator, an enabled
  installation device, installation management and the Verisure owner role
  with active visible service 89. The coordinator holds one review per entry
  and uses the existing operation lock. Cancellation, unload, removal of the
  initiating administrator, provider authority loss and expiration close or
  invalidate the review.
- An ordinary mutation challenge asks for a masked phone. Verisure's send
  acknowledgement precedes the private code field. The accepted mutation
  requires fresh readback. A verified page is published directly from that
  readback. The affected collection and counter observations lose their old
  editing and continuation authority after an attempted write. An accepted
  write with missing confirmation remains explicit and is never replayed.
- The fixture covers the separate ordinary read and private write paths.
  In native and panel flows the request carries no provider ID, body, SMS token
  or target page input. The private dialogue has no automation service.

## Synthetic acceptance

Pinned HA Core 2026.11.2 exercised the native device button, administrator
WebSocket, actual private REST and real paced management wire against invented
messages. The tests cover direct and SMS confirmation, separate provider
acceptance, fake or stale receipts, original page lookup after pagination,
duplicate and unknown state, permission changes and concurrent submissions.

Compiled Chrome followed a synthetic native link and sent one ordinary inbox
read. The selected synthetic message was marked read and then unread, with a
fresh observed state each time. The phone selection showed zero password
fields. One private field appeared after the mocked SMS acknowledgement.
The fixture recorded one ordinary HA service command, two private writes, two
simulated SMS and zero console errors. The verified frontend uses ha-ui
`0.1.0-next.5` and bundle SHA-256
`8908d3f124da6ab98eec5266d0605882155e88673f7d2f3a85d578f4b0f10283`.

The pinned suite passed 4,748 Python tests, including 20 new provenance and
HA cases. All 9,094 executable statements and 2,984 branches across 71
critical modules were covered. The new form covers all 120 statements and
32 branches. All 203 frontend tests passed with complete measured coverage.
Mypy checked 478 source files. The installable package contains 245 files.

The earlier [transport report](2026-12-03-inbox-read-state.md) records the pinned
public official client and the separate write packet. Household deployment,
authenticated provider acceptance and equivalent app timing remain pending.
This checkpoint used no private household inbox, real SMS or registered device
outside test fixtures.
