# Activity, notification inbox and incidents

- Status: Draft
- Date: 2026-11-24
- Catalog capability ID: activity-inbox-and-incidents
- Delivery: Shared private activity/ALARM/EVENT pages, focused key activity, counters, native controls and administrator panel implemented in the source candidate. The explicit ALARM/EVENT read-state control has synthetic HA, transport and compiled panel verification. Smart Notifications incident rosters, selected event timelines and historical GraphQL stills have explicit private reads through the administrator panel and installation device.
- Last verified: 2026-12-04, pinned HA service and registry tests and compiled synthetic timeline and key history. Household presentation comparison remains pending
- Owners: My Verisure maintainers
- Scope: Private historical activity, inbox counters and messages, and incident details
- Required review gates: behavior, architecture, testing, documentation, security/operations
- Open decisions blocking readiness: Native NEWS transport, incident media/report permissions, supported message actions and household acceptance

## 1. Executive summary

Provide bounded, private access to provider history and incident details. Preserve the existing live push and confirmed-result semantics.

## 2. Problem, current behavior and evidence

The older main-only audit observed an inbox in the native WebView and access denial in Chrome. It identified `NotificationsNotifier` category counts and native notification methods. New inspection of the public lazy modules establishes `xSGetNotificationsInbox` for ALARM/EVENT categories, while NEWS still uses the native bridge. Opening a GraphQL detail in the official app dispatches a separate READ mutation; that effect must not accompany a private HA read. This corrects the older blanket transport limitation without claiming authenticated household acceptance. The published baseline continues to normalize push events and reconcile entitled open incidents. Actual non-photo delivery remains installation- and category-specific. [App capability audit](../docs/technical/2026-11-24-app-capability-audit.md) · [Current contract evidence](../docs/validation/2026-12-02-private-history-contracts.md) · [Notification baseline](notification-observability-and-automation.md)

## 3. Actors, surfaces and terminology

An activity signal, FCM notice, inbox message, unread counter, reported incident and verified incident result each has separate identity and scope. A historical read has an observation timestamp and may include a provider occurrence time.

The source candidate exposes `list_activity`, `list_inbox` and `get_inbox_counts` through the same administrator services used by native buttons and the panel. Positive owner/service authority is rechecked around publication. Each explicit read makes one fixed provider query. Message bodies, actor text and definitions remain in the volatile administrator catalog, outside HA states, diagnostics and the live notification hub. [Surface acceptance](../docs/validation/2026-12-03-private-history-surfaces.md)

## 4. Goals, non-goals and fixed invariants

- HIST-1. Model activity, counts, inbox messages and verified results independently.
- HIST-2. Preserve occurrence, receipt and observation time. Prevent historical replay into live automation.
- HIST-3. Bound filters, date ranges, pages and records. Deduplicate within the source and installation.
- HIST-4. Keep incident notice, verified state and private report separate. Scope all reads to authorized resources.
- HIST-5. Require a supported inbox protocol and legitimate permissions for HA before presenting messages.
- HIST-6. Make mark-as-read and deletion separate explicitly authorized operations.
- HIST-7. Keep free text, identity, location and signed URLs out of Recorder, diagnostics and live event attributes.
- HIST-8. Reuse FCM and its existing vocabulary. Treat availability and completeness of received categories as evidence-dependent.

## 5. Current versus intended journey

```mermaid
flowchart LR
    A[Choose authorized source] --> B[Read bounded page]
    B --> C[Validate and deduplicate]
    C --> D[Present private history]
    E[Live FCM notice] --> F[Existing notification pipeline]
```

Expose history by explicit source and range. Sources can share a view while keeping their own identities and timestamps. The live pipeline continues to verify a reported incident through its established scope rules.

## 6. Functional behavior and state model

