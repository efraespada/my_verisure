# Private battery tasks and shipment observations

## Evidence boundary and journey

Native Reconfigure and the panel share a private battery-task workflow. An HA
administrator with the current Verisure owner context, enabled management and
positive service 66 can read the overview, choose a local task and request
shipment detail/history. Public source contracts are recorded in the separate
[maintenance/battery research report](2026-12-03-maintenance-and-battery-contracts.md).
This acceptance uses invented cases, the pinned HA SDK, actual local HA HTTP
REST and a compiled Chrome fixture. It establishes no non-empty household case
or new household deployment. No household provider query, SMS, shipment,
physical procedure, alarm action, management-option change or restart occurred.

The overview preserves unavailable versus zero digital/non-digital counts.
Case cards preserve omitted, null, false, zero, strings and finite fractional
values in known fields. They contain no raw case identity, contact, address,
signed media, tracking token or external link. Local ordinal choices distinguish
repeated names without becoming provider identifiers.

## Architecture and fixed source admission

`protected_batteries.py` owns bounded immutable observations, nominal leases and
fixed request constructors. `battery_dialogue.py` owns local selection, fresh
source admission, exact-request proof and cleanup. The semantic port and fixed
client reuse the entry's authenticated, paced transport. Neither presentation
implements a separate provider route or permission policy.

`BATTERY_OVERVIEW` requests only `idMant`, alias, name, state, remaining days and
the minimal non-digital list. It omits tutorial steps/media and shipping/contact
fields. Existing ordinary services retain their projection for compatibility.

All nine observed integer states remain distinct: PRE_DIY (-1), PROCESSING (0),
SENT (1), TIMEOUT (2), RECEIVED (3), MAINTENANCE_ENDED (4),
REMOTE_ASSISTANCE_REQUIRED (5), ASSISTANCE_SCHEDULED (6), PENDING_VALIDATION (8).
Only exact integer 1/2/3 and unique source identity make tracking available.
Duplicate/missing identity, boolean, string and float states remain readable
without that grant. The native adapter explicitly reports the recognized state
name and tracking availability. JavaScript decoding `1.0` as `1` must not turn
an unknown float into SENT. The panel validates escaped wire text before JSON
decoding, known fields, state name, action choices and availability together.

Every shipment request first refreshes the selected installation's overview.
Both tracking documents omit an installation argument, so an arbitrary input
identity cannot select a shipment. Basic tracking must return the same identity.
History has no returned identity or required `res`; its authority is the fresh
source and exact packet. Known bounded event fields preserve unavailable versus
empty history. Dates retain provider spelling; no new timezone is established.

## Proof, lifetime and recovery

Every failed read owns its ordinary OTP challenge, masked phone choices, one
explicit send, acknowledged delivery and one original replay. Password code
fields have no defaults and appear only after ACK. Native or unknown proof types
stop for the official app. Malformed ordinary challenges stop without SMS.

Before replaying a challenged shipment read, source eligibility is refreshed.
If that refresh needs SMS, the entered shipment code is discarded. After the
separately acknowledged case-list message, two empty private fields accept its
code and the re-entered original shipment-read code. Fresh admission and replay
occur within one uninterrupted execution. Codes are not retained across human
waiting. Removed, duplicate or newly ineligible cases stop before replay.

Registered object identity, current owner/grant/session checks and the original
five-minute deadline apply before and after each packet. There are at most 64
forms per entry. The entry lock and one login cover a remote chain; selection
and back use no login/provider read. Human waiting releases the lock. Scope
loss, unload, cancellation, expiration, late/foreign results clear private data.
Another installation's authority and cleanup remain independent.

Resource operations are read-only; explicit SMS sending is the sole supported
verification side effect. No order, resend, acceptance, support call, tutorial
initialization, DIY check, calibration or protection action exists. A case state
does not establish restored protection. Existing automation reads use ordinary
service admission; challenges end with intervention required and no SMS/retry.

## Executed verification

Pinned HA Core/pytest-homeassistant **2026.11.2**, Python **3.14.6**: **4,368
cases pass in 133.47 seconds**. All **58 critical modules**, **6,904 executable
statements**, **2,450 branches** satisfy complete coverage. The four new critical
modules have **658 statements/232 branches**, no missing executable lines or
branches, and no new exclusion beyond the native `TYPE_CHECKING` convention.
Notification/project coverage gates pass. Mypy passes **452 files**; critical
lint, architecture, documentation, dependencies and frozen frontend pass.

