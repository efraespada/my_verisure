# Private Activity and Inbox Implementation Plan

> **Execution:** Continue inline on `feature/app-capability-implementation`, using the established review checkpoints. Keep the household `d0a9d00`, pending key-list-only question, provider cooldown/polling and owner-only alarm restriction. No household mutation, inbox read-state change, native bridge emulation or permission enablement belongs to this source campaign.

**Goal:** Deliver explicit bounded activity pages, GraphQL inbox pages and category counters through the administrator panel and compatible installation-device read controls, without replaying history into live notifications.

**Architecture:** Provider documents stay fixed. A pure application policy validates requests and projects private pages; an entry-owned volatile model binds pagination to installation, session, filter, receipt and five-minute deadline. HA owns one timer and routes both surfaces through the existing authenticated service/admission/publication locks. Native states contain only safe receipt/count metadata. Lit/ha-ui renders private text literally. No provider data is persisted and no historical record enters the live notification hub.

**Tech stack:** Python 3.14; HA/pytest-homeassistant 2026.11.2; Node 24, pnpm 10.34.0, Lit and ha-ui `0.1.0-next.5`.

## Task 1: Official transport and permission evidence

- [x] Re-fetch the public login loader and main asset without account authentication. Verify main SHA256 `08415ec41c6341df5a713a181153dadbf0cda380d3ba50e23f00a30722063b23`; trace observed loader hashes rather than guessing chunk URLs.
- [x] Inspect timeline chunks `7251.b8a6743f` and `2656.dc21f5a7`: `ActV2Timeline` reads `xSActV2`, uses 30 rows, offset, `LASTMONTH` or `BETWEENTIMESTAMPS`, optional date/device/type filters, and service `TIMELINE = 506`. Dates are provider wall-clock strings; effective zone/DST remains unverified.
- [x] Inspect mailbox/detail chunks `6558.cbb92d5b` and `1078.ac8ebec0`: `Notifications` reads `xSGetNotificationsInbox` with `category/page` plus independent notifier categories. `ALARM` and `EVENT` use GraphQL. `NEWS` uses the native notification bridge. Service `MAILBOX = 89`, new-design rollout and `newDesignInbox` service metadata are distinct evidence.
- [x] Establish that opening the official GraphQL detail dispatches `xSUpdateNotifications(READ, notifications)`; `UNREAD` is another mutation. HA reads must not copy that effect. `request`, `extraAttributes`, deep links and bridge actions are not safe automatic actions.
- [x] Correct the older SDD claim: `xSGetSignals` is used in lock state/operation resolution, not the general timeline. Retain the prior main-only audit as historical evidence and distinguish new lazy-chunk evidence.

## Task 2: Pure request and private projection policy

Files: create `core/application/private_history.py` and `core/tests/unit/test_private_history.py`; extend `scripts/check_project_coverage.py` only after complete measurement.

- [x] Write failing tests for `ActivityPage.parse`, `InboxPage.parse`, `activity_page`, `inbox_page` and `inbox_counts`. Use invented identities/text. Assert that malformed input fails before any provider request and errors never echo a supplied value.
- [x] Validate exact fields/types. Activity starts at offset zero, requests at most 30 rows and accepts validated Gregorian dates and bounded numeric signal filters. Default is `LASTMONTH`; explicit dates select `BETWEENTIMESTAMPS`. Preserve the observed end-of-day convention and label its effective zone unverified. Inbox permits only `ALARM`/`EVENT`, bounded zero-based pages and no arbitrary operation/request/link input. Counters accept no filter or mutation field.
- [x] Project bounded lists and text without raw provider IDs, tokens, links, actions or extra attributes. Keep occurrence time separate from query receipt and do not invent a zone or age. Missing/unknown/false/zero/empty differ. Reject an absent/malformed list rather than presenting it as empty.
- [x] Produce source/installation-scoped record references only from a usable provider identity; an unidentified row remains read-only. Deduplicate identical identified records while rejecting contradictory copies of one identity. Keep activity and inbox identities separate. Validate category counters without interpreting booleans, negatives or malformed strings as zero.
- [x] Measure 100% executable lines/branches, including date boundaries, integer/bool separation, privacy, duplicate/conflict, unknown fields, excessive sizes and all empty/unknown cases.

Synthetic wire example for an unfiltered activity page:

```python
{"numRows": 30, "offset": 0, "timeFilter": "LASTMONTH", "singleActivityFilter": [0]}
```

Synthetic inbox request and read-only result contract:

```python
{"category": "ALARM", "page": 0}
{"category": "ALARM", "page": 0, "pages": 1,
 "items": [{"reference": None, "title": "Synthetic notice", "body": "Literal text",
            "occurred_at": None, "unread": None}]}
```

## Task 3: Fixed provider reads and actual HA dispatch

Files: `core/api/management_queries.py`, `core/api/management_client.py`, `core/application/management.py`, `management_services.py`, `services.yaml`, `strings.json`, `translations/en.json`, `translations/es.json`; add focused adapter/service contract cases.

