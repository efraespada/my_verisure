# Private maintenance visits: native, panel and synthetic acceptance

## Evidence boundary

This delivery implements field-visit observations, offers, review, booking and
cancellation in native Reconfigure and the panel. Both presentations consume
the same HA flow, coordinator admission and application dialogue. The fixed
contracts continue the [maintenance/battery research](2026-12-03-maintenance-and-battery-contracts.md)
and the [workspace plan](../superpowers/plans/2026-12-03-maintenance-and-battery-workspace.md).

All visits, phones, codes, offers, responses and browser images in this campaign
are invented. No authenticated Verisure request, household visit, support call,
shipment, replacement or protection operation was made. The last recorded
household runtime remains `d0a9d00`, with management disabled. The separately
staged `d1d0950` terminal build and its verified backup retain their existing
pending deployment decision; this newer source is outside that artifact.
The broad goal and the health SDD remain open.

## Surfaces and permission

Native **Reconfigure → Private maintenance visits → Read visits** and the panel
start with one explicit private read. Opening the installation menu or projecting
the catalog performs no visit query. Local ordinal selection, details, changing
the local page and preparing a review add no provider packet. The panel uses
the pinned ha-ui button contract and the same native REST forms.

Current loaded entry, configured installation, successful coordinator context,
HA administrator boundary, Verisure owner role, session, panel/capabilities and
management enablement are rechecked. List reads and service-67 management are
distinct grants. A readable visit without service 67 exposes only selection and
closing; an unknown/suspended/incomplete visit offers no change. Both surfaces
use the same action decision. Public catalog flags contain no private resource
identity or visit data.

Private rosters are bounded to 256 unique normalized IDs and 1 MiB. Only date,
slot, duration, type and suspension scalars are retained. Missing, null, false,
zero and raw strings remain distinct; null/unavailable collections are not
successful empty lists. Each priority list has at most 256 offers. Ordinals
identify choices locally and never become provider IDs. Addresses, creation
metadata, technician links and provider messages are absent from this workflow.
No visit enters ordinary state, options, events or diagnostics.

## Fixed phases and explicit review

| Phase | Fixed document | Admission/result |
|---|---|---|
| Initial read | `xSListAppointment` | One scoped roster; no booking |
| Initial capacity | `xSAppointmentCapacity` | Exact selected resource and date; known offers remain distinct from unknown priority data |
| Review | Local form | Explicit checkbox starts a change; preparing it sends nothing |
| Fresh preflight | `xSListAppointment` | Unique exact target and equal observed revision; a conflict stops here |
| Fresh offer | `xSAppointmentCapacity` | Booking must still be offered for the same resource, scope, baseline and exact date/slot spelling |
| Write | `xSScheduleAppointment` or `xSCancelAppointment` | One fixed confirmed intent; acknowledgement is not confirmation |
| Readback | `xSListAppointment` | Independent requested-state comparison; disappearance or two explicit null schedule fields may confirm cancellation |

The constructors reject unknown operations, foreign targets/scopes, malformed
dates/ranges, missing confirmation and a capacity belonging to another resource
or baseline. A readable already-requested state requires one preflight and no
mutation. The observed revision is an optimistic local digest, not a server
version or atomic precondition. Field routes do not fall back to DIY routes.

Date/time values retain provider spelling. Normalized clocks permit `9-13` to
confirm as `09:00 - 13:00`. No provider timezone or duration unit is invented,
and no calendar entity/event is created. Unknown raw metadata is not interpreted
as attendance, health, eligibility or restored protection.

## Ordinary SMS and nested proof

Every list, capacity, preflight, write and readback packet has its own nominal
request identity. One masked phone choice and an acknowledged `xSSendOtp`
response are required before its password code field. A code can replay only
that original object, once, within the original five-minute entry/session lease.
The transport independently checks its actual context before wire admission.
Native device/biometric proof ends with explicit official-app intervention and
no SMS fallback.

A challenged write re-reads both baseline and offer before replay. If either
read also requires SMS, the entered write code is discarded. The next code form
has two separate password fields: the current read code and the previously
acknowledged original save code. After verifying the read, the write can finish
within that same uninterrupted execution. A further read challenge discards
both entered values again. Codes are cleared from current-call locals and never
kept in dialogue/controller state. No second human wait is published between a
completed fresh preflight and the original write replay.

An initial prototype did publish that extra original-code screen. An invented
counterexample changed the visit during that wait and reproduced a write without
a new admission read. The regression failed before the two-input continuation
and now passes. Actual HA HTTP REST proves both private fields appear only after
their relevant delivery acknowledgements; incomplete input is rejected before
the integration consumes a proof. This does not establish that the real provider
keeps an older write proof valid after issuing a new read SMS. Failure reconciles
rather than resending or replaying automatically; real challenge concurrency and
server expiry remain acceptance gaps.

## Concurrency, lifetime and recovery

One entry lock and login cover each uninterrupted remote chain. Selection,
preparing review and local navigation perform no login. Human SMS waiting
releases the lock while retaining the original deadline. Entry/session/grant
loss, unload, cancellation, stale callbacks, foreign results and expiry prevent
publication and clear private material. Registered object identity rejects a
cloned or replaced lease; at most 64 forms are retained.

