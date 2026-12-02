# Inline protected key alias implementation plan

**Goal:** Let an administrator complete the existing protected key-alias flow inside the installation panel, including explicit masked-phone selection and a private SMS field after acknowledged delivery.

**Architecture:** A separate presentation controller owns one HA reconfiguration flow through `hass.callApi`. It starts with top-level `entry_id`, selects only `key_rename`, and accepts only the three known forms. Existing Python policies remain authoritative for session/resource/change binding, single-use SMS, expiry and provider readback. The panel locks installation and public device actions until completion or cancellation. No new provider contract, Wi-Fi write or household alias cycle is needed for this UI increment.

**Execution:** Inline on the authorized feature branch. Retain the deployed `8ddd3f0` archive and household rollback. Use the existing HA Integration Dev, writing-plans and verification-before-completion workflows. No subagents.

## Task 1: Private flow lifecycle

Files: create `frontend/protected-flow.js` and `frontend/protected-flow.test.js`; modify `frontend/package.json`.

- [x] Write and run failing Node tests: exact private REST start/menu/submit/delete, explicit key/alias confirmation, explicit phone, code only after send ACK, errors without raw bodies, malformed/foreign form rejection, duplicate submissions, cancellation and disconnect during pending responses, bounded expiry and no automatic replay.
- [x] Implement `KeyAliasFlow(request, changed, now)` with `start(entryId)`, `submit(values)`, `cancel()`, `tick()`, `dispose()`. Keep only allowlisted form metadata in presentation state. Never retain submitted values or raw flow replies. Delete owned flows after cancellation/expiry, including late start replies.
- [x] Run `cd frontend && pnpm test` with 100% executable line/branch/function coverage across both controllers. The existing public controller remains unchanged.

## Task 2: Panel forms and synthetic visual acceptance

Files: modify `frontend/panel.js`, `frontend/demo/demo.js`, `frontend/README.md` and the generated integration frontend assets.

- [x] Add the protected alias entry point only when the current selected catalog offers `rename_key`. Render installation-scoped key/alias/confirmation, masked phone and password-type six-digit code forms. Submit `FormData` directly and immediately reset inputs; do not bind private values to reactive state, URLs, storage or WebSocket.
- [x] Disable selection and public controls while a private flow exists. Keep cancellation explicit, show fixed translated errors, clear forms on errors/disconnect/expiry and refresh only the local catalog after completion. Reconfigure remains available as a fallback.
- [x] Extend the isolated demo with a fake private REST transport. Inspect desktop/mobile and keyboard operation against the exact compiled bundle, including no OTP field before SMS ACK, cancellation, failure, no duplicate send and no real network access.

## Task 3: Verification and review

Files: update English catalog/SDDs, user guide and a dated synthetic validation report; preserve separate household evidence.

- [x] Run frozen frontend build/check/tests, full pinned HA coverage, type/lint/architecture/documentation/dependency/distribution gates. Confirm no Python/provider policy changed and existing critical coverage remains complete.
- [x] Commit and push to the draft PR toward `develop`, verify checks on its exact head, and record that the inline UI has synthetic acceptance while the earlier native reconfiguration alias cycle remains the household evidence. Do not claim a new deployment or close APP-9.
- [x] Apply iteration cleanup to task-owned temporary assets while retaining source, concise evidence, the deployed archive and rollback.

Follow-up: `d0a9d00` is now installed with all 188 runtime files verified and no Core restart. Management remains disabled. Its private key-list/cancel acceptance awaits the separately requested temporary enablement approval; no new alias/SMS cycle was performed.