| Source | Contract and scope |
|---|---|
| Activity | `ActV2Timeline` and `ActV2Home` read `xSActV2`. The timeline uses 30-row offset pages and LASTMONTH or BETWEENTIMESTAMPS. Service TIMELINE is 506. `xSGetSignals` belongs to lock operation/state resolution, not general historical activity |
| Activity event still | For a current event with reported media, one `xSGetThumbnail` read uses the original device and signal identity with the authorized installation and panel. An explicit service-529 detection choice adds one `xSGetDetectionMetadata` read after image verification. Media Platform retains its independent contract |
| Activity CSV | From a non-empty current Activity receipt, one private `xSActV2` read exports up to 300 rows for the same HA dates and signal selection starting at offset zero. The attachment renders the five official columns without identifiers or media, and handles spreadsheet formula prefixes |
| Focused key activity | The official legacy Keyring passes the selected key's slot and alias to `xSActV2` with the keys/remotes signal group. Requires Keyring and timeline grants, a fresh key observation and matching returned attribution. Each request shows one page of the last month |
| Counters | `NotificationsNotifier` exposes category/unread information. Message bodies require a separate source |
| Inbox | `xSGetNotificationsInbox` reads ALARM/EVENT by category and zero-based page, under MAILBOX service 89. Native `notifications.*` supplies NEWS listing/detail/count/deletion. A rollout flag and `newDesignInbox` metadata select official presentation; neither proves a different transport or permission |
| Inbox read state | `xSUpdateNotifications` takes READ/UNREAD and notification identities without an installation argument. The private HA form reviews one message from a current receipt. The adapter re-resolves a single displayed message on its exact scoped page before the write or SMS replay. Independent readback confirms the requested state. Reads never invoke this mutation |
| Incidents | `xSSmartNotificationsIncidenceList` reads one selected installation with active and visible service 520. `xSSmartNotificationsIncidence` reads the selected event array and `xSSmartNotificationsThumbnail` returns the stills of a reviewed GraphQL photo event. An explicit service-529 read uses `xSSmartNotifThumbnailMetadata` for the same selected event's media identity. History dates are shown in UTC. `xSSmartNotificationsOpenIncidenceList` serves live open-incident reconciliation. An eligible occupancy detail can generate an explicit private PDF through `xSSmartNotificationsIncidenceReport`. The real-intrusion report has a separate rollout gate |
| Prompts | `xSGetPromptList` identifies informational prompts with their own lifetime |

Resolve requested historical media through its supported adapter without triggering a capture. An unknown timestamp stays unknown. `notifications.setTopicsPush` and `pushNotifications.setPushEnabled` belong to the native device bridge. Review any future HA subscription independently of settings on other devices.

## 7. User-facing configuration

Opt-in history uses source, date range and category selection through on-demand administrator responses and a private view. The current implementation plan uses volatile, independently dated pages, a maximum of 200 retained records and five-minute freshness. No persisted history is enabled. Any future persistent retention needs a separate reviewed policy.

## 8. Clean Architecture design

The existing authenticated management port carries bounded activity/inbox operations; incident verification retains its own adapter. Provider adapters own fixed queries and page mapping. HA keeps private historical results separate from the live notification hub. Keep slow history queries out of photo completion and retain the established FCM receiver and request gate.

`private_history.py` validates input and revalidates bounded projected results. `private_history_state.py` owns separate activity, ALARM, EVENT and counter observations, five-minute monotonic freshness and one pending intent. `private_history_results.py` adapts its one timer and coalesced notifications to HA. `history_management_entities.py` reuses the installation device and initiating caller context. A private page is never passed to `NotificationHub`. The four new modules are complete executable line/branch coverage gates.

An explicit continuation consumes the current cursor and retains its exact installation/session/filter/source scope. Aggregate collections stop at 200 rows or 20 page receipts. Each page keeps its own observation time; later pages do not re-date earlier records. Overlap deduplicates identified records; contradictory copies fail reconciliation and unidentified records remain distinct/read-only. A service response includes the exact published instance/source/receipt, so the panel cannot borrow another request's newer cache or falsely reject a verified capped page.

The focused route uses `key_activity.py` for target-bound pagination and result
attribution and `access_keys.py` to resolve the current key. Its focused page is
a volatile administrator WebSocket response for both surfaces. A fresh Keyring
read and a timeline read accompany each page. The panel retains the current page
for up to five minutes. [Focused key activity validation](../docs/validation/2026-12-03-focused-key-activity.md)

