# Private Wi-Fi Surfaces Implementation Plan

> **Execution:** Inline in this session on `feature/app-capability-implementation`; use the established executing-plans checkpoints. Preserve the existing household runtime and pending key-list-only approval. No household network change or management enablement is part of this source campaign.

**Goal:** Complete the existing Wi-Fi contract's private panel and native-device access, with current-session binding, single-use changes, expiry, explicit reads and verified provider results.

**Architecture:** Keep `WifiNetwork` and the existing provider mapping/readback authoritative. Put a bounded, credential-free form lease in `core/application/wifi_form.py`; the HA coordinator validates it under the operation lock after authentication and context refresh. A focused config-flow adapter owns private forms and timers. The panel consumes only HA's private REST transport; no SSID/password entity or attribute is created. The existing installation device links to the entry-scoped administrator panel using HA's supported internal configuration URL, so both entry points reach the same actions and permission gates.

**Tech stack:** Python 3.14, pinned HA 2026.11.2 harness, probatio, Node 24, pnpm 10.34.0 and pinned ha-ui card/button components.

## Evidence and bounds

- Household evidence covers an SSID read and opening/cancelling the native password form, without a write. FAST/CU setter/readback cases are synthetic. A reversible household network fixture is not established.
- The current form checks management at submission but has no open-session lease or deadline. Reproduce session replacement, expiry, permission loss and malformed confirmation before extending it.
- The pinned HA registry accepts `homeassistant://` configuration URLs. Its device-page consumer resolves them to same-origin paths and does not open an external window. Preserve native integration Configure/options.
- Keep WPA2/manual-entry support distinct from unverified open-network, QR, scanning, signal and Wi-Fi sensing variants. Keep all existing alarm restrictions and polling fallback.

## Task 1: Bound the existing private form

Files: create `core/application/wifi_form.py`, `core/tests/unit/test_wifi_form.py` and focused `tests/test_wifi_config_flow.py`; modify `coordinator.py`, `config_flow.py` and the existing Wi-Fi service tests.

- [x] Reproduce stale-session submission and malformed repository confirmation in HA, and add pure lease boundary cases. Use synthetic SSID/passphrase values only.
- [x] Implement an immutable, `repr=False` `WifiFormScope.open(context, session, now)` lease. Hash installation/panel/session identity, validate supported owner capability, positive bounded session and finite monotonic time, and expire strictly at 300 seconds. `require(context, session, now)` rejects changed identity, permission or deadline using fixed errors.
- [x] Have the native flow acquire one lease on first open, retain its original deadline across input errors, consume it before a confirmed submission and clean its owned timer on abort/remove. Never keep a submitted `WifiNetwork` in flow fields. Password input remains `TextSelectorType.PASSWORD`.
- [x] Pass the lease as a trusted coordinator keyword for private Wi-Fi writes. After login/context refresh and immediately before repository dispatch, require the same scope under the existing operation lock. A lost session cannot silently rebind an old form. Require exactly `{"confirmed": true}` before presenting success; an ambiguous result ends the flow without replay.
- [x] Verify missing/disabled/stale/foreign/unloaded entries, owner/service revocation, expired form, invalid input, duplicate submission, cancellation and unload. Measure complete executable line/branch coverage for the new pure policy and adapter.

## Task 2: Explicit private reads and presentation

Files: extend the focused Wi-Fi flow adapter and `config_flow.py`; add `frontend/wifi-flow.js`, its Node tests and panel renderer/demo changes; update strings/translations.

- [x] Offer supported Wi-Fi read/change choices from positive current capabilities. Read only on an explicit selected action. Return bounded SSID display through the private form response, never the public catalog, entity state, logs or persisted entry settings. A read receipt is not a measurement of connection quality.
- [x] Add an embedded Wi-Fi controller over private REST flow creation/configuration/deletion. Bind explicit entry and owned flow ID, accept only the known menu/form schema, acquire busy synchronously, use a conservative five-minute local deadline and discard submitted credentials immediately. Late replies cannot reopen a cancelled/disconnected/expired form. No network write, SMS or read is retried.
- [x] Render explicit read/change controls, a password-type credential field and a connection-interruption confirmation with pinned ha-ui cards/buttons. Disable other public/private actions and installation switching while the form is open. Success requires the backend's specific Wi-Fi readback result.
- [x] Test malformed handlers/steps/IDs/schema/results, unexpected secrets, empty/zero/missing fields, duplicate clicks, expiry, late replies, deletion failure and scope revocation. Require 100% measured Node policy/controller lines, branches and functions; verify the compiled renderer separately.

## Task 3: Native device access and parity

Files: `device.py`, a pure entry-link helper if needed, `frontend/controller.js`/panel routing and real HA registry/UI tests.

- [x] Set the existing installation device's internal configuration URL to the administrator panel with only a bounded URL-encoded config-entry ID. Preserve device/entity identities, names and areas. Keep physical-device URLs and native Configure/options behavior scoped appropriately.
- [x] Resolve a supplied entry explicitly without falling back to another installation. Opening the link performs local catalog reads only; it neither enables management nor starts a provider operation. The same private Wi-Fi controls and current permission gates are used after navigation.
- [x] Verify registry serialization, multiple installations, special-character/invalid entry IDs, stale/removed selection, permission denial and unchanged customizations. Exercise the exact compiled bundle's desktop/mobile/keyboard, private-form exclusion, failure and disconnect cleanup with synthetic transport.

## Task 4: Reviewable delivery

- [x] Update the English SDD/catalog and distinguish official observations, prior household reads, synthetic source/UI acceptance and absent live network-write acceptance.
- [ ] Run pinned HA coverage, all critical gates, mypy/lint/architecture/documentation/dependency/distribution, frozen frontend tests/build/license checks and exact-head CI. Prepare a source/runtime archive and update the draft PR toward `develop`; no merge or promotion claim is made before the broader review/deployment gates.
- [ ] Retain the current household `d0a9d00`, its rollback and the latest verified next-source archive until replaced. Remove only task-owned scratch outputs after compact receipts preserve assertions, failures, source identities and limits.