- [x] Add read actions `list_activity`, `list_inbox` and `get_inbox_counts`. Require current owner context, known supported panel and positive active/visible service 506 or 89. Do not equate an inbox rollout flag with permission or infer NEWS transport from GraphQL success.
- [x] Use only fixed documents and projected fields. Include `res` where the official root exposes it; for the timeline, combine schema evidence from `ActV2Home` and `ActV2Timeline`. No query string, account ID, arbitrary provider filter object or raw message identifier is caller supplied.
- [x] Reuse session checks, request gate, timeout and existing pacing. Execute exactly one HTTP read for each explicit page/count request, without bridge call, mark-read mutation, media fetch, acknowledgement or retry. Counter presentation must not introduce an automatic second read after every page.
- [x] Register administrator response services with bounded schemas and matching translated metadata. Test actual HA registry/context routing, management-off/non-owner/non-admin/disabled-entry denial, automation reads, cancellation/session change and provider errors with zero mutation/SMS calls.

## Task 4: Volatile pages and installation-device reads

Files: create `core/application/private_history_state.py`, `private_history_results.py`, `history_management_entities.py` and focused tests; extend `coordinator.py`, `management_websocket.py`, `button.py`, `core/application/management_view.py` and translations.

- [x] Keep independent activity, inbox-category and counter observations with original receipt times, fixed states and five-minute monotonic expiry. Store no raw session; discard authority on role/service/session/entry change. Pending/result publication is serialized and checked against the current scope.
- [x] Bind each offered continuation to source, installation, session, filters, next offset/page, current receipt and deadline. Following it is an explicit action. Refuse stale/replayed/cross-source continuations before a provider call; clear pages when filters change. Bound each retained collection at 200 rows and deduplicate overlapping identified records. Offset pagination has no verified immutable provider snapshot; show possible gaps rather than promising complete history.
- [x] Keep private fields only in the administrator catalog. Discover native read buttons from cached grants on the existing installation device, preserve identity/name/area and original caller context, and publish only state/receipt metadata. The existing device link reaches the private view. No new history/counter polling or live notification emission.
- [x] Test two installations, malformed publication, pending duplicate, late result, expiry, consent/permission changes, independent timestamps, reset/recovery, registry overrides, unavailable targets and actual unload of the one timer/listener.

## Task 5: Administrator history and inbox renderer

Files: create `frontend/history.js`, `frontend/history.test.js`, `frontend/history-view.js`; extend `frontend/controller.js`, `frontend/controller.test.js`, `frontend/panel.js`, demo files and Node script.

- [x] Render explicit initial reads and bounded filters, source labels, independently dated current/history pages, literal text and unknown occurrence time. Distinguish category counters from message bodies and NEWS availability. Do not mark anything read by opening/rendering it.
- [x] Offer continuation only from a current eligible receipt. New filters replace old navigation. Require advanced matching result receipts for success; on failure refresh only the local catalog and never retry the provider request. Exclude public actions while private key/Wi-Fi forms are active. Clear drafts/content authority on selection, expiry and disconnect.
- [x] Display raw provider timestamps with an unverified-zone explanation, not a converted time or calculated age. Render no external link, arbitrary request, image/media fetch, HTML or deep-link action from body/extra fields.
- [x] Require full measured Node policy/controller coverage, then use an isolated compiled synthetic Chrome transport for each source, pagination/overlap, unknown/zero/empty, literal markup, failure/recovery, authority revocation and keyboard. Inspect default-theme behavior and dark mobile layout; do not claim a light-mobile visual campaign. Keep fixture counters separate from live provider timings.

## Task 6: Reviewable candidate and real acceptance gates

- [x] Update the English SDD/catalog and user guide with source hashes, permission/transport differences, privacy and verified limits. Keep new static observations, synthetic SDK/UI, older household evidence and new live acceptance distinguishable.
- [x] Run pinned HA coverage/critical gates, mypy, critical lint, architecture/docs/dependencies and frozen frontend policy/build/license checks. The final complete run passed 2,985 tests; 33 critical Python modules and eight measured Node modules have complete executable line/branch coverage.
- [ ] Complete staged distribution validation, compare an immutable runtime archive with the validated ZIP, publish draft PR #12 toward `develop` and record exact-head CI in the compact delivery receipt. No merge/master promotion without the remaining review/deployment gates.
- [ ] Preserve the current household and rollback, retain compact red/green/official/SDK/browser/CI evidence and the latest verified next-source artifact, then remove explicit owned scratch files. Before cleanup, persist totals and guard metadata durably; inspect dangling symlinks with `lstat` without following targets.
- [ ] On an authorized household read campaign, compare the same sources/filters/pages in HA and the official app, separated by at least 30 seconds; verify no read-state mutations and restore any temporary management setting. The existing pending d0a9d00 key-list question is not authorization for a different build or new access change.

## Deferred operations requiring their own verified flow

Native NEWS listing/detail/deletion, READ/UNREAD mutations, historical media, incident reports beyond current authorized reconciliation, arbitrary native requests/deep links and account/person data transport require separate contracts and acceptance. Their absence must not prevent independent GraphQL history, inbox-category and counter work. No emergency or alarm/lock actuation is added.