The private read-state transport keeps the provider ID inside the exact mutation
packet. It requires a reviewed projected reference, creation date and Boolean
state. The preflight resolves one current provider string ID on the exact
category/page and compares the reviewed content and state. A well-formed ordinary
mutation challenge is bound to the same request and consumes one code after
acknowledged delivery. A final same-page observation distinguishes confirmation
from an accepted change that needs reconciliation.
[Inbox read-state evidence](../docs/validation/2026-12-03-inbox-read-state.md)

The installation device links to the same scoped inbox, where the private
read-state review requires explicit confirmation. Per-message page provenance
has its own lifetime through continuations. Following the link has no provider
effect. The verified readback publishes a fresh scoped page and invalidates the
previous collection and counters. [HA acceptance](../docs/validation/2026-12-03-inbox-read-ha.md)

The incident roster uses one explicit read through the existing management
client. The application policy bounds the response at 256 records, reconciles
duplicate provider numbers in memory and projects date and open state only.
Permission and installation/session scope are rechecked before dispatch and
after receipt. It serves the private result through authenticated, uncacheable
HTTP. The panel retains it for at most five minutes and clears it on control,
scope or route loss. The installation button links to the same panel reader.
[Incident history evidence](../docs/validation/2026-12-03-incident-history.md)

The detail route accepts an opaque roster reference from the same
Home Assistant browser session. It rechecks current owner, installation,
provider session and the exact selection before dispatch and after receipt.
One bounded read produces an incident occurrence date and event times and
classes. Recognized templates also expose reported credential and interface
categories, device family, positive entry delay, action-plan contact position
and verification channel. The provider number and private contact, free text, media and
location fields stay outside the detail response. Browser-session rosters
expire after five minutes, and a fresh roster supersedes the earlier one.
[Incident detail evidence](../docs/validation/2026-12-03-incident-detail.md)
[Event context evidence](../docs/validation/2026-12-04-incident-event-context.md)

The same selected detail shows the stage supported by the first decisive
template in reverse provider order. The roster continues to display its
separately reported open flag. Confirmed intrusion remains visible in the
detail after a later closure. An incident without a decisive event shows an
unreported result. Contact feedback appears as a bounded category for the
corresponding no-contact stages. [Reported status evidence](../docs/validation/2026-12-04-incident-reported-status.md)

The historical photo read requires a reference minted for an event in the
latest selected incident detail. The adapter uses the authorized installation
header and one exact media ID. It verifies a bounded JPEG/PNG array and
discards metadata before sending the private, uncacheable response. The
five-minute roster lifetime covers galleries as well as event lists. The
provider has a distinct Media Platform branch for some events.
[Historical photo and report evidence](../docs/validation/2026-12-03-incident-photos.md)

An optional incident gallery metadata read uses the browser-bound photo
selection and requires positive service 529 before dispatch and
publication. The adapter verifies the media identity echoed by the
metadata and matches frames by position when the counts agree. It
shares bounded overlay geometry with Activity. Recoverable metadata
failure preserves the sanitized stills and reports the metadata outcome.
[Incident detection evidence](../docs/validation/2026-12-04-incident-detections.md)

An incident with the official occupancy marker can offer **Download occupancy
report**. The report uses the last selected
detail and its original five-minute administrator and owner lease. The
server prepares the event descriptions and coded substitutions within
the detail request and keeps the private inputs behind an opaque report
reference. One explicit action generates and downloads a bounded PDF.
Loss of the lease or eligibility withholds the result. Provider limits and
verification challenges end the operation with a private status.
[Occupancy evidence](../docs/validation/2026-12-04-incident-occupancy-report.md)

Activity keeps the provider signal and detector with a confirmed page. The
private read requires the current instance, receipt and event reference.
Continuation preserves the original five-minute photo lifetime. Ambiguous
signals lose photo access, and replacing or invalidating the collection discards
its photo references. The authenticated endpoint checks HA administrator
authority, the active token and Verisure owner scope before and after the
bounded thumbnail read. The adapter verifies signal and device identity and
sanitizes the static image before delivery. [Activity photo evidence](../docs/validation/2026-12-04-activity-photos.md)

