# Private activity, inbox pages and native reads

Date: 2026-12-03. Branch: `feature/app-capability-implementation`.

This source candidate follows the [public contract findings](2026-12-02-private-history-contracts.md)
and [implementation plan](../superpowers/plans/2026-12-02-private-history-and-inbox.md)
for draft PR [#12](https://github.com/efraespada/my_verisure/pull/12) toward `develop`.
It is not a household rollout, complete mailbox implementation or full-goal closure.
The last verified household remains `d0a9d00`, management disabled. Its existing
key-list-only question is not authorization for a different build/access change.
No household query, SMS, message-state mutation, alarm or lock operation was made.

## Official evidence and implemented boundary

The public December 2 main/loader and four lazy modules identify activity service
506, mailbox service 89, `ActV2Timeline`, ALARM/EVENT inbox pages and independent
category counters. They correct the older main-only assumption that the entire
inbox needs a native bridge. NEWS remains native. Opening a detail in the official
client dispatches READ separately; HA does not copy that effect. Hashes, route
derivation, page/date semantics and source links are in the contract report.

`list_activity`, `list_inbox` and `get_inbox_counts` each execute one fixed query
through the existing request gate, session checks and timeout. They require the
current owner and positive active/visible service on a known panel. Activity
accepts up to 30 rows, bounded offset, validated Gregorian dates and numeric type
filters. The panel compiles the official static group membership. Provider date
boundaries remain unconverted, including the observed 23:59:00 end convention;
effective zone/DST and inclusivity are unverified.

Private projection keeps bounded literal actor/body text and reported occurrence
strings. Raw identifiers become installation/source-scoped references; tokens,
requests, deep links, arbitrary extra attributes and media destinations are
omitted. Unknown occurrence/read state, empty lists and zero counts differ.
Category totals cover only reported GraphQL categories, not native NEWS or a
complete mailbox. Event types are shown literally until contextual descriptions
are independently verified. Historical media/incident references are informational.

## Shared state and both presentation surfaces

The pure model retains independent activity, ALARM, EVENT and counter observations
in memory, with one pending intent and five-minute monotonic freshness. Scope
hashes include installation, panel, capabilities and session without retaining a
raw session. Authority changes/restart/unload discard data and continuations.
Failure and expiry retain separately dated history and remove navigation authority.
There is no persisted history or new provider polling.

Following a cursor is explicit. It is consumed and bound to the current source,
session, installation, filters and receipt. New filters replace the collection.
Overlapping identified records deduplicate; contradictory copies fail without
replacing confirmed history, and unidentified records remain distinct/read-only.
Collections stop at 200 rows or 20 page receipts. Each page retains its own query
receipt time, so later pages do not re-date earlier records. Offset pagination
does not establish an immutable provider snapshot or completeness during new events.

The response carries the exact published instance/source/receipt. The panel checks
that acknowledgement and matching query after a local-only catalog reconciliation.
It therefore cannot borrow another request's newer cache, and can accept a verified
page whose collection is capped. It never retries a provider read automatically.
Private key/Wi-Fi forms exclude these controls. Queued routine/history callbacks
also bind the clicked entry/runtime; a matching preference in another installation
cannot make an old routine callback eligible.

Four native configuration buttons read activity, ALARM, EVENT and counters on the
existing installation device. Identity, names, areas and caller contexts are
preserved. Their states contain only receipt/count metadata. The entry-specific
device link reaches the private panel for filters, bodies and continuation.
No body/actor text is published in entity states, diagnostics or service-call event
arguments. Historical pages do not enter the live notification hub or advanced bus.

## Executed SDK and policy checks

The complete pinned HA Core/pytest-homeassistant 2026.11.2 suite passed **2,985
tests in 88.13 seconds**, including notification/project gates and the dedicated
real-hub/advanced-event-bus test. The latter covers reads, continuation and expiry
with no notice, hint or bus emission and unchanged hub diagnostics.
All 33 critical Python modules measured complete executable lines/branches
(3,109 statements, 1,106 branches). The four new critical modules cover private
input/projection, scoped state, HA lifetime and native controls. Type checking
passed 388 files; critical lint, architecture, documentation and dependency checks
passed; final reconciled-documentation gates are recorded in the delivery receipt.

The new tests exercise malformed/oversized input, ASCII dates and Gregorian
boundaries, integer/bool separation, wrong-category/page replies, duplicate/conflict,
independent receipts, consumed/expired/cross-source cursors, late session/role/service
loss, cancellation, recovery, actual coordinator cleanup, two HA entries, native
registry overrides, admin denial and read automation/intervention. The provider
and HA responses are invented; these are SDK tests, not household account readings.

Node passed 105 tests with 100% measured lines, branches and functions across eight
policy/controller modules. The Lit renderer is inspected below, not included in
that percentage. Node 24, pnpm 10.34.0 and ha-ui `0.1.0-next.5` remain pinned; the
compiled bundle/licenses match their sources. Exact archive/ZIP and published-head
CI results belong to the compact delivery receipt.

The initial whole-suite run had one failure: a new YAML example represented
`signal_types` as a string. It now uses a typed list; the metadata regression and
the repeated complete run above passed. Initial native mocks also returned a
one-row request limit for buttons requesting 30. Correcting those invented reply
headers made the tests pass without weakening query matching. Red evidence also
established absent policies/actions/shared publication/native controls and the
new exact-response acknowledgement behavior before their implementation.

## Actual compiled browser campaign: invented loopback data

Chrome used bundle SHA256
`a1b68667819883032f86917cdc4dfe90f9a1cf4546951be29de1b9ef8cdfb25d`
on a loopback-only server with four owned files, including the independent
`history-fixture.js`. It had no HA/provider/account connection. Bodies, actors,
dates and identities were invented. Screenshots inspected in the session contain
only that fixture; no private capture was retained.

- Initial display made one local catalog request and zero service/provider commands.
  Explicit activity reads merged representative overlapping pages from two to three
  records without duplicating the overlap. Expanded page receipts kept 00:04:03
  for offset zero and 00:04:20 for offset 30, with two and one new records.
- ALARM pagination merged overlap and accepted an empty final page while preserving
  earlier records. EVENT returned a distinct confirmed empty collection. Counters
  showed ALARM zero/EVENT two; a new explicit unknown-category fixture showed an
  unknown total with zero still preserved. No unrelated family was re-dated.
- Leap-day/range inputs and two official groups survived keyboard submission and
  the confirmed result. The invented provider records do not validate actual server
  date filtering. Text containing angle-bracket markup remained literal: zero
  unexpected links, bold tags, images or custom literal elements were created.
- Starting the existing synthetic key flow disabled all five visible history
  buttons and date fields. It was cancelled without alias submission or SMS.
  An isolated EVENT failure retained dated history; a challenged counter read
  guided the user to the official app, and a new explicit counter read recovered.
  There was no retry or private provider error in the UI.
- Actual idle expiry aged activity/ALARM observations independently while later
  counters were still current, removed continuations and reset the date draft.
  The command/read counts stayed at 12 while local catalog counts advanced from
  43 to 59. This was elapsed five-minute presentation expiry, not a fixture expiry
  button or changed clock. The HA monotonic timer is separately SDK-tested.
- Unsubmitted date drafts disappeared after disconnect/reconnect and entry changes.
  The second entry offered only its entitled activity source and no first-entry
  messages. These transitions kept service/read counts unchanged. The invalid
  native-link route cleared selection and removed the private section.
- The permission fixture only toggles its fake backend flag. After an explicit
  local refresh, the private section disappeared; regrant plus local refresh
  returned an empty observation set with zero old records. No provider read was
  added. The collection-cap fixture showed its notice and removed continuation;
  the actual 200-row clipping/20-page bound is proven in policy/SDK tests, not
  inferred from that two-record renderer fixture.
- Dark 390×844 screenshots were readable: root/viewport widths were both 390px,
  the history section 358px, date fields 298px and message bodies 324px without
  overflow. Multiline body text and keyboard focus remained visible. The final
  sampled warning/error logs were empty. The viewport was reset.

The final fixture counters were 13 read attempts, zero performed routine/Wi-Fi
writes and zero SMS. The temporary tab and HTTP server were closed. Test runtime
and fixture timing are not equivalent live provider latency measurements.

## Remaining acceptance and rollout

This candidate is reviewable source, not a delivered household increment. Household
read shapes, filters, entitlement/rollout compatibility, native acceptance, read-state
preservation and equivalent official/HA timings remain open. No new household logs
were collected in this campaign. Polling, the current runtime and rollback remain
outside this source change.

Native NEWS, explicit READ/UNREAD/deletion, complete contextual event descriptions,
historical media and expanded incident reports require independent contracts and
acceptance. The original November main-only operation inventory remains historical
evidence; the new lazy-chunk findings are traced separately. Draft PR review,
adoption/deployment and later promotion toward `master` remain gates. The broad
capability goal stays active, with interior-total arming reserved for the owner.
