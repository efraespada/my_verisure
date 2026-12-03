# Private trusted-terminal inventory implementation plan

> **For agentic workers:** Execute inline with `executing-plans`, task by task.
> The existing persistent goal authorizes implementation and reviewable drafts;
> household sensitive reads and deployment retain their separate action-time gates.

**Goal:** Deliver an on-demand private terminal roster in native HA Reconfigure
and the My Verisure panel with identical current administrator/owner admission.

**Architecture:** Pure application types own bounded provider data, registered
five-minute leases and nominal request-bound ordinary OTP. A fixed read-only
provider port uses the existing paced management transport and per-entry client.
Native and panel use one HA private flow; no terminal inventory enters ordinary
states, services, options, diagnostics or automatic polling.

**Tech stack:** Python 3.14, pinned HA/pytest-homeassistant 2026.11.2, pytest
contextual branch coverage, Lit, pinned ha-ui, Node and the compiled Chrome fixture.

## Evidence and boundaries

[Public contracts](../../validation/2026-12-03-password-and-trusted-terminal-contracts.md)
establish service 93 and `xSGetTrustedDevices(numinst)` with the full roster fields.
Date format/timezone, raw status semantics, authenticated challenges and native
proof remain unverified. Retain bounded literal primitive values and unknowns;
never infer trust from dates, display filtering or the HA transport UUID.

No enrollment, deletion, alias mutation, pending-grant query/acceptance or biometric
change belongs to this read delivery. Unsupported proof ends with intervention.
The pending PIN decision stays independent. The household management option stays
at its last verified disabled state; this plan makes no household request.

## Task 1: Pure bounded inventory and request authority

Files: create `core/application/trusted_terminals.py` and its unit test under
`custom_components/my_verisure/`.

- [x] Write and run failing tests for `TerminalRoster.parse`, `TerminalAuthority`,
  `TerminalScope`, `TerminalRequest` and nominal `TerminalVerification`.
- [x] Implement service-93 admission through typed owner contexts, printable
  installation/panel/capability/session binding, exact monotonic expiry, at most
  64 registered forms, cancellation/restart invalidation and no retained session.
- [x] Parse at most 256 records and 1 MiB, require unique nonempty UUIDs, preserve
  duplicate/empty aliases, null collection versus empty collection and unknown
  metadata. Bound strings at 128 code points and finite numeric primitives at
  the JSON-safe integer range. Reject nested/malformed fields with generic errors.
- [x] Keep provider identity private. Preserve status/biometric/date primitives
  without interpreting entitlement, calendar expiry or current-device identity.
- [x] Reject forged, replaced, cancelled, wrong-entry/session/context and expired
  leases. SMS admits only this request class and exact request identity.
- [x] Run focused tests with complete executable line/branch coverage. Cover
  leading-zero and 6–8 ASCII OTP, missing ACK, wrong/borrowed proof, one send,
  late response, cancellation and closed material using the shared OTP policy.

## Task 2: Fixed private provider adapter and entry admission

Files: create `core/application/trusted_terminals_port.py`,
`core/api/trusted_terminals_client.py` and `core/application/terminal_dialogue.py`;
extend `core/api/management_queries.py`, `core/api/management_client.py`,
`core/dependency_injection/module.py` and `coordinator.py`. Each has focused
unit or HA admission tests.

- [x] Establish red tests for the exact read projection and request/send/verify
  phases. The read document selects `res devices { uuid alias name brand OSVersion
  status biometric timeStampLastAccess authorizationDate expirationDate }` and
  has no mutation, operator, device ID, pending authorization or trust parameters.
- [x] Admit only ordinary operation-specific OTP metadata. Do not send SMS until
  explicit choice; require `xSSendOtp.res = OK` before private code entry.
  A verification replays only the original blocked read once. Native proof,
  malformed errors and replay challenges terminate generically without fallback.
- [x] Check the actual wire token/context independently, preserve the provider's
  shared pacing/cooldown and bound the deadline. No automatic retry or login loop.