An opted-in detection read uses the original signal, validates the returned
full zone against the thumbnail, and projects bounded rectangles for the first
frame. The request keeps the original private lease and checks service 529 before
dispatch and publication. A failed metadata read preserves the scoped image and
reports unavailable, paused or verification required. [Detection overlay evidence](../docs/validation/2026-12-04-activity-detections.md)

## 9. UI/UX and content contract

Label “Activity”, “Inbox message”, “Notice received” and “Verified result”. Show provider source, timestamps, uncertainty and pagination. If an inbox provider lacks supported transport, show “Inbox unavailable for this account or device”.

**Download CSV** shares the Activity device link and panel. The latest
non-empty Activity receipt governs one deliberate download. Revoked owner,
expired or replaced receipt and an inactive HA administrator stop delivery.
The attachment request does not load another history page or publish an
automation result. [Export evidence](../docs/validation/2026-12-04-activity-csv.md)

The current panel distinguishes the supported ALARM/EVENT categories from native NEWS, and reported category counts from complete-mailbox totals. It shows literal bounded body/actor text and provider occurrence strings, with separate page receipt times. Supported group filters use the official static signal membership; dates retain provider wall-clock semantics. The installation timeline and focused key activity show English or Spanish descriptions for 129 known event types and keep the provider code visible. Power codes 25 and 26 use a direction-neutral description while code 509 and unknown event types retain their literal values. The native installation link opens the timeline without a provider request. [Activity descriptions](../docs/validation/2026-12-04-activity-event-descriptions.md)

The selected incident uses English and Spanish event descriptions. It shows
context from each event inline. An unrecognized context value leaves the event's
time and category visible. Provider event dates and the existing photo and PDF
selection remain in the same detail.

**Open event photo** opens a reported GraphQL still directly in its eligible
Activity record. Hide, expiry, navigation and permission loss remove the
displayed image. Other media markers remain informational. [Activity photo evidence](../docs/validation/2026-12-04-activity-photos.md)

**Open photo with detections** adds reported rectangles and readable
classifications on eligible records. The result distinguishes a successful
empty response and unavailable metadata. [Detection overlay evidence](../docs/validation/2026-12-04-activity-detections.md)

## 10. Failure, recovery and cleanup

Reconcile current state after gaps and let the user request history pages. Preserve prior records and show partial coverage when pages fail. Stop following a cursor after invalidation. Retain live/restored boundaries across reload and clean temporary private data.

Failure and expiry remove continuation authority and preserve separately dated history. A new filter starts a new collection; restart, authority changes and unload discard private data and cursors. The browser clears drafts on entry changes, expiry and disconnect. Queued panel callbacks bind the clicked entry/runtime, and private forms exclude public history/routine actions. A challenge on a standard history read stops for intervention. An ordinary challenge on an explicitly reviewed inbox read-state change uses its private SMS step.

## 11. Security, permissions and privacy

Require exact installation or account scope. Validate media destinations. Keep arbitrary provider links and content outside general automation. Explicit confirmation and permission are required for inbox state changes.

## 12. Observability and operations

The observed activity page has 30 rows; the inbox query supplies page numbers without a caller-controlled page size. Bound responses and retained collections explicitly instead of claiming a universal provider page size. Count rejected, unknown, duplicate and recovered records without logging private fields. Use shared backoff and avoid inbox/history polling. Offset/page navigation has no verified immutable provider snapshot and may contain gaps or overlap while new events arrive.

## 13. Compatibility, migration, rollout and rollback

Ship bounded activity and eligible counters first. Add reports and inbox only as contracts are verified. Preserve entities, correlation, FCM and polling. Local history removal has no remote effect.

## 14. Testing strategy and numeric budget

Plan at least 32 synthetic cases over eight risk families, including overlapping pages, unknown timestamps, count-only payloads, wrong-scope access, cancellation, private projection, replay and provider mutation isolation.

## 15. Documentation and discoverability

Document source availability, observed category coverage, filter bounds and privacy. [Notification automation guide](../docs/automation-notifications.md) · [Capability catalog](CATALOG.md)

