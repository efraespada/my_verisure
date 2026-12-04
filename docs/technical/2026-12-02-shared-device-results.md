# Shared confirmed device observations

Date: 2026-12-02. Implementation follows `8ccdf4c` on the management feature
branch. Complete synthetic verification has passed.
The last verified household runtime is `6ef06d0`. No household operation or new
visual panel is claimed by this backend increment.

## Shared result contract

`core/application/device_management_state.py` owns transient device observations.
Each intent is bound to an opaque physical reference, the current session, one
of four supported device actions and its exact desired fields. Only the current
single-use intent can confirm. Requested values must match the validated result.
Unexpected, extra or malformed fields become unconfirmed rather than entering
the public projection. Intent repr output contains no session or desired value.

The catalog and future native controls use `management_device_settings(reference)`.
Fields expose only `{state, value, source, observed_at, last_confirmed}`. Pending, unconfirmed and
expired fields expose a null value. A nullable program response remains unknown,
preserving the distinction between false and absent evidence. Chime and program
observations expire locally after 300 seconds; alias metadata is retained until
a newer inventory observation or session/lifecycle change. This is a local cache
policy, not a provider freshness guarantee. At most 512 resource records remain
in memory. Returned projections cannot mutate the store, including nested
history. `last_confirmed` preserves the separate value, source and timestamp
after a failed attempt, unknown read or expiry; it is never used as the current
value when the field is unconfirmed or stale.

Sources distinguish an observed device program, a panel's completed command
response and a later inventory read. A chime confirmation does not claim an
independent chime telemetry endpoint. No values are restored from an older cache
when a field expires. Only actual inventory reads reconcile alias metadata;
alarm-only reads do not give copied inventory a new observation time.

## Ordering, publication and recovery

The coordinator retains the existing admission, owner/service/resource checks,
installation lock, session validation and provider request gate. A device intent
starts after final admission. Confirmed results publish under the existing
publication lock, with write generation advancement. An alias updates only its
matching inventory row and ancestors. Registry reconciliation preserves HA's
local name and area; raw provider identifiers stay outside the catalog.

A read begun before or during a mutation cannot replace its confirmed result.
A later accepted full inventory read can replace the cached alias, including an
external change. A missing or ambiguous target is not redirected to another
device. Provider-confirmed/local-publication failures explicitly report that the
remote confirmation needs local reconciliation. Failed or cancelled operations
publish unconfirmed fields without replay. A surprise challenge ends automation
with intervention required and clears pending state, without sending SMS.

`management_results.py` owns a single monotonic expiry timer per entry. Expiry
notifies local listeners; it performs no provider request. Session replacement
clears observations. Closing entries stop rescheduling; cleanup drains operations
and publications, cancels the timer and clears transient state.

No additional snapshot file write is added. The existing persistence projection
excludes device aliases and management settings; writing it for each result
would not preserve these values. The next normal inventory refresh reconstructs
metadata after restart. Existing polling and push remain unchanged.

## Verification

- Focused state, timer and HA service suite: 137 passed before the final successive-control case.
- Pure policy: 136 executable statements, 56 branches, zero misses in full contextual coverage.
- Timer adapter: 78 executable statements, 14 branches, zero misses in full contextual coverage.
- Cases cover exact false/null values, privacy, session changes, replaced intents,
  resource bounds, expiry, failed/cancelled work, timer ownership, stale generation
  rejection, full versus alarm-only reconciliation, registry customization,
  unsupported permissions, malformed results, vanished targets and publication
  failure. Existing non-device and private SMS tests remain included.

| Complete check | Result |
|---|---|
| Pinned HA Core 2026.11.2 suite | 2,253 passed |
| Full contextual coverage suite | 2,253 passed; notification and project gates passed |
| Type checking | Passed, 349 source files |
| Critical lint, architecture, documentation and dependencies | Passed |
| Distribution | Passed; observation policy and timer adapter are required |
| Added coordinator executable lines / branch arcs | Zero misses in the full report |

A read that expires or invalidates observations queues one local notification,
so another consumer receives the change even if the original timer is cancelled.
The notification is coalesced, runs outside property reads and is cancelled on
unload. It sends no provider request. A successive-control case proves the same
entry runtime retains independent confirmed fields across actions.

These cases are synthetic; no provider timing or household behavior is inferred
from them.

## Panel delivery remains open

This closes the shared result-model prerequisite for APP-9. Continue the rendered
panel and native controls using the same typed services, catalog permissions and
observation fields. Keep protected forms on their private transport; the catalog
has no secret-input contract. Verify the pinned ha-ui consumer, accessibility,
mobile behavior, native action origins and household deployment before closing
the panel delivery. The broader app capability and hardware acceptance scope is
unchanged.