The 210 new cases comprise 80 pure-model, 33 fixed-client, 43 dialogue, seven
real management-wire, nine coordinator-admission and 38 native/REST cases.
They cover every observed state, permissions, duplicate/foreign identity,
missing ACK, nested proof, source changes while waiting, concurrency, expiry,
cancellation, reload/unload, administrator denial, two-entry isolation and
cleanup. Actual HTTP REST executes all five read/proof phases and rejects an
incomplete two-code submission before a provider packet.

The first full run exposed an outdated catalog assertion and a latent test clock
issue: a future timestamp created at collection becomes current in a long suite.
That test now creates its relative timestamp at execution and retains its zero-
provider-read assertion. Production photo freshness policy is unchanged. The
subsequent full run passes. A separate reproduced REST key-set counterexample
confused one comma-bearing key with two required keys. Exact comparison now
checks cardinality and individual keys. Red/green originals are retained.
**170 Node cases** and **14 measured policy/controller modules** have complete
lines/branches/functions.

## Compiled consumer

The frozen bundle SHA256 is
`8ee0ef1a7b223530f1de5cdf585afd8baf01808be0a61b9638695250729b6f50`,
with ha-ui `0.1.0-next.5`. An independent Chrome fixture covers ordinary detail/
history, keyboard, all nine known states and unknown integer/null/boolean/string/
float cases. Only the three eligible recognized states offer tracking; duplicate
identity does not. Literal markup remains text with zero links.

A real 390-pixel viewport has **358-pixel client/scroll widths**. Original light/
dark images and two empty password fields are retained outside Git. Before each
of four simulated SMS ACKs, password count is zero. Nested completion removes
the fields. Empty/unavailable/non-digital-only, failed-send, native-proof,
unknown/empty history and source-ineligibility paths have separate outcomes.

Published catalog revocation removes a filled private input. Disconnect removes
the panel and its inputs. Neither adds a provider-like read, SMS or resource
operation. The generic fixture gate does not publish a catalog: its observer
timeout did not demonstrate a product failure. A domain-specific publishing
control now matches existing visit/terminal fixtures. The source-ineligibility
fixture also keeps its numeric state and semantic name consistent; resource
policy tests independently cover actual integer-state changes.

A separate read is present at **258.664 seconds**, absent at **308.891 seconds**,
with no remaining code field or extra provider-like read/SMS/resource operation.
Counters remain one read/zero SMS; only local catalog/flow lifecycle requests
increase. These are observation bounds, not exact timer firing time. Recorded
console error counts are zero.

Browser-control failures remain separate: a foreground command hung and its
continuation expired; old tabs later reported an unattached debugger. Reloads
sometimes left the local panel uninitialized. Owned JS/import probes passed,
and ordinary navigation recovered the unchanged panel. The underlying browser
failure is unproven; no production fix is claimed. The interrupted first TTL
attempt supplies no tight measurement. Four owned tabs were closed, temporary
emulation removed and the same loopback-server producer stopped with exit 0.

## Counts, remaining contracts and promotion

Overview uses one provider read. Detail/history uses a fresh overview plus its
selected read; selection/back adds none. Shipment proof replay adds a fresh
source read. The compiled ordinary campaign observes five reads for initial
overview, detail and history; the nested detail adds six read attempts/two
explicit SMS/ACKs. These synthetic counts and suite duration are not real
official-app/HA latency. No eligible household case is established for that
comparison or non-empty live acceptance.

This does not complete physical replacement or the health family. Authoritative
restoration, tamper/check semantics, failure/reload recovery, diagnostics/units,
contact/address consent, orders/resend and rollout selection remain separate.
The owner-selected Keyring/card journey is in the [access SDD](../../specs/access-control-and-users.md);
key devices and activation controls are not claimed as implemented here.

This is a draft toward develop. Review, compatibility and household deployment
acceptance precede master promotion. Household d0a9d00 and the independently
pending immutable d1d0950 terminal candidate remain unchanged.
