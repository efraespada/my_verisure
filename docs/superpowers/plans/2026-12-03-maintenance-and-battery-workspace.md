# Maintenance and battery workspace implementation plan

> **For agentic workers:** Execute inline with `executing-plans`, task by task.
> Preserve the full app-capability goal and the pending d1d0950 household decision.
> That prepared runtime is immutable; subsequent source changes are not covered
> by its deployment approval.

**Goal:** Deliver private maintenance/battery observations and eligible field-visit
management in native Reconfigure and the panel, then extend guided replacement
only after its protection-restoration contract is established.

**Architecture:** Keep pure admission, input policy, observed-baseline comparison
and confirmation separate from fixed provider packets and HA lifetime. Reuse the
entry client, pacing, owner/administrator gates and nominal ordinary OTP. Both
presentations must use the same private application workflow. A slot lookup,
shipment read or UI mount never starts physical replacement or books a visit.

**Tech stack:** Existing Python/HA pinned SDK, contextual pytest coverage, Lit,
pinned ha-ui, Node and an independent compiled Chrome fixture.

## Task 1: Verify separate contracts and scope

- [x] Inspect pinned public lazy 5608/9601/4442 and main 58026/69837/42477/87088/
  27457/73839 without account traffic or app execution. Retain hashes and focused
  source; exclude embedded configuration.
- [x] Separate field `xSAppointmentCapacity`/`xSScheduleAppointment` from DIY
  `xSAppointmentCapacityMaintenance`/`xSScheduleDiyMaintenance`. Route origin,
  not a display label, selects the contract. Cancellation is a separate document.
- [x] Identify the battery state enum, delivery states and rollout-dependent
  presentation, contact/shipment fields and separate order/resend mutations.
- [x] Confirm that `DIYInit` is invoked when the official tutorial component
  mounts and `DIYCheck` is a mutation. HA must require explicit eligible intent;
  neither is background polling. `deviceOK`, accepted check, pending validation
  and protection restored are distinct facts. The last remains unverified.
- [x] Record these contracts, limitations and source identities in English in
  `docs/validation/2026-12-03-maintenance-and-battery-contracts.md`.

## Task 2: Harden the existing appointment boundary before UI

Files: `core/application/maintenance.py`, `core/api/management_client.py`,
`management_services.py`, corresponding core/HA tests and the critical gate.

- [x] Reproduce counterexamples before editing production code: unsupported
  operation passed to the pure intent parser; non-ASCII time digits reaching
  provider lookup; a changed selected visit between observation and submission.
- [x] Bound and validate the supported action, mapping and exact ASCII date/time
  grammar. Preserve the provider's raw slot spelling and explicit confirmation.
- [x] Add an optional `expected_revision` to existing slot/schedule/cancel inputs.
  Existing callers remain valid without it. It is an optimistic local observation
  digest, not a server version, entitlement or atomic precondition.
- [x] Build the digest from the installation, exact private resource identity,
  date/slot, suspension and bounded type/duration metadata, distinguishing missing,
  null, false and zero. Offer it only for an unambiguous actionable resource.
- [x] Compare it against the already required fresh visit read before capacity or
  mutation. Reuse that read; add no redundant query. A stale digest rejects the
  change. Re-read after the one accepted mutation; never replay acceptance.
- [x] Test all new critical executable lines and branches, including malformed
  fields, duplicate identity, eligibility, no-op, changed/missing baseline,
  confirmation and existing service compatibility. Register `maintenance.py`
  in the complete coverage gate rather than weakening a floor.

Task 2 checkpoint: 3,818 complete HA cases, 50 complete critical modules,
5,328 statements/1,854 branches; the new pure policy is 93 statements/38
branches with no exclusions. The nine initial red regressions and subsequent
409-case focused / 109-case HA service acceptance are retained separately.
Mypy 429 files, Node 144 cases/12 complete measured modules, locked bundle,
architecture/docs/lint/dependencies/distribution pass. At that checkpoint Tasks 3–5 remained open;
this boundary checkpoint does not complete the workspace or health family.

## Task 3: Fixed private visit workflow and phase-owned proof

- [x] Introduce typed bounded visit/offer snapshots and an exact-resource intent;
  no addresses, technician URLs, signed media or provider messages in states,
  events, diagnostics, options or ordinary traces.
- [x] Separate list, capacity, preflight, write and authoritative readback packets.
  Ordinary OTP is bound to the exact failed packet. Phone selection is explicit;
  a code field requires send ACK. Native proof ends with intervention.
- [x] Before replaying a challenged write, refresh baseline and offer. A nested
  read challenge drops the entered write code; an accepted write is never retried
  because readback needs SMS or fails. Keep bounded leases, current scope and
  per-entry operation serialization across all authority boundaries.
- [x] Verify conflict, expiry, cancellation, reload and ambiguous-result recovery
  through actual HA REST, plus two installations and automation challenge behavior.