## 16. Acceptance scenarios

| Requirement | Given / When / Then |
|---|---|
| HIST-1 | Counts exist and messages remain unavailable until a message source is authorized |
| HIST-2 | Reloaded history causes zero live automation triggers |
| HIST-3 | Overlapping pages yield one local record within each scope |
| HIST-4 | An incident notice can prompt an authorized read and never triggers emergency actuation |
| HIST-5 | Access denial leaves the inbox unavailable with an accurate reason |
| HIST-6 | Refreshing counters preserves remote read state and messages |
| HIST-7 | A private payload is projected without unrestricted text or identifiers |
| HIST-8 | An unobserved notification category retains unknown delivery coverage and polling remains available |

## 17. Requirements traceability

| Requirements | Ownership and evidence |
|---|---|
| HIST-2, HIST-4, HIST-7–8 | Existing notification admission, verification and incident adapters, with [notification tests and live evidence](notification-observability-and-automation.md) |
| HIST-1, HIST-3, HIST-5–7 | Private read policy/state, actual HA services/native registry, Node policy/controller and compiled synthetic browser cases in the current surface report. Household page/permission acceptance remains open |
| HIST-2 | Actual HA history/continuation/expiry checks with the live notification hub and advanced event bus; no history replay or notification hint |
| HIST-2–4, HIST-7 | Activity photo policy and HA route tests cover page provenance, bounded static image validation, invalidated reads and private delivery. A compiled panel fixture checks inline display, absence of a read on navigation and removal on permission loss. [Activity photo evidence](../docs/validation/2026-12-04-activity-photos.md) |
| HIST-4, HIST-7 | Occupancy report constructor and private attachment route verify the template, event projection, scoped reference, PDF validation and concurrent request handling. [Occupancy report evidence](../docs/validation/2026-12-04-incident-occupancy-report.md) |
| HIST-2–4, HIST-7 | Selected incident event context verifies exact template matches, allowlisted values and typed UI rendering with the existing single query and private access. [Event context evidence](../docs/validation/2026-12-04-incident-event-context.md) |
| HIST-2, HIST-4, HIST-7 | Incident status projection verifies decisive-template order, later closure, separately reported intrusion and private delivery. [Reported status evidence](../docs/validation/2026-12-04-incident-reported-status.md) |

## 18. Implementation or maintenance sequence

The [private history plan](../docs/superpowers/plans/2026-12-02-private-history-and-inbox.md),
[inbox read-state plan](../docs/superpowers/plans/2026-12-03-inbox-read-state.md) and
[incident history plan](../docs/superpowers/plans/2026-12-03-incident-history.md),
with the [incident detail plan](../docs/superpowers/plans/2026-12-03-incident-detail.md),
record the implementation and synthetic acceptance. Validate equivalent
authorized household activity, ALARM/EVENT, counters, read-state changes and
incident history, timelines and historical GraphQL photos independently.
The [Activity photo plan](../docs/superpowers/plans/2026-12-04-activity-photos.md)
tracks the separate timeline thumbnail delivery. The [occupancy report plan](../docs/superpowers/plans/2026-12-04-incident-occupancy-report.md)
tracks the separate PDF. NEWS, deletion, Media Platform and the real-intrusion
report retain their scoped acceptance gates.
The [event context plan](../docs/superpowers/plans/2026-12-04-incident-event-context.md)
records the contextual timeline delivery. The [reported status plan](../docs/superpowers/plans/2026-12-04-incident-reported-status.md)
records the separate detail summary and verification.

## 19. Definition of Done

- [ ] Provider scope and records have confirmed identity, paging and freshness.
- [ ] Historical entries cannot replay live events.
- [ ] Private fields remain outside shared publication.
- [ ] Acceptance, authorization, timeout, rollback and coverage limits are documented.

## 20. References and decisions

[Global app audit](../docs/technical/2026-11-24-app-capability-audit.md) · [Operation inventory](../docs/validation/2026-11-24-app-capabilities.json) · [FCM baseline](linux-push-photo-completion.md)
