# Private installation-user/PIN forms: synthetic acceptance

Date: 2026-12-03. Branch: `feature/app-capability-implementation`.
This continues the [operation contracts and backend](2026-12-03-user-pin-contracts.md)
and the [implementation plan](../superpowers/plans/2026-12-03-protected-user-pin.md).

## Release and evidence boundary

The production menu and local administrator catalog expose **private reads only**
on eligible partitioned owner installations. They advertise no PIN change until
the pending owner decision about operation confirmation versus unreadable secret
values is resolved. A direct unoffered change is rejected before fetching users.
The full prepared edit/review/SMS/status/readback interaction is exercised only
with explicitly enabled invented fixtures. This is progress toward the full
interactive delivery, not a substitute completion scope or household acceptance.

No real user/PIN roster, credential change, SMS, management toggle or deployment
was performed. The last household deployment remains separately documented at
[d0a9d00](2026-12-02-inline-key-alias-ha.md). No eligible partitioned household
Verisure panel has been identified. Nuki/Reolink devices in other integrations do
not establish provider PIN or device-assignment eligibility. Interior-total arming
remains owner-reserved throughout the capability goal.

## Native and private REST behavior

`UserPinConfigFlow` owns the bounded private collection, numbered local selection,
selected snapshot, short-lived review and original five-minute scope. Selection,
entry correction, review and cancellation issue no provider query. Duplicate or
empty aliases remain distinct through their local ordinal. Only that opaque
index enters selection form data; provider user IDs, contact values and hardware
identities remain behind the application boundary. Readable alias, role, PIN
presence, app access and assignment count are distinct from the unreadable PIN.
Unknown values remain unknown rather than becoming false or zero.

The prepared edit collects and repeats the PIN in password selectors. It then
shows an explicit review of the selected user and derived duress code. The
confirmation text states that operation completion plus a presence/preservation
read does not compare the saved secret. The new PIN is not echoed in the review.
After explicit confirmation, the existing dialogue performs fresh preflight, one
mutation, bounded reference status and independent readback. The presenter has no
ordinary service and does not implement another provider transport or retry loop.

Each read/preflight/write/status/readback may show a separately masked destination.
Only acknowledged delivery advances to a password code selector. A nested
preflight discards the entered write code and explicitly resumes the earlier
acknowledged change SMS after the distinct query proof. Acceptance, operation
completion, preservation readback, failure and provider pause use separate fixed
messages. Neither a status challenge nor a failed readback repeats the mutation.

The native five-minute timer and entry-state listener release the scope and drop
the roster, selection, review, PIN intent and proof on expiry, cancellation and
unload. The normal coordinator update listener also closes revoked scopes without
adding provider queries; repeated notifications do not schedule duplicate cleanup.
Current role/session/runtime checks still run at every request and publication.
The listener uses existing polling as its update source, preserving the fallback.

Actual HA FlowManager and HTTP REST tests cover administrator denial, two-entry
isolation, all five SMS phase routes, private password serialization, missing ACK,
explicit duress review, session loss, cancellation and unchanged entry data/options/
coordinator snapshot. Tests assert absence of private values from ordinary catalog,
entity states, service events and captured logs. Prepared modern-protocol display
is separately injected/tested; production uses the explicitly selected observed
default route. Authenticated default-schema/account-rollout acceptance is pending.

## Shared compiled panel

`PrivateRestFlow` shares the existing codeword lifetime/transport logic: owned
entry/flow, exact menu route, generation/receipt, five-minute expiry, cancellation,
disconnect and rejection of late responses. A reproduced foreign-handler startup
response originally caused cancellation to attempt deletion of an unadmitted flow.
The shared helper now adopts only its own handler and does not delete foreign
startup/late flows; the new regression covers both cases for all consumers. Operation-specific consumers still
validate their own typed forms, phases and result messages. The new PIN consumer
rejects malformed, oversized, duplicate or unmasked choices, wrong password field
schemas, noncanonical literals and fabricated presence/counts. Unknown, empty,
false and zero remain distinguishable. Only a completion abort from an eligible
change phase can produce an operation-confirmed notice.

The default contract retains its full validated original in private form memory,
including the contact/access fields needed by its edit projection. Only the five
readable display fields leave that boundary; no contact or hardware identity is
placed in the form view or selection request.

