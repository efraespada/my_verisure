# Comfort and outdoor weather panel implementation plan

**Goal:** Expose the existing on-demand Comfort read in the installation panel, separating indoor device observations from outdoor forecast and preserving unknown, expired and failed-read states.

**Architecture:** Extend the public panel controller's existing single-operation lock and scoped service transport. A pure `frontend/comfort.js` projection accepts only the known response and projects bounded, finite readings; raw provider replies are never retained. The renderer uses the existing pinned ha-ui cards. Existing backend permissions and request pacing remain authoritative. No new mutation, polling request, automatic read or weather entity is introduced.

**Evidence:** The retained official public Comfort module matches SHA256 `e0f82d774e17249bb6ac5040744142010cd9b3610c45b8fa026f589fcee9cd6e`. Its separate device and forecast builders both format temperature as °C and humidity as %. A query receipt timestamp is not a sensor measurement timestamp. Household Confort devices remain unestablished; forecast-only acceptance is already documented. Do not infer HA areas from the provider's weather locality.

**Execution:** Inline on `feature/app-capability-implementation`; no subagents. The current household inline-key read test is separately awaiting temporary-management permission. This work does not depend on that approval and sends no household provider request.

## Task 1: Bounded observation and scoped transport

Files: create `frontend/comfort.js` and `frontend/comfort.test.js`; modify `frontend/controller.js`, `frontend/controller.test.js` and `frontend/package.json`.

- [x] Add failing tests for `normalizeComfort(response)`: forecast-only and indoor cases, finite numbers including zero, missing/invalid readings, no-data responses, list bounds, field allowlisting and independent device/weather sections. Indoor aliases are transient display labels, never HA-area identities.
- [x] Add `PanelController.readComfort()` using only `call_service/get_comfort` with the selected `config_entry_id` and `return_response: true`. Reuse busy, permission and loading checks; do not retry. Reconcile the local catalog before publishing the response, and reject changed selection or permissions. `comfortObservation()` exposes current values for five monotonic minutes and separately dated history after failure/expiry. Selection/disconnect clears observations.
- [x] Run the Node tests red/green and retain 100% executable line/branch/function coverage across all imported controllers and projections.

## Task 2: Product cards and synthetic rendering

Files: modify `frontend/panel.js`, `frontend/demo/demo.js`, `frontend/README.md` and the generated integration frontend assets.

- [x] Render an explicit entitled Comfort read button. Show indoor devices and outdoor weather as separate sections, correct °C/% units, unknown values and query receipt time. Preserve an explicit empty-device observation and distinguish unavailable data from an empty list. Do not display or guess weather locality, air-quality meaning or device measurement age.
- [x] Preserve the shared public/private operation lock, explicit installation selection, no automatic provider reads and cleanup on disconnect. Add a synthetic forecast-only fixture and a distinct non-empty indoor fixture; include failure and revocation behavior.
- [x] Inspect the compiled consumer in desktop/mobile layouts and keyboard, verify separate sources, zero/unknown/stale/error presentation, no duplicate read and no private-flow overlap. Reset temporary browser overrides and stop the isolated server.

## Task 3: Verification and review

- [x] Update English catalog/SDDs and a dated report separating official asset, synthetic UI/transport, existing household forecast evidence and unverified indoor hardware.
- [ ] Run pinned HA coverage, full quality gates and frozen frontend build/check/tests. Commit and push a reviewable update to the draft PR toward `develop`, verify its exact reported checks, prepare the artifact and retain the current household rollback. Keep the overall goal and broader capability gates open.
- [ ] Apply task-owned iteration cleanup after preserving concise evidence, current source and the minimum next deployment state.
