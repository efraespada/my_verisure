# Protected codewords implementation plan

> Execute inline in the existing authorized feature branch. Follow the writing-plans,
> Python testing and verification-before-completion workflows. Preserve the active
> household, rollback and pending d0a9d00 key-list-only question.

**Goal:** Add an interactive private installation-codeword read/edit flow to the
My Verisure panel and native Reconfigure menu, with operation-specific SMS,
single-use authority, conflict detection and confirmed readback.

**Architecture:** A pure application policy owns private snapshots, exact edits,
scope/freshness and per-request OTP authority. A fixed provider adapter owns
transport under the existing operation lock/request pacing. An entry-owned HA
config-flow adapter owns the private lifetime and timer. Both UI surfaces use
the same administrator-only REST flow; codewords never enter the catalog,
entity state, ordinary services, event arguments, diagnostics or persistence.

**Stack:** Python 3.14.6; HA/pytest-homeassistant 2026.11.2; Node 24, pnpm 10.34.0,
Lit and ha-ui `0.1.0-next.5`.

## Task 1: Official evidence and boundaries

- [x] Verify the unauthenticated loader still selects main `92db4f09`, SHA256
  `08415ec41c6341df5a713a181153dadbf0cda380d3ba50e23f00a30722063b23`.
  Derive lazy JS hashes from the loader's `.u` map, independently of CSS hashes.
- [x] Trace `/codeword` to chunk `7211.fd0d6050`, module 77211 and document module
  91427. It selects `xSCodeWords { securitas customer coercion wordsKO }` and
  mutates one `CodeWordsInput` field through `xSUpdateCodeWords`, optional
  operator for staff sessions. HA owner operations supply no operator.
- [x] Record service `INSTWORDS = 404`, ASCII letters 2–20, uppercase conversion,
  rejection of an existing word and the country-dependent coercion card. The
  integration currently authenticates with country ES; do not infer other countries.
- [x] Inspect main module 9997: security metadata belongs to the blocked operation;
  only that operation receives its serialized `security` header. Code `10001`
  opens verification; wrong/expired/exhausted codes remain separate. The mock
  demonstration in that module is not an authenticated provider exchange.
- [x] Trace the actual shared OTP dialog's send document and OTP/OTP-device/
  biometric distinctions before enabling any new send. Implement only proven
  SMS metadata; unsupported authorization terminates with official-app guidance.
  Main module 99547 sends `xSSendOtp(recordId, otpHash)` and exposes code entry
  only after `res = OK`. Ordinary input replays the blocked request with its
  security header; the distinct auto-generated path calls `xSCheckOtp`.
- [x] Keep `xSResetPass` (installation/current-user password and logout),
  `xSSendChangePassword` (personal-account scope), partitioned device/PIN patches
  and trusted-terminal enrollment/revocation separate. Their static sources are
  evidence for later flows, not permission to reuse a codeword grant.

## Task 2: Pure private policy and counterexamples

Create `core/application/protected_codewords.py` and
`core/tests/unit/test_protected_codewords.py`.

- [x] Add failing tests for bounded private snapshots, ASCII normalization,
  single-field mutation construction, preserved other words, same-value no-op,
  duplicate-word rejection and stale baseline conflict. Example:

  ```python
  original = CodewordsSnapshot.parse({
      "securitas": "ALPHA", "customer": "BRAVO", "coercion": "CHARLIE", "wordsKO": "",
  })
  edit = CodewordEdit.prepare(original, "customer", "delta")
  assert edit.mutation_input(original) == {"customer": "DELTA"}
  assert edit.confirmed(CodewordsSnapshot.parse({
      "securitas": "ALPHA", "customer": "DELTA", "coercion": "CHARLIE", "wordsKO": "",
  })) is True
  ```
- [x] Bind authority to installation, panel, capabilities, active service,
  session, five-minute monotonic deadline and entry-owned revision. Reject
  malformed/bool/nonfinite clocks and revisions. Scope loss closes the form.
- [x] Bind each challenge to the exact read/preflight/write/readback request;
  use only masked provider-offered choices, one consumed send, acknowledged
  delivery and one consumed verification. A code is returned to the adapter,
  never retained in the model. Wrong local format does not send anything.
- [x] Measure every executable line and branch, including duplicate/malformed
  destinations, oversized private material, replay, expiry, cancellation and
  cross-session/request/change substitution. Use invented words only.

## Task 3: Fixed provider dialogue

Create `core/api/protected_codewords_client.py`; extend fixed documents,
management action/availability/admission and the coordinator's private port.

