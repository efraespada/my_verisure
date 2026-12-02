# Routine Management Surfaces Implementation Plan

> **Execution:** Continue inline on `feature/app-capability-implementation`, with the established executing-plans checkpoints. Preserve the active household runtime, pending key-list-only approval and owner-only alarm restriction. No provider schedule, alarm mode, consent or household setting is changed by this source campaign.

**Goal:** Present each supported provider routine family, its observed definition and supported reminder-name/notification changes through the administrator panel and compatible installation-device controls.

**Architecture:** Keep the existing provider port and mappings authoritative. Add conflict checks to the existing reminder and preference mutations, then a bounded session-scoped application model for independently dated routine-family observations. HA owns expiry/listeners and uses the same service handlers for panel and native controls. Schedule definitions stay in the administrator catalog, without public schedule entities or invented next-occurrence/time-zone claims. Native read buttons and a nullable preference switch share the same observations; the existing entry-specific device link reaches the private reminder editor.

**Tech stack:** Python 3.14; pinned HA/pytest-homeassistant 2026.11.2; Node 24, pnpm 10.34.0, Lit and pinned ha-ui cards/buttons.

## Evidence and bounds

- Official public modules `1243.845e08be` and `3315.bcff70c2`, plus `main.92db4f09`, distinguish scheduler, reminder and lock lists; their notification preference is not routine activation. The main client orders weekday bits Monday through Sunday. Record source hashes and retain only necessary public contract excerpts.
- The official reminder query also returns `onFly`, `cancel`, `postpone` and `postponeTime`. The existing adapter omits those fields when deciding rename eligibility. Reproduce unsafe eligibility before changing the builder. Do not infer that a mutation preserves an unverified active override.
- The current notification setter reads before writing and after writing, but has no displayed-baseline conflict check. Preserve its same-value no-op and boolean semantics.
- Effective time zone, DST and activation semantics remain unverified. Do not create calendars, activate programs, accept legal terms, or expose a lock/alarm operation from this increment. A reminder condition is not an arm command.

## Task 1: Provider definitions and conflict-safe changes

Files: `core/application/reminders.py`, `core/api/management_queries.py`, `core/api/management_client.py`, `management_services.py`, `services.yaml`, `core/tests/unit/test_management_client.py`, and focused reminder policy tests.

- [x] Reproduce eligibility for an active/unreported reminder override and stale displayed names/preferences using synthetic provider replies. Assert zero mutation requests after rejection.
- [x] Query the official override fields. Require explicit ordinary state for the supported rename form, validate the identifier/name, preserve every supported date/condition/day/time/activation field and reject non-round-trippable definitions.
- [x] Add `reminder_state(installation_id, row) -> str` as a digest of the complete supported definition. Return it alongside eligible `reminder_ref`; accept an optional `expected` digest on the existing rename action and compare it with a fresh definition before any mutation or no-op. Confirm the full new definition after mutation.
- [x] Add an optional exact boolean `expected` to `set_routine_notifications`; compare against the fresh pre-write flag before mutation or no-op. Keep older explicit automation callers compatible when no baseline is supplied.
- [x] Verify missing/false/malformed legal status, duplicate identities, overrides, dates, changed definition, invalid baselines, no-op, provider error and changed readback. Require complete executable coverage for the reminder mutation policy.

## Task 2: Shared family observations

Files: create `core/application/routine_settings_state.py`, its focused unit tests and `routine_settings_results.py`; modify `coordinator.py`, `management_websocket.py`, `core/application/management_view.py` and coverage gates.

- [ ] Add `routine_sources` from current `ManagementContext.supports_routines`, with no provider call. Expose consent as observed `true`, `false` or unknown in relevant list responses.
- [ ] Implement a pure bounded model with one independent five-minute observation per source, hashed installation/panel/session authority, a single pending intent, and fixed unknown/pending/confirmed/unconfirmed/stale states. Its `begin`, `confirm`, `fail`, `view`, `expire` and `next_expiry` methods never query, persist or fabricate provider data.
- [ ] Accept only known projected list fields, exact flag types and bounded nested lists/strings. Keep missing, false, zero, empty and unknown distinct. Remove provider IDs and unexpected fields. Store no raw session token. Preserve each source's original receipt time when another source changes.
- [ ] Route reads, preference changes and supported reminder renames through the coordinator operation/publication locks and current session/permission checks. Reject late or cancelled publication; a failed write must reconcile before another displayed-baseline edit. Close the owned timer/listener on unload.
- [ ] Publish only the bounded administrator projection in the existing local catalog. Do not add a remote request to setup, local refresh or expiry.

## Task 3: Installation-device controls

Files: create `routine_management_entities.py`; extend `button.py`, `switch.py`, translations and focused real HA registry/service tests.

- [ ] Discover one read button per positively entitled family from cached capabilities, preserving the existing installation-device identity/name/area. The original HA caller context reaches the shared administrator action.
- [ ] Add a configuration switch for the provider's legacy failure-only preference. Unknown/pending/stale is nullable and unavailable for a write; a confirmed switch operation carries its exact displayed `expected` flag. Its attributes contain preference receipt metadata, not schedules or contact data.
- [ ] Verify multiple installations, permissions, disabled/missing registry target, changed session, no discovery query, expiry, user overrides, concurrent calls, automation opt-in/intervention and unload cleanup.

## Task 4: Administrator panel

Files: create `frontend/routines.js` and tests; extend `frontend/controller.js`, `frontend/panel.js`, demo fixtures and Node test script.

- [ ] Render explicit separate-family query controls, independently dated current/history results, enabled/disabled/unknown state, literal descriptions, known weekday mapping and unconverted provider dates/time. State that execution belongs to Verisure and that time-zone/next occurrence is unverified.
- [ ] Render observed consent without accepting it. Offer the supported reminder-name form only for a current eligible row with its expected digest and explicit confirmation. Offer the preference edit only for a current boolean baseline. Do not add activation/delete/schedule/door controls.
- [ ] Use synchronous busy admission and the existing public/private action exclusion. Reject stale queued inputs and scope changes, accept only exact successful results plus matching current shared observations, and never retry a write.
- [ ] Require full measured Node policy/controller coverage, then exercise the actual compiled renderer with isolated synthetic transport: each family, empty/unknown/false/zero, legal pending, conflict/failure, literal text, keyboard, mobile, expiry, selection and disconnect.

## Task 5: Reviewable delivery and remaining gates

- [ ] Update the English SDD/catalog and user guide, distinguishing official contract observations, synthetic tests/UI and older household read/no-op evidence. Record live writes, effective time zone, activation, calendars and new native URL acceptance as open.
- [ ] Run pinned HA coverage and critical-module gates, type/lint/architecture/documentation/dependency/distribution, frozen frontend tests/build/licenses, and exact-head CI. Prepare an immutable source runtime archive matching the distribution ZIP and update draft PR #12 toward `develop`.
- [ ] Preserve the current household `d0a9d00`, rollback and latest verified next-source artifact. Retain compact red/green/source/UI/CI evidence, then remove only owned disposable artifacts. Do not claim deployment or full-goal completion.
