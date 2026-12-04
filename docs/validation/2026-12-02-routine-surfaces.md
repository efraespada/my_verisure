# Routine observations, native controls and administrator forms

Date: 2026-12-02. Branch: `feature/app-capability-implementation`.

This is a source candidate for draft PR [#12](https://github.com/efraespada/my_verisure/pull/12)
toward `develop`, following the [contract guards](2026-12-02-routine-contract-guards.md)
and [implementation plan](../superpowers/plans/2026-12-02-routine-management-surfaces.md).
It is not a household deployment or full scheduling acceptance. The last verified
household remains `d0a9d00`, management disabled. Its separate key-list-only
permission request remains pending. No household query, SMS, consent acceptance,
schedule activation, alarm command or lock operation was performed in this campaign.

## Official observations and bounded behavior

The public modules and hashes in the prerequisite report establish four distinct
sources, the failure-only notification preference, Monday-to-Sunday weekday bits
and ordinary reminder fields. This campaign uses those retained public contracts;
it makes no new authenticated official-app observation. Effective time zone, DST,
next occurrence, schedule activation and interactive routine SMS remain unverified.
Conéctame scheduling is separate from native geofencing and personal protection.

The provider adapter now preserves string weekday bits and exact known booleans,
and reports consent as true, false or unknown without accepting terms. A producer
to application-model test reproduces and fixes the omitted weekday field, so the
ordinary reminder edit reaches the UI with the complete supported definition.

The pure model retains a maximum of 256 projected rows per family and bounded
nested fields. It strips provider IDs and unexpected fields, hashes scope rather
than retaining a raw session, and keeps independent five-minute observations for
each source, preference and verified name change. UUID instance identity and
advancing receipts distinguish a new result from an older cache. Unknown, false,
zero, empty and missing differ. Scope/authority changes discard data and pending
intents. One owned HA timer expires observations without polling or persistence.

The same serialized service handler serves panel and native controls, checks
current entry/session/role/services around dispatch/publication and rejects late
or cancelled results. Native read buttons discover only cached positive family
grants. A nullable configuration switch sends its exact displayed preference.
Device identity, user names and areas stay attached to the existing installation.
Schedule definitions never enter HA entity states or recorder attributes.

The panel renders separate source reads and dated history with literal text,
known weekdays and unconverted provider dates/time. Its ordinary reminder form
requires positive consent, eligible current reference/digest and explicit name-only
confirmation. Pending, stale or unknown observations offer no edit. Preference
changes do not re-date a schedule collection. A verified rename publishes a
separate change receipt and invalidates the collection without adding a remote
query; another row edit requires another explicit read. No failed write is retried.
Private key/Wi-Fi forms exclude routine actions, including queued DOM actions.
Selection, disconnect and local expiry discard drafts/eligibility.

An automation write requires its exact action opt-in. A recognized challenge
returns intervention required without SMS or retry. Routine-specific interactive
verification is not proven, so both surfaces guide the owner to the official app.
Fresh pre-write checks detect changes since the displayed baseline, but the
official mutation has no verified atomic version precondition. An external edit
inside the pre-read/write window is an unresolved race; post-read verifies the
result and the entry lock serializes internal operations.

## Executed synthetic and SDK verification

The complete pinned HA Core/pytest-homeassistant 2026.11.2 suite passed **2,788
tests in 46.63 seconds**, including notification and project coverage gates.
All **29 critical Python modules** measured 100% executable lines and branches
(2,602 statements, 938 branches). This includes the new pure model, HA wrapper,
native controls and existing mutation builder. Type checking passed 378 files;
critical lint, architecture, documentation and dependency checks passed.

New cases cover independent receipt times, malformed fields, expiry, consent,
duplicate references, cancellation, stale session/role/permission, recovery and
actual coordinator cleanup. Real HA service/registry tests cover two entries,
caller contexts, native discovery without requests, disabled/missing targets,
names/areas, unknown switch states, concurrent calls, unload and automation
intervention. These tests run against HA with invented provider replies; they
are not household readings. Initial red cases established the missing model,
wrapper, coordinator publication and native controls; the weekday regression
proved an existing producer omission before its correction.

Node passed **86 tests**, with 100% measured lines, branches and functions across
seven policy/controller modules. The Lit renderer is exercised separately below;
the policy percentage does not claim exhaustive renderer coverage. The frozen
frontend uses Node 24, pnpm 10.34.0 and `@vypdev/ha-ui@0.1.0-next.5`. Build/check
retains the upstream licenses and makes no CDN request. Distribution/archive and
exact published-head CI results belong to the compact delivery receipt.

## Compiled browser acceptance: invented loopback transport

Chrome exercised the compiled product asset against two fake installations on a
loopback-only server. It could not reach HA or Verisure. No private captures or
real household identifiers were retained. Different bundle cohorts are explicit:

- `338486965002367fb343c4761a8b2a093153702fbe12e2e94fca05b4388a5140`:
  all four sources, empty lock schedules, false preference, disabled reminders,
  unknown Smart child state, Monday/Friday and leap-day display. Keyboard submit
  without confirmation saved nothing; confirmed rename succeeded and retained
  dated old collection history. A pending legal state removed the editor. Private
  key flow disabled routine actions and was cancelled without SMS. Actual idle
  expiry aged observations independently after five minutes while service-command
  count stayed unchanged. This cohort exposed a duplicate timestamp separator and
  overly general stale wording; both were corrected.
- `1dc77094af4a2ceae4cd43a9843d0957aabb40259f757f887c0b6ca54a07852b`:
  repeated explicit reads, preference and keyboard rename; simulated preference
  conflict and source failure produced unconfirmed state without a performed
  write/retry. Explicit reads recovered. Literal angle-bracket text created zero
  unexpected links/tags. Disconnect/remount and switching the entry-specific
  device link discarded unsent drafts without service commands. Expiry removed
  name fields; declined consent removed them again after a new read. Revoking
  fake management removed the routine section/actions. The final functional
  campaign counted eight read attempts, two performed writes and zero SMS.
  Sampled console warnings/errors were empty. Dark 390×844 layout had no horizontal
  overflow; the initially narrow name input was expanded in the final CSS.
- Final bundle `e49235626245be5952d9f7c390bb6f8c995fd9bd3dae65a1578ed8234d068b2b`:
  reloaded for the CSS/demo eligibility correction, explicitly read synthetic
  Conéctame, and inspected the rendered dark mobile view. Input width was 324px
  inside a 390px root/viewport, with confirmation and save fully visible. This
  fresh fixture epoch performed one read, zero writes and zero SMS. The full
  functional campaign above is attributed to its own bundle, not relabeled as
  repeated on this final asset. The temporary tab and HTTP server were closed.

Native-link routing, two-entry authority and invalid-link behavior also retain
their existing SDK/policy tests; this report does not infer a final browser result
from an unobserved closing call.

## Request counts, rollout and remaining acceptance

Setup, discovery, local catalog refresh and expiry add zero provider requests.
An explicit family read is one existing list request. Preference/name writes
retain the established pre-read/write/readback sequence (same-value no-op: one
read). The panel then refreshes only the local administrator catalog. Renaming
does not issue an extra full-list request. No equivalent live official/HA write
was timed here; test runtime and browser fixture timing are not provider latency.

The source artifact and CI are review gates, not rollout. Household adoption,
eligible changed-value readback, native household acceptance and equivalent live
timings remain open. Full schedule CRUD, activation, calendars, vacation/hardware
schedules, special reminder overrides, time zone and personal-service contracts
need independent acceptance. Interior-total arming remains owner-only throughout
the goal. Existing household rollback and polling behavior are preserved.
