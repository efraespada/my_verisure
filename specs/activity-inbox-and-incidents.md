# Activity, notification inbox and incidents

- Status: Draft
- Date: 2026-11-24
- Catalog capability ID: activity-inbox-and-incidents
- Delivery: Published push and incident verification baseline. Historical activity, inbox and expanded reports remain in research
- Last verified: 2026-11-24, inspected GraphQL contracts and observed native and web views
- Owners: My Verisure maintainers
- Scope: Private historical activity, inbox counters and messages, and incident details
- Required review gates: behavior, architecture, testing, documentation, security/operations
- Open decisions blocking readiness: Authorized inbox transport, pagination and retention, incident detail scope and supported message actions

## 1. Executive summary

Provide bounded, private access to provider history and incident details. Preserve the existing live push and confirmed-result semantics.

## 2. Problem, current behavior and evidence

The native WebView showed an inbox. Chrome denied the same route. `NotificationsNotifier` returns category counts and unread indicators. Native bridge methods for message listing, detail and deletion have been identified. Full inbox access from HA still needs a supported authenticated transport. The published baseline already normalizes push events and can reconcile open incidents when entitled. Actual non-photo delivery remains installation- and category-specific. [App capability audit](../docs/technical/2026-11-24-app-capability-audit.md) · [Notification baseline](notification-observability-and-automation.md)

## 3. Actors, surfaces and terminology

An activity signal, FCM notice, inbox message, unread counter, reported incident and verified incident result each has separate identity and scope. A historical read has an observation timestamp and may include a provider occurrence time.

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
| Activity | `ActV2Home`, `xSActV2` and `xSGetSignals`. Validate filters, cursor and provider IDs within this source |
| Counters | `NotificationsNotifier` exposes category/unread information. Message bodies require a separate source |
| Inbox | Native `notifications.*` includes listing, detail, count and deletion. Establish authenticated provider support for HA |
| Incidents | `xSSmartNotificationsOpenIncidenceList` supports existing authorized open-incident reconciliation. Additional reports need scope checks |
| Prompts | `xSGetPromptList` identifies informational prompts with their own lifetime |

Resolve requested historical media through its supported adapter without triggering a capture. An unknown timestamp stays unknown. `notifications.setTopicsPush` and `pushNotifications.setPushEnabled` belong to the native device bridge. Review any future HA subscription independently of settings on other devices.

## 7. User-facing configuration

Proposed opt-in history uses source, date range and category selection. Prefer on-demand administrator responses and a private view. Optional local retention can start at 100 sanitized records for seven days, subject to approval and measurement.

## 8. Clean Architecture design

Propose separate activity, inbox and incident ports. Provider adapters own queries and page mapping. HA projects read results and reuses the existing notification hub. Keep slow history queries out of photo completion and retain the established FCM receiver and request gate.

## 9. UI/UX and content contract

Label “Activity”, “Inbox message”, “Notice received” and “Verified result”. Show provider source, timestamps, uncertainty and pagination. If an inbox provider lacks supported transport, show “Inbox unavailable for this account or device”.

## 10. Failure, recovery and cleanup

Reconcile current state after gaps and let the user request history pages. Preserve prior records and show partial coverage when pages fail. Stop following a cursor after invalidation. Retain live/restored boundaries across reload and clean temporary private data.

## 11. Security, permissions and privacy

Require exact installation or account scope. Validate media destinations. Keep arbitrary provider links and content outside general automation. Explicit confirmation and permission are required for inbox state changes.

## 12. Observability and operations

Propose up to 50 records per page and 200 per explicit request, subject to provider evidence. Count rejected, unknown, duplicate and recovered records without logging private fields. Use shared backoff and avoid frequent inbox polling.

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
| HIST-1, HIST-3, HIST-5–6 | Proposed history and inbox ports. Exercise the acceptance cases once each source contract is confirmed |

## 18. Implementation or maintenance sequence

Validate bounded activity and unread counts with the official account. Implement read-only history, then eligible details and incident reports. Establish supported inbox transport before building message workflows. Review mutation semantics separately.

## 19. Definition of Done

- [ ] Provider scope and records have confirmed identity, paging and freshness.
- [ ] Historical entries cannot replay live events.
- [ ] Private fields remain outside shared publication.
- [ ] Acceptance, authorization, timeout, rollback and coverage limits are documented.

## 20. References and decisions

[Global app audit](../docs/technical/2026-11-24-app-capability-audit.md) · [Operation inventory](../docs/validation/2026-11-24-app-capabilities.json) · [FCM baseline](linux-push-photo-completion.md)