- [x] Read only the fixed four fields. Accept a complete projection without
  inventing a `res` field on a root that does not select one. Parse only the
  exact failed root and validated action-specific security metadata.
- [x] Every private request rechecks scope before transport and publication,
  including after shared pacing. Mutations never enter ordinary services or
  opted-in automation. Unsupported verification sends zero SMS.
- [x] For an edit, reconcile a fresh original before writing; reject conflict,
  skip no-op and submit one field. On an eligible blocked request, offer its
  separate challenge; never borrow a previous root's OTP header.
- [x] Verify the selected word and unchanged others through a new query. If
  readback itself needs verification, keep the already-written outcome and
  offer a readback-only challenge; never replay the mutation. On ambiguity,
  end with reconciliation required rather than automatic retry/compensation.
- [x] Test fixed request counts, every phase, challenges, cancellation/session
  loss, timeouts, preserved settings, invalid replies and recovery.

## Task 4: Private HA lifetime and native menu

Create `codewords_config_flow.py` and actual HA tests; extend `config_flow.py`
and English/Spanish translations.

- [x] Administrator-only Reconfigure offers a private entry when management,
  fresh owner context, known panel and service 404 are positive. Opening the
  menu sends no provider request. Explicit read/edit is separately selected.
- [x] Own one five-minute timer and entry-unload listener. Closing, permission
  loss, disconnect, expiry and cancellation discard words, intent and OTP.
- [x] Use private password selectors, exact field schemas and a separate
  confirmation. Show destination choices before SMS, code input only after
  delivery acknowledgement and success only after matching readback.
- [x] Exercise real REST admin denial, two entries, unchanged registry identity,
  no secret in options/data/states/events/diagnostics and cleanup of every phase.

## Task 5: Panel and compiled UI

Create `frontend/codewords-flow.js` and tests; extend panel/private presentation
and an independent invented demo transport.

- [x] Use existing private REST endpoints and entry-specific flow ownership.
  Never place words or OTP in WebSocket service data or public controller state.
- [x] Render read values and inputs only in the private form; clear DOM inputs
  on send, hide, cancellation, timeout, selection and disconnect. Literal text
  creates no markup. Exclude other commands while the private form is active.
- [x] Verify exact menu/schema/step transitions, masked choices, acknowledged
  delivery, one submission, late responses and post-write/readback-only outcome.
- [x] Require full measured Node policy/controller coverage, build/licenses and
  a compiled synthetic Chrome campaign with keyboard, mobile, expiry and
  failure/recovery. Record fixture timing separately from provider latency.

## Task 6: Review, evidence and household gate

- [ ] Update the protected-administration SDD/catalog and management guide in
  English evidence with official/synthetic/live boundaries kept distinct.
- [ ] Run pinned HA coverage/critical, mypy, critical lint, architecture/docs,
  dependencies, frozen frontend and distribution gates. Compare an immutable
  runtime archive with the validated ZIP. Publish draft PR #12 toward develop
  and verify exact-head CI before promoting any source candidate.
- [ ] Retain compact original contract/diagnostic/SDK/UI/CI evidence, current
  household and rollback, then delete only explicit owned scratch. Save cleanup
  guard metadata and totals before deleting its plan.
- [ ] Household credentials have not been queried or changed by this research.
  Live account-sensitive inspection and changed-word acceptance require their
  concrete action-time authorization. Preserve at least 30 seconds between
  manual provider operations and honor longer pauses. Interior-total stays
  owner-reserved; the existing key-list question does not cover this flow.

## Verified backend checkpoint

The first source checkpoint implements the private application policy, fixed
request/SMS/replay transport and HA admission. The complete pinned suite passed
3,145 tests in 53.52 seconds; all 35 critical modules measured complete executable
lines/branches (3,444 statements, 1,210 branches). Mypy passed 395 files. This is
not an interactive codeword delivery: the menu, catalog and compiled panel do
not advertise codewords yet. Tasks 3–5 retain preflight/readback orchestration,
private forms and UI acceptance as required next work. Publication/archive/CI
and cleanup identities belong to the owning compact delivery receipt. Household
inspection and changed-word acceptance remain separately unauthorized.

## Interactive source increment

Tasks 3–5 now have application, actual HA/REST and compiled synthetic Chrome
acceptance in [the forms report](../../validation/2026-12-03-private-codeword-forms.md).
The full suite passed 3,208 cases in 60.05 seconds, 37 critical modules
(3,760 statements/1,322 branches) measured complete coverage, mypy passed
399 files and 121 Node cases across nine modules measured complete coverage.
Provider challenge concurrency, atomicity, live credential acceptance and native
HA frontend DOM erasure remain explicit limits, rather than synthetic claims.
