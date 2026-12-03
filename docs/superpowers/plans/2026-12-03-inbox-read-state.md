# Private inbox read-state implementation plan

**Goal** — An administrator can mark an individual ALARM or EVENT message as
read or unread after an explicit review. Viewing inbox messages stays a read.

**Architecture** — The application policy binds a single current message to
the current installation, provider session, exact category, page and reviewed
state. The management adapter uses the existing paced transport for one
preflight, one directional mutation and independent readback. The private HA
and panel dialog own consent, expiry and any ordinary SMS.

**Tools** — Pinned Home Assistant Core, Python, pytest, Node and ha-ui.

## Contract and transport

- [x] Confirm the pinned official mailbox and detail documents use ALARM and
  EVENT, `OperationNotifEnum!`, one selected `[String!]!` ID and an `OK`
  acknowledgement. Keep the existing native NEWS boundary.
- [x] Add failing tests for fresh provenance, changed or
  duplicate observations, immutable READ/UNREAD inputs and unknown state.
- [x] Implement the typed policy in `core/application/inbox_read_state.py`. Use
  the existing projection for the reference and renderable text. Bind origin
  and setting to the reviewed record without storing raw IDs in HA.
- [x] Add the fixed document and `core/api/inbox_read_state_client.py`. Require
  exact fresh resolution immediately before sending or replaying an approved
  mutation. Test the actual management transport's declarations, admission
  guard and scoped headers.
- [x] Cover ordinary SMS after explicit review, separate send acknowledgement,
  exact-packet proof, guarded readback, concurrent submissions, expiry, provider
  pause and partial results. A denied or ambiguous read stays an observation
  failure. An accepted mutation is never repeated to repair its confirmation.

## Home Assistant surfaces

- [ ] Resolve the selected record from the current volatile page receipt and
  secure an entry-owned review. Require current HA administrator, Verisure owner
  and supported mailbox service on the native and panel routes. Aggregated
  pages need a server-held origin for each editable message. Reject a receipt
  from another collection, a stale page origin or conflicting copies. The
  browser supplies the scoped message reference and receipt.
- [ ] Add same-operation controls on the installation device and in the private
  inbox with explicit confirmation and a private phone/code flow. Use the same
  cached history source and clear outdated page/counter receipts after write
  attempts. Leave normal activity, inbox, counter queries and live pushes free
  of write side effects.
- [ ] Test actual HA REST/WebSocket and compiled Chrome with synthetic inbox
  messages. Verify tests, complete coverage of the new critical policy and
  constructor, distribution and GitHub checks. Record live acceptance and
  equivalent provider timing separately in the SDD.
