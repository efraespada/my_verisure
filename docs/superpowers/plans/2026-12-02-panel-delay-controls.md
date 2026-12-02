# Panel delay controls implementation plan

**Goal:** Expose the implemented legacy and partition delay contracts in the installation panel and compatible native device controls, using one confirmed result model and conflict-aware, readback-verified changes.

**Architecture:** Keep protocol mapping in `management_client.py` and pure intent/observation policies in `core/application`. Entry-owned HA adapters publish the same session-scoped, per-resource observations to the catalog and native read/select controls. All commands use existing administrator services and original HA contexts; permission, automation opt-in and provider pacing remain authoritative. No household management enablement, settings write or alarm actuation is part of this implementation campaign.

**Evidence and constraints:** Household FAST delay reads are already recorded; compatible partitioned household hardware remains absent. Legacy mutation status currently acknowledges the command without a fresh setting read. Fix that before exposing setters. Expected values are optional for existing whole-setting callers but mandatory for UI edits; an outdated snapshot must fail before mutation. Keep current unknown/stale observations separate from confirmed history and do not re-date unrelated partition modes after a write.

**Execution:** Inline on `feature/app-capability-implementation`; no subagents. The key-list-only household approval request remains pending and must not be inferred from elapsed time. The deployed runtime stays separate from this source increment.

## Task 1: Legacy confirmation and stale-edit protection

Files: create `core/application/panel_delay_change.py` under the integration; modify `core/api/management_client.py`, `management_services.py`, `services.yaml`, `strings.json` and relevant translations. Add policy/client/service tests.

- [x] Reproduce mutation-status success followed by mismatched fresh legacy values. Add no-op, valid readback, malformed/unavailable baseline, denied ranges, expected-state conflict and failed readback cases before implementation.
- [x] Implement `LegacyDelayChange.parse(context, values)` for the four exact offered settings and an optional complete integer `expected` baseline. `resolve(current)` requires an explicit current program and rejects a conflicting baseline. Keep arbitrary fields, booleans and out-of-range values out of the builder.
- [x] Refactor the legacy read into `_legacy_delays(request, user)`. A setter reads current values, skips a same-value mutation, otherwise sends the fixed four-field mutation and requires an independent fresh read matching all four desired values. Preserve the existing four-field setter response and add optional expected-baseline service metadata.
- [x] Run focused red/green and 100% executable line/branch coverage for the new pure policy and existing critical management client. No live provider call.

## Task 2: Shared, scoped delay observations

Files: create `core/application/panel_settings_state.py` and `panel_settings_results.py`; modify `coordinator.py`, `management_websocket.py`, coverage gates and lifecycle tests.

- [x] Add a bounded pure read projection for legacy fields and unique partition/mode resources. Keep source, receipt time, unknown values, current expiry and dated history distinct. Bind pending intents to the entry-owned session/panel and consume them once.
- [x] Publish a whole read to its observed resources and a write only to its confirmed target. Never re-date unrelated modes. Session/panel changes, stale replies, failure, cancellation, expiry and unload must clear current authority without replay.
- [x] Bridge existing management actions through the coordinator's operation/publication locks. Add the same getter to the local catalog. Own and close local expiry notifications without provider polling or durable setting persistence.
- [x] Cover isolation, supersession, malformed results, empty/unknown reads, concurrency, clock boundaries and cleanup with deterministic tests; enforce 100% executable line/branch coverage for new critical modules.

## Task 3: Native and panel controls

Files: create `panel_management_entities.py` and `select.py`; modify `button.py`, `integration.py`, frontend controller/renderer/demo and translations.

- [x] Discover a native delay-read button from positive GET entitlement and native selectors from supported setting scopes. Attach to the existing installation device, preserve existing identities/customizations and perform no discovery query. Partition selectors appear only for observed stable partition/mode identities.
- [x] Use confirmed current values and offered choices; unknown/stale/denied/disabled resources remain unavailable. Every native write forwards the original HA context, exact action and expected baseline to the same service used by the panel.
- [x] Add the installation-scoped panel read and editors for both contract families, showing the concrete target, allowed seconds, current certainty/time and history. Lock duplicate edits and installation/private-flow overlap. No automatic provider read or mutation replay.
- [x] Verify native HA platform dispatch, context and automation denial, matching panel/native results, dynamic permissions/ranges/targets, error/expiry/recovery and synthetic desktop/mobile/keyboard rendering.

## Task 4: Reviewable delivery

- [x] Update English catalog/SDDs and separate synthetic implementation, official observations, prior household reads and pending live writes/hardware. Do not close the overall settings capability or persistent goal on synthetic evidence.
- [ ] Run pinned HA coverage, full quality gates and frozen frontend verification. Publish reviewable commits to the draft PR toward `develop`, verify exact-head checks and prepare the next archive/rollback without installing it over the household approval target.
- [ ] Apply task-owned iteration cleanup while preserving source, concise evidence, active SDKs and current household rollback.