The panel and native menu use the same current authority and pending release
policy. Receiving a revoked, missing or different-entry catalog clears an open
PIN form and deletes only its owned REST flow. The independent demo includes an
explicit published-catalog revocation control; its older generic permission
button did not publish while private work blocked ordinary refresh, and therefore
was not evidence for this client reconciliation hook. Opening a PIN form locks installation selection and other operations.
Submission immediately clears PIN/duress/review/details from client form state and
resets the DOM fields before awaiting REST. Receipt-bound callbacks reject queued
old forms. No PIN enters a WebSocket action, ordinary service or browser storage.
The same pinned ha-ui button contract and literal Lit text nodes are used.

The independent `frontend/demo/user-pin-fixture.js` imports no production policy.
It models numbered duplicate aliases, unknown metadata, false and zero, an empty
collection, all five SMS phases, nested proof, pending status, failures and
explicit counts. A clearly labelled fixture-only checkbox enables the prepared
change. The production flag remains disabled. Its counters distinguish query
reads, mutation attempts, acceptance, status attempts, sends, ACK and completion.
This loopback-only transport has no HA or Verisure connection. Its counters are
invented phase accounting, not an exhaustive provider-wire reconstruction or
a substitute for the typed backend transport/status-attempt tests.

## Executed observations

The compiled Chrome fixture has shown the production read-only entry point,
numbered duplicate literal aliases, unknown metadata and zero preserved separately.
A prepared invented PIN submitted by keyboard reached its derived-duress review;
no PIN value remained in the review DOM. Five phase-specific SMS/ACK pairs
completed one accepted operation through a status query and fresh preservation
readback. Before every send, no code input was present; after ACK, it was a password
field. No provider service command occurred. These are invented response checks,
not provider SMS delivery, secret-value verification or provider latency evidence.

At 390 × 844, light and dark screenshots show readable controls and literal text;
the private region has equal client/scroll width (358 px). A real-time expiry was observed with the earlier compiled consumer after
482.854 seconds, with no clock manipulation and no remaining private region.
This observation brackets rather than measures the exact expiration instant.
The final matching bundle has a separate timed campaign; its before/after
bounds and counter observations belong to the owning receipt before promotion.

The complete HA 2026.11.2 contextual run passes **3,566 tests in 68.96 seconds**,
measuring all **45 critical modules**, **4,780 statements** and **1,676 branches**
with complete executable coverage. The native/REST module includes **64 cases**,
including all five SMS phase routes and missing ACK. Mypy passes **417 files**.
The **135 Node tests** measure complete lines/branches/functions across **11**
policy/controller modules, including the shared lifetime and PIN consumer.
Frozen bundle/license consistency, architecture, documentation and dependency
checks pass. Immutable artifact and exact-head CI evidence must be recorded
before promoting this checkpoint. SDK wall time is not provider operation latency.

The final compiled consumer additionally demonstrates a nested preflight with
an empty resumed password field, an accepted-but-unconfirmed operation, failed
preservation readback, empty inventory, disconnect cleanup, successful codeword
read regression and clearing on a published permission revocation. Failed writes
never receive a completion notice and close their private region. A fresh query
recovers without resubmitting the previous mutation.

An initial full test run failed its four-digit substring privacy assertion.
The original in-memory triggering field was not retained, and captured logs did
not identify a complete leaked credential. A permitted invented public identifier
containing the same digits deterministically reproduced that verifier failure.
The corrected assertion distinguishes complete credential tokens from incidental
identifier/decimal fragments, with positive leaked-value examples retained. The
full corrected suite then passes. This is a test-oracle correction, not a claim
that arbitrary substring absence proves privacy.

## Remaining acceptance

The owner confirmation-level choice, enabling the real change surface, default
schema and runtime rollout acceptance, provider proof invalidation/expiry/atomicity,
eligible live hardware and equivalent official-app/HA timings remain open.
Real credential entry/change in a browser requires owner takeover. Native HA
frontend DOM erasure has not been visually observed; server cleanup is SDK-tested.
Other protected password/terminal operations keep separate contracts and consent.
The goal remains active; no merge or new household rollout is implied.
