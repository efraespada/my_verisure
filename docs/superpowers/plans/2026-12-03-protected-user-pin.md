# Protected installation-user PIN implementation

## Objective and current evidence

Deliver eligible private user/PIN management in native HA Reconfigure and the
My Verisure panel, sharing one application workflow, provider client and current
owner admission. Preserve the existing codeword and key-alias behavior. This
plan is part of the full app-capability goal, not a replacement completion scope.

The December 3 public 3.9.0 main source has SHA256
`08415ec41c6341df5a713a181153dadbf0cda380d3ba50e23f00a30722063b23`.
User detail lazy8956 selects a newer `xSUpdateUserDevices` branch only through
`update_users_devices_rollout`; the other branch uses a different user editor.
Do not silently treat both contracts as interchangeable. HA does not currently
obtain the web Firebase/session rollout state. No additional origin is authorized
by this plan. Static sources establish a four-digit PIN and derived duress code,
separate assignment fields, reference-based status and an explicit users reread.
They do not expose a PIN value in readback or prove authenticated acceptance.

The owner has a pending product question: whether provider-operation confirmation
plus a presence/preservation reread may be presented explicitly as such, or
whether editing stays unavailable until a stronger proof exists. Do not equate
PIN presence with verification of the requested secret. Do not enable a write
surface based on elapsed time or the preselected answer.

## Task 1: Finish operation-specific contracts

- [x] Record exact source identities, caller/flag/owner/panel predicates,
  four-digit/duress policy, update documents, status polling and reread fields.
- [x] Resolve the legacy editor's exact PIN-only patch/status contract separately
  from the positive-rollout modern branch. Determine a supported selection source
  without adding third-party traffic or inferring provider permission from a flag.
  The trusted flow may explicitly use the observed default contract; actual account
  rollout/schema acceptance remains unverified. Reject contradictory dual-tag inputs.
- [ ] Establish a bounded confirmation outcome: an operation reference can prove
  provider completion, while a fresh user read can prove PIN presence and unchanged
  assignments. Neither reveals the actual saved PIN. Record the owner's decision.
- [ ] Keep all evidence anonymous/static or invented unless separately authorized;
  no household PIN query/change, SMS or management toggle belongs to this research.

## Task 2: Pure policy and fixed private provider port

- [x] Bound private user snapshots, preserve unknowns and reject duplicate targets,
  missing assignment identities and unsupported roles before any mutation.
- [x] Match the official PIN rule and derived duress behavior. New PINs and duress
  are one explicitly reviewed intent. Never include assignment removal or contact/access-role/digital-access/tracking
  changes in a PIN-only intent. The default wire input must preserve its fixed
  complete requested baseline while selecting only PIN and duress as changed.
- [x] Bind intent to the original installation/session/panel/protocol/user/baseline.
  Reject changed originals. Do not infer a no-op from an unreadable old PIN.
- [x] Model initial acceptance, reference status, presence/preservation readback,
  ambiguous result and intervention separately. Bound status attempts/deadlines
  and preserve shared request pacing and provider cooldowns.
- [x] Generalize the already verified ordinary OTP mechanism only with nominal
  request typing and exact identity binding. Keep native proof unsupported. Each
  blocked read/preflight/write/status/readback owns its own challenge; no header
  borrowing, automatic resend, mutation replay after acceptance or compensation.
- [x] Require complete executable line/branch coverage for new critical policies
  and constructors, with meaningful malformed/scope/conflict/late/error cases.

## Task 3: HA lifetime, permissions and native flow

- [x] Use current loaded entry, owner, panel/capabilities and selected supported
  protocol; no public service or automated PIN change. Do not add a provider poll.
- [x] Serialize an uninterrupted logical chain with one login and release the lock
  for interactive SMS; recheck every authority boundary on resumption/publication.
- [x] Own a five-minute timer and cleanup listener. Discard roster, intent, PIN,
  duress and OTP on close, cancellation, scope loss, timeout, unload and restart.
- [ ] Native administrator-only Reconfigure offers explicit read/select/change,
  private password fields, derived-duress review, masked phone and acknowledged
  delivery before code input. Explain the exact confirmation level selected above.
  The full native/panel path is prepared and tested with enabled invented fixtures;
  production exposes read/select only until that decision enables changes.
- [x] Exercise actual HA REST permissions, two entries, unchanged runtime/registry,
  every phase, private cleanup and absence from options/states/events/diagnostics.

## Task 4: Panel and independent compiled acceptance

- [x] Route native and panel inputs through the same private HA flow. Preserve
  entry/generation/form-receipt ownership and disable competing actions.
- [x] Render names and presence literally, PIN/duress/codes only privately; reset
  on send, cancellation, selection, disconnect and expiry. No service/WS secrets.
- [x] Use pinned ha-ui components where they fit and an independent invented
  fixture, including duplicate labels, leading zero, unknown presence/assignment,
  phase challenges, accepted/status/readback outcomes and recovery.
- [ ] Verify keyboard, mobile, light/dark, literal rendering, real five-minute
  expiry and console errors. Keep fixture timing distinct from provider latency.

## Task 5: Reviewable delivery and deployment boundary

- [ ] Update English access/protected SDDs, catalog, guide and evidence with static,
  synthetic SDK/UI and actual hardware observations clearly separated.
- [ ] Run appropriate HA/contextual critical coverage, Node, type/lint,
  architecture/docs/dependencies, frozen frontend and distribution checks.
- [ ] Compare an immutable runtime with the validated ZIP. Publish a reviewable
  draft toward develop and verify exact-head CI before promoting its artifact.
- [ ] Retain compact original evidence, latest verified candidate, household
  runtime/rollback and shared SDK; remove only explicitly owned disposable files.
  Persist cleanup totals/guards before deleting any planning manifest.
- [ ] Household remains separately gated: credential entry/change in the browser
  requires owner takeover; enabling sensitive management needs concrete action-time
  confirmation. Preserve the option's prior state, at least 30 seconds between
  real manual provider operations, provider pauses and polling fallback. Interior-
  total arming remains owner-reserved. No merge or household success is implied
  by synthetic acceptance.

## In-progress private operation evidence

The [contract report](../../validation/2026-12-03-user-pin-contracts.md) records
the fixed modern and default constructors, exact-request shared OTP, private
provider port, transport-context guard, entry leases and serialized application
workflow. All **3,566 HA tests** pass; **45 critical modules**, **4,780 statements**
and **1,676 branches** have complete executable coverage. The independent oracles
cover 10,000 PIN candidates and 1,008 default-normalizer combinations, including
252 blocked contradictory baselines. Private native/panel reads and prepared
change/review/SMS/status/readback presentation now have synthetic acceptance;
production changes stay disabled. The [form report](../../validation/2026-12-03-private-user-pin-forms.md)
records separate SDK/REST, compiled consumer and household boundaries. The owner's
confirmation-level choice, actual change enablement/schema/rollout acceptance,
eligible household hardware and equivalent provider timings remain required.