Task 3 acceptance: the read and original save codes are entered in two separate
password fields after their respective ACKs, so the final preflight and write
remain in one call. The extra human-wait counterexample and competing native
view-erasure regression both failed before their fixes. The private visit native/
panel part of Task 4 was also implemented and compiled-browser verified. The
subsequent battery-view acceptance is in `docs/validation/2026-12-03-private-battery-observations.md`;
visit evidence remains in `docs/validation/2026-12-03-private-maintenance-visits.md`.

## Task 4: Native/panel maintenance and private battery observations

Battery execution follows the completed private-visit delivery `1d50463`:

- Pure `protected_batteries.py` owns a nominal five-minute, 64-form read lease,
  bounded immutable task and shipment snapshots, source eligibility (exact integer
  states 1/2/3), unambiguous resource lookup and fixed read request constructors.
  Missing, null, false and zero remain distinct in known scalar fields.
- `protected_batteries_port.py` and `protected_batteries_client.py` expose only
  overview, basic tracking and tracking history plus ordinary acknowledged SMS.
  A new `BATTERY_OVERVIEW` document excludes tutorial steps and media, addresses,
  contact and tracking tokens. Shipment packets have no installation variable;
  their identity must come from the same installation's fresh overview. Basic
  tracking must return the same identity; history has no returned identity.
- `battery_dialogue.py` keeps select/back local and refreshes the source before
  each shipment request, including an SMS replay. If revalidation needs proof,
  discard entered inputs and require two separately acknowledged private codes
  in the same execution. No new mutation, automatic SMS, external navigation,
  order, resend, acceptance, tutorial initialization or protection action exists.
- Coordinator/current-owner admission, entry serialization and fixed transport
  are shared by `batteries_config_flow.py` and the panel REST consumer/view.
  Add explicit menu/catalog flags, ordinal selectors, bounded literal metadata,
  private password fields only after ACK and lifecycle cleanup. A fresh roster
  can revoke shipment eligibility without hiding its readable case status.
- Reproduce failing pure and packet cases before implementation, then cover all
  critical branches and actual HA REST/native scope/permission/concurrency/expiry
  behavior. Use an independent invented fixture for every observed state, missing
  data, duplicate identity, malformed responses, nested SMS and scope loss.
  Verify the exact compiled bundle with keyboard/mobile/light/dark and real TTL.
- Run the pinned full pytest/context gates, Node, type/lint/docs/architecture,
  frozen frontend and ZIP/Git/archive checks before draft publication and CI.
  Keep the immutable pending d1 household candidate unchanged. Retain originals
  and compact receipts before retiring the owned campaign outputs.

- [x] Add explicit eligible local menus, then shared read/select/slot/review/confirm
  forms. Available slots do not create calendar entries or bookings. Do not invent
  a provider timezone, duration unit or technical attendance state.
- [x] Preserve date/slot/status unknowns and distinguish no case from unavailable
  data. Number duplicate aliases locally. Clear private data on close, scope loss,
  unload and real expiry; stale callbacks and foreign flows cannot publish.
- [x] Add private battery task and eligible shipment/history views using the
  observed state/source contract. Do not fetch addresses/contact/tracking tokens
  merely to render progress. External tracking/media require explicit scope and
  validated host/type/expiry; no new origin is authorized by this plan.
- [x] Use independent invented cases for appointments and every battery state.
  Cover keyboard, desktop/mobile, light/dark, literal content, SMS/failures and
  real expiry on the exact compiled bundle.
- [x] Keep order, resend, acceptance, physical DIY start/check, lock calibration
  and protection changes unavailable until their own complete contracts and
  restoration/recovery acceptance exist. Missing household cases do not block
  the independent source/synthetic work above.

## Task 5: Reviewable delivery and deployment

- [x] Update English health SDD/catalog and distinguish public source, isolated
  expression tests, synthetic HA/wire/compiled results and real observations.
- [x] Run full pinned HA/contextual critical coverage, Node, type/lint,
  architecture/docs/dependencies, frozen frontend and distribution gates.
- [ ] Verify an immutable runtime against ZIP/Git, publish the draft toward
  develop and confirm exact-head CI before retaining it as a candidate. Master
  promotion follows review and household deployment acceptance.
- [ ] Retain compact originals, current runtime, rollback and shared SDK. Delete
  explicitly owned disposable outputs only after receipts and protected guards.
- [ ] Household has no active visit/battery case in the last authorized record.
  Request no booking, shipment, physical or protection operation in this synthetic
  campaign. Respect the owner-reserved interior-total alarm and 30-second manual
  provider spacing. Reconcile active workflows instead of restarting them.

Run the pinned interpreter with `-m pytest -c pytest.ini --cov-context=test`, the
repository complete-coverage check and `pnpm --dir frontend test`. Keep the full
goal active while later tasks and any other SDD gates remain open.