A dispatched change revokes competing visit leases. A regression showed that
denying their next operation alone left older native helper data cached. The
coordinator now notifies only private visit adapters, which close those flows
and erase their snapshots on the next loop turn. This sends no provider query,
public state update or service event. Another installation's authority and
cleanup remain independent. Client catalog revocation, disconnect and real
expiry separately clear the compiled private region and inputs.

Accepted writes never replay because readback fails or needs proof. UI outcomes
distinguish confirmed, unchanged, conflict, unavailable, paused, official-app
intervention and accepted-but-unconfirmed. After an ambiguous result, the owner
opens a new read before considering another change. No rollback, automatic
booking/cancellation, contact request, physical procedure or restart is attempted.

## Automation and ordinary service compatibility

Existing services retain optional `expected_revision` compatibility and their
explicitly opted-in non-SMS writes. The common management decoder recognizes an
exact failed root and a security challenge without retaining its phones/hash.
A missing or unknown proof type requires the official app; only an explicit
ordinary OTP type identifies SMS. Automation ends with `intervention_required`, never sends SMS and
never retries the action. `sms_verification_required` and
`official_app_verification_required` stay distinct. Interactive ordinary services
also stop and direct the owner to the private flow or official app.

For appointments, a challenge during readback preserves the known preceding
mutation ACK. The optional `operation_accepted: true` response and corresponding
non-response error say to read current state instead of repeating the change.
An absent flag does not establish that a failed/ambiguous write had no effect.
Default key-rename SMS result shape and wording remain compatible.

## Executed verification

The complete pinned **HA Core/pytest-homeassistant 2026.11.2** suite on
**Python 3.14.6** passed **4,158 cases in 81.32 seconds**. All **54 critical
modules**, **6,222 executable statements** and **2,214 branches** satisfy the
complete-coverage gate. The new pure policy, client and dialogue have no
exclusions; the native adapter uses only the existing `TYPE_CHECKING` exclusion.
Notification and project coverage gates pass. Mypy passes **441 source files**;
critical lint, architecture, documentation and dependency consistency pass.

The new campaign adds **340** cases over the 3,818-case boundary checkpoint:
119 models, 54 fixed-client cases, 55 dialogue cases, ten real-management-wire
cases, ten coordinator-admission cases, 57 native/REST cases, 30 ordinary
verification cases and five HA service cases. The native/REST cases include all
six SMS phases, nested reads/capacity, missing ACK/input, administrator denial,
two-entry isolation, expiry/unload and competing-form erasure. No household
provider is connected. Initial red cases and subsequent full-suite compatibility
updates are preserved separately in the owning local receipt.

The unchanged shared REST base plus the new visit consumer pass **157 Node
tests**, with **13 measured policy/controller modules** at complete
lines/branches/functions. The consumer rejects foreign handlers/flows, stale
receipts, unoffered transitions, malformed selectors/metadata, raw markup,
prechecked confirmation, unacknowledged original proof and confirmation before
human review. Its literal decoder verifies escaped wire text before JSON
decoding, preserving valid provider numeric spelling such as `1.0`.

The compiled bundle SHA256 is
`7aaaede40685c286bca894e85005f9922399816833195d18a11f7dbd4e10fffc`,
with ha-ui `0.1.0-next.5`. An independent invented Chrome fixture exercises
ordinary booking with keyboard, explicit unchecked confirmation, nested
read/capacity proof, readback SMS, duplicate local choices, literal type text,
null/false/zero and a second installation's `1.5` value. No code field appeared
before ACK; nested fields were separate password inputs and empty after each
interruption. Each completed change had exactly one accepted mutation. Empty,
unknown, native-proof, failed-send, read-only, published revocation and disconnect
cases also passed. Console error count was zero.

The 390-pixel light/dark private region measured **358 pixels** for both client
and scroll widths. Original synthetic JPEGs are retained outside Git. A separate
read-only query was present at **285.139 seconds** and absent at **309.322
seconds**, with no remaining private region/code field and no additional fixture
provider read, SMS or mutation. These are observation bounds, not an exact timer
firing measurement. Its provider-like counters remained one read and zero
writes/SMS; only local catalog/flow lifecycle requests increased. Both owned tabs
were closed, temporary viewport reset and the loopback server stopped.

## Call counts, limits and remaining work

Isolated packet assertions require one initial read, one optional initial
capacity query, four packets for a changed booking, three for cancellation and
one preflight for a no-op/conflict. The scoped initial capacity reuses the
already-observed identity; confirmed changes reuse their fresh preflight data.
The extra fresh list/offer before a write is deliberate concurrency admission.
Local selection/review adds no authentication or provider packet. Synthetic
fixture delays and test elapsed time are not real official-app/HA latency.
No eligible household case exists for an equivalent live timing comparison.

Private battery views, diagnostic semantics/units, eligible environmental
hardware and non-empty household visits/shipments remain open. DIY restoration
and recovery must be established before interactive physical replacement.
Orders, resend, acceptance, support contact, calibration, calendar publication
and any new protection action remain outside this visit delivery. The goal
continues with the independent maintenance/battery work and other SDD families.
