# Embedded protected key alias: synthetic acceptance

Date: 2026-12-02. Branch: `feature/app-capability-implementation`.

## Scope and evidence boundaries

The product panel now embeds the existing HA private reconfiguration flow for
renaming a key or remote. No provider contract, critical Python policy or
mutation builder changed. During this synthetic campaign the household remained on `8ddd3f0`, with
management disabled and empty automation grants. The subsequent verified
`d0a9d00` frontend-only update is recorded separately in the
[household rollout](2026-12-02-inline-key-alias-ha.md). This increment made no household read,
write, SMS, alarm, camera or lock operation. The earlier
[native reconfiguration alias cycle](2026-12-02-protected-key-alias-ha.md)
remains the live SMS/write evidence. The supplied welcome-screen weather crop
remains an outdoor forecast observation, as documented in
[hardware readiness](2026-12-02-connected-hardware-readiness.md).

## Transport and private lifecycle

`KeyAliasFlow` starts `POST /api/config/config_entries/flow` with `handler` and
top-level `entry_id`. HA 2026.11.2 derives the reconfiguration context from that
field. The controller chooses only `key_rename` from the existing menu and
accepts only its key, phone and verify forms. It validates flow identity, handler,
step transition, bounded option lists and password-type verification schema.
Phone labels must be masked. Unknown responses become fixed safe messages.

All submissions use `hass.callApi`; no secret is sent through WebSocket or placed
in URLs, reactive controller state, storage, attributes or diagnostics. Forms
require an explicit key, alias confirmation and phone selection. Inputs are
reset immediately after submission. The code form appears only after the send
request returns the backend verification step, which requires SMS acknowledgement.
Success is the existing backend's readback-confirmed alias result.

Installation selection, public controls and local view refresh are disabled
while the flow is open. Busy is acquired synchronously before awaiting a submit,
preventing duplicate clicks from entering transport. Cancellation, disconnect
and a conservative five-minute monotonic deadline clear metadata and attempt
DELETE for only the owned flow. Late start responses are also cleaned up; late
menu/submit responses cannot reopen forms. Failed cleanup does not replay a
mutation or SMS. A submitted remote change cannot be undone by closing a form.

## Synthetic observations

The exact compiled product consumer was inspected in Chrome using an isolated
loopback demo with no HA/provider connection:

- An explicit key and alias led to two masked phone choices and zero code fields.
- Choosing a destination and submitting once produced one synthetic SMS and a
  password-type code field after acknowledgement. Enter submitted the code;
  confirmed completion removed all private fields and unlocked selection.
- Simulated send failure removed the form, showed a fixed unconfirmed message,
  offered no code field and made no automatic resend.
- Desktop and a 390 × 844 dark-theme mobile viewport remained usable, with no
  horizontal overflow. Tab reached the alias, checkbox and submit controls;
  Space and Enter advanced to phone selection. Closing and reopening cleared
  both alias and key selection. The temporary viewport was reset.
- The console sample contained zero errors or warnings. The demo tab was closed
  and its loopback server stopped after inspection.

The real pinned HA REST harness, with synthetic provider responses, covers
serialized menu/key/phone/password-code forms, confirmed completion, failed SMS,
DELETE cleanup and HTTP 401 administrator denial for an authenticated read-only
account (whose ordinary API read succeeds). The frontend controller
tests cover the same lifecycle plus malformed/foreign responses, duplicate
submissions, expiry, cancellation and pending-response recovery. Verification
results and exact-head CI are recorded in the delivery commit/PR.

## Local verification

- `make coverage HA_PYTHON=/private/tmp/my-verisure-protected-venv/bin/python`:
  2,279 passed; notification complete-coverage and project baseline/critical-module
  gates passed. No provider policy or builder changed.
- `cd frontend && pnpm test`: 31 passed, with 100% executable line, branch and
  function coverage for both public and private controllers.
- `pnpm build` and `pnpm check`: compiled sources and locked third-party notices
  match. The existing pinned ha-ui consumer is reused.
- Complete mypy, critical lint, architecture, documentation, dependency and
  installable-distribution gates passed.

The first local full run also exposed an existing test expectation comparing a
canonical safe path to a lexical macOS `/var` temporary path. The assertion now
resolves its expected path, preserving the FileManager's symlink-safe behavior.
This changes only the test; no filesystem policy was relaxed.

## Remaining acceptance

The embedded UI is now installed in household HA. Loading its private key list
and cancelling still await temporary-management approval; no new alias/SMS cycle
has been performed. Wi-Fi
continues through native Reconfigure. PIN, codeword, password and terminal flows
require their own official contracts. Broader APP-9, writable-device eligibility,
open-tab latest-timestamp acceptance and comparable official-app timing remain
open. No claim is made that this increment closes those gates.
