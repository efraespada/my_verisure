# Shared confirmed device results implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [x]`) syntax for tracking.

**Goal:** Give the panel and native device controls one entry-owned source for pending, confirmed, unknown, expired and failed device settings, with publication ordering that preserves confirmed changes.

**Architecture:** A pure in-memory observation policy binds an intent to its resource, session, action and desired fields. The coordinator owns its lifetime and a single expiry timer, publishes confirmed aliases under the existing publication lock, and reconciles aliases only from actual inventory reads. The catalog projects the same observations; no new provider call or persistence is added.

**Tech stack:** Python 3.14, pinned HA 2026.11.2, pytest, deterministic monotonic clocks, contextual coverage. Work remains inline on the authorized feature branch. This is required panel preparation, not a completed panel delivery or a new household validation.

## Task 1: Pure observation policy

Create `custom_components/my_verisure/core/application/device_management_state.py` and `core/tests/unit/test_device_management_state.py`.

- [x] Write failing tests for the four supported device actions, exact desired/result correspondence, private/extra-field rejection, null read values, stale intent replacement, session change, expiry at 300 seconds, bounded resources, defensive copies, failed/cancelled intent and inventory reconciliation.
- [x] Implement this policy surface:

```python
state = DeviceManagementState()
intent = state.begin(reference, action, desired, session)
state.confirm(intent, result, now=monotonic, observed_at=utc_epoch)
state.fail(intent)
state.view(reference, session, now=monotonic)
state.expire(now=monotonic)
state.next_expiry()
state.reconcile_aliases(snapshot, entry_id, installation_id, session, observed_at=utc_epoch)
state.clear()
```

An intent has a non-repr resource/session/action/desired record. A superseded or foreign-session intent cannot publish. `begin` accepts only public physical-device actions and their exact fields. `confirm` accepts only the validated result shape and checks every requested value. A rejected result leaves its affected fields unconfirmed, without exposing response or desired values. Pending, unconfirmed and expired fields expose `value: None`; a nullable program read exposes `unknown`.

The public field shape is `{state, value, source, observed_at, last_confirmed}`. The optional last-confirmed record retains its separate value/source/time after a failure, unknown read or expiry, without presenting it as current. Sources are fixed strings (`device_program`, `panel_confirmation`, `inventory`). Modes and chime expire after 300 seconds; alias metadata is retained until a newer inventory observation or session/lifecycle change. At most 512 resource records are retained, evicting the oldest record and its pending intent. Only opaque physical references are accepted. Returned dictionaries must not mutate internal state, including nested history.

- [x] Add a pure alias merge helper that copies the target row and its ancestors, preserves all unrelated snapshot data and returns no replacement when the selected installation/resource is absent or ambiguous. It must not change local HA names, labels or areas.
- [x] Require 100% executable line and branch coverage of the new policy.

## Task 2: Coordinator publication and lifetime

Modify `coordinator.py`, create `management_results.py` if timer/publication responsibilities require a separate HA adapter, and extend `tests/test_management_services.py` plus dedicated result tests.

- [x] Begin a device intent after authentication, resource/permission checks and final admission. Notify consumers of pending state. Existing non-device operations and private SMS handling keep their current contracts.
- [x] After repository confirmation, publish the result while holding the existing publication lock and installation operation lock. Advance the shared generation for confirmed writes. A successful alias result updates the matching in-memory inventory row and coordinator listeners. No additional provider read or snapshot file write is needed: the existing persistence projection intentionally excludes device labels/settings.
- [x] On failure or cancellation, mark only the intent's fields unconfirmed. Never replay a mutation or send SMS. On session replacement, clear observations and require reconciliation.
- [x] Add `inventory_observed=False` to `_publish_current_snapshot`; pass true only from the full inventory refresh path. Reconcile alias observations after generation/session guards pass. Alarm-only refreshes must not re-date an old inventory observation or clear independent device settings.
- [x] Expose `management_device_settings(reference)` for both consumers. With no observations it returns an empty mapping and starts no work. Keep one coordinator-owned monotonic expiry timer; expiry notifies local listeners and does not request provider data. Cancel it and clear observations after operations/publications drain during unload.
- [x] Prove a blocked pre-write snapshot cannot replace a confirmed alias, a post-write inventory observation can replace it, delayed intents cannot overwrite newer results, and unload cancels pending work/timers. Cover publisher failure and malformed results without reporting unconfirmed values as confirmed.

## Task 3: Shared catalog and verification

Modify `management_websocket.py`, `tests/test_management_websocket.py`, coverage/distribution scripts and the English foundation/device-settings SDDs.

- [x] Add each device's `settings` projection from the coordinator. Keep administrator, entry, registry and current permission checks. Never expose the session, intent, desired values or deadlines.
- [x] Use deterministic cases for pending and confirmed alias/modes/chime, unknown/expired values and session revocation. Verify the catalog and coordinator expose the same result and that private fields remain absent.
- [x] Add the new policy to complete coverage and required runtime packaging. Run focused tests red/green, the full pinned suite, mypy, critical lint, architecture/docs/dependencies, distribution and contextual coverage.

```bash
TMPDIR=/private/tmp HA_PYTHON=/private/tmp/my-verisure-protected-venv/bin/python make test-ha-2026-11
HA_PYTHON=/private/tmp/my-verisure-protected-venv/bin/python make type-check lint-critical git-check distribution-check
TMPDIR=/private/tmp COVERAGE_FILE=/private/tmp/my-verisure-device-results.coverage HA_PYTHON=/private/tmp/my-verisure-protected-venv/bin/python make coverage
```

The full suite needs permission for its synthetic loopback WebSocket server in this managed sandbox. It does not use household/provider access.

- [x] Record source and synthetic results separately from household deployment. Commit and update the draft PR toward `develop`, verify CI on its exact head, and continue the visual panel/native controls before household deployment and closing the panel delivery. Keep full app parity, protected flows and missing-hardware acceptance in scope.