- [x] Serialize each uninterrupted read/send/verify step with one login and release
  the lock for human input. Guard before transport, after pacing/response and at
  delivery. Authentication, cooldown and cancellation retain their domain errors;
  other failures cannot publish provider messages or private payloads.
- [x] Verify entry-scoped DI identity and actual ManagementClient wire contracts.
  HA tests cover stale/disabled/non-owner/replaced runtime, scope/session loss,
  busy/reentrant/late operations, lock release and unchanged ordinary data.

## Task 3: One private native flow and panel consumer

Files: create `trusted_terminals_config_flow.py`, `frontend/terminals-flow.js`,
`frontend/terminals-view.js` and tests; extend `config_flow.py`, management catalog,
`frontend/panel.js`, translations and the independent demo fixture.

- [x] Add local menus only after current positive service/owner/management gates.
  Opening a menu makes no provider request. Explicit read opens a scope and roster.
- [x] Select by a local numbered index, never a provider UUID. Render selected
  alias/model/OS/status/biometric/raw dates literally, with null, empty, zero and
  false distinct. Do not hide undated rows or announce calendar/trust conclusions.
- [x] Own a timer, entry/coordinator listeners and close/remove cleanup. Drop
  roster, selection and proof on cancellation, deadline, scope loss, unload,
  replacement or late response; repeated notifications are harmless.
- [x] Native REST is administrator-only. Both surfaces share this handler, masked
  choices and password code fields after ACK; add no ordinary terminal service.
- [x] Use the shared private REST lifetime, exact step/schema validation, receipt
  ownership, published-catalog revocation and competing-action guards. Preserve
  other integrations' flows. Clear the DOM before awaiting a submitted response.
- [x] Cover actual HA REST permissions, two entries, phase-specific ACK, unknown/
  empty/malformed rosters and absence from states/events/options/logs/diagnostics.
  Node policy/controller coverage must be complete, including hostile labels.
- [x] Build with frozen dependencies. Exercise the exact compiled bundle through
  independent invented responses in Chrome: keyboard, 390 px light/dark, literal
  unknown/duplicate values, SMS, failures, cancellation, revocation and a real
  five-minute expiry. Retain only synthetic images and compact original evidence.

## Task 4: Reviewable delivery and release gates

- [x] Register new critical policies/adapters/flow modules in the complete coverage
  gate. Run the full pinned HA/contextual suite, Node, type/lint, architecture,
  documentation, dependencies, frozen bundle and distribution checks.
- [x] Update English SDD/catalog and distinguish static, synthetic and household
  evidence. Provider/app latency remains unmeasured until equivalent live phases
  can be observed; fixture delay or a public download is not that comparison.
- [ ] Compare an immutable runtime to the validated ZIP. Publish the draft toward
  develop and verify exact-head CI before retaining it as the latest candidate.
  Promotion toward master still follows review and deployment acceptance.
- [ ] Retain source/SDK, compact evidence, latest candidate and household rollback;
  remove explicit owned disposable artifacts after durable receipts and guard checks.
- [ ] Household validation requires a concrete reviewed build and action-time
  authorization for private account access/temporary management. Preserve the prior
  option, at least 30 seconds between real manual provider operations, provider
  pauses and polling fallback. Interior-total arming remains owner-reserved.

Validation commands use `/private/tmp/my-verisure-protected-venv/bin/python -m
pytest -c pytest.ini` with `--cov-context=test`, and `pnpm --dir frontend test`
plus the repository gates. Complete policy coverage does not establish a provider
schema, live grant, date interpretation or household deployment. Keep the full
app-capability goal active while these or other SDD requirements remain open.

Runtime checkpoint: `d1d0950`, 3,697 HA tests, 144 Node tests and all 49 critical
modules complete; seven CI checks passed. Both private presentations and exact
final-bundle real expiry are verified synthetically. Household preparation now
has a verified 222-file incoming stage and an active-source backup matching the
188-file `d0a9d00`. Activation, temporary management and private service-93 read
remain owner-gated; the later documentation-head CI and cleanup are retained in
the owning receipt. The full capability goal and independent credential gates
remain open.
