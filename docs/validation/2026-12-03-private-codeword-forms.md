# Private codeword forms: source acceptance

## Scope and evidence boundaries

This delivery extends the [public contract/backend checkpoint](2026-12-03-protected-administration-contracts.md)
with a private application dialogue, native HA Reconfigure and the compiled
My Verisure panel. All words, phones, sessions and codes used for this acceptance
are invented. No household codeword was read or changed, no real SMS was sent,
and the household management option was not changed. The deployed household
revision remains `d0a9d00`, with its existing rollback and pending key-list gate.
The earlier real key-alias temporary change/restoration is separate evidence.

The anonymous official JavaScript establishes operation documents, ES service
404, field rules and the shared OTP dialog. It does not establish a successful
authenticated codeword exchange, provider challenge concurrency, effective
server expiry or account-specific eligibility. Unsupported native proof remains
unavailable. PIN, installation/account passwords and trusted terminals retain
their separate contract and implementation gates.

## Behavior and ownership

`CodewordsDialogue` owns read, preflight, one-field write and fresh readback.
It rejects a changed original, skips a no-op and verifies both the selected word
and preservation of the others. An accepted mutation is a distinct intermediate
outcome; a readback challenge never repeats it. Ambiguous results require a new
explicit reconciliation, without retry or compensating write.

Every blocked phase has its own request-bound challenge, masked destination and
single acknowledged SMS. Only delivery acknowledgement exposes a password code
field. Before replaying a challenged write, the dialogue checks a fresh original.
If that preflight needs its own SMS, the entered write code is discarded. After
verifying the query, the form explicitly requests the earlier write code again.
A one-use receipt avoids an infinite preflight/challenge loop, within the
original five-minute scope. No code is retained between interactions.

This preflight is not a provider atomic version precondition. An external edit
after it can race the mutation. Readback detects a mismatched final result;
it cannot prevent all external races. Whether another query challenge invalidates
the original write hash also needs real acceptance. A failure ends the dialogue
and offers reconciliation, without automatic SMS or write replay.

The coordinator shares the ordinary installation lock and management client.
One login covers an uninterrupted chain; SMS waiting releases the lock, and
resumption checks current installation, runtime, session, owner role, service,
capabilities, revision and registered scope. Native and panel surfaces use this
same private flow. No codeword service or automation write is registered.
Menus perform no provider queries; reads occur only after explicit selection.

The native adapter owns one timer and unload listener. Closing, cancellation,
scope loss and expiry revoke the scope and discard private references. The
panel adds generation, flow ID and per-form receipt binding, so queued callbacks
cannot borrow a replacement entry, form or reconnected helper. Inputs are reset
before submission. Read values are canonical quoted/escaped transport data and
literal DOM text; unavailable, empty and a known dash remain distinct.

## Executed SDK and policy verification

- Pinned HA Core/pytest-homeassistant 2026.11.2, Python 3.14.6: **3,208 tests
  passed in 60.05 seconds**, including 63 cases added after the backend checkpoint.
- All **37 critical modules**, **3,760 executable statements** and **1,322
  branches** measured 100%. The dialogue measures 167 statements/58 branches;
  the private native adapter 145/54. Coverage configuration/exclusions were not
  broadened for this delivery.
- Mypy passed **399 source files**. Critical lint, architecture, notification
  coverage and bundle/license consistency passed; remaining release identities
  and exact-head CI belong to the owning delivery receipt.
- **121 Node tests** across nine measured policy/controller modules passed
  100% lines, branches and functions. The 16 new grouped tests exercise all
  four SMS phases, nested preflight, input/schema/identity rejection, late
  responses, cancellation, expiry, failure and receipt-bound stale callbacks.

Actual HA FlowManager and HTTP tests exercise administrative REST admission,
authenticated non-administrator rejection (HTTP 401 after an authenticated API
200), read/change/cancel/session loss, delivery acknowledgement before code input,
two installations with separate transports, and unchanged entry/runtime identity.
Native tests cover every SMS phase, nested resume, provider pauses before/after
acceptance, cleanup, unload and listener preservation. Invented words remain
outside catalog, states, options/data, service events, logs and diagnostics.
These are real SDK/REST executions with mocked provider I/O, not household tests.

Early focused red runs established missing dialogue/coordinator/native/frontend
behavior. Native test fixtures initially awaited a synchronous HA setup callback
and expected HTTP 403 rather than HA's 401; corrected fixtures preserve actual
SDK semantics. A label locator did not resolve a select inside the compiled
shadow tree; its observed accessible combobox worked. An early DOM assertion ran
while the fixture still showed pending; waiting for the visible result fixed
the observation. Neither was a provider or production success claim.

## Compiled Chrome acceptance

Chrome used a dedicated synthetic session on loopback. The independent
`frontend/demo/codewords-fixture.js` imports no production word policy and has
no HA/provider connection. It exposes invented words, phase-specific challenges,
acknowledged/unacknowledged sends and accepted/readback outcomes. The shipped
bundle excludes this fixture and its controls.

Observed acceptance includes:

- Explicit private read renders a literal tag and URL with **zero generated
  links and zero injected tag elements**; closing removes the private view.
- Change/repeat and SMS inputs are passwords. Keyboard Enter submits the
  explicit confirmed change. The phone phase contains zero OTP fields; an
  acknowledged send exposes the code. Other panel commands and installation
  selection remain disabled during the private workflow.
- One standard accepted change remains pending through a separate readback SMS,
  then reports verification only after readback. The fixture totals for that
  path were five reads, one write attempt, one accepted write, two SMS and two
  acknowledgements; ordinary service commands remained zero.
- A nested preflight requests a separate SMS, then returns an empty private
  input with explicit instructions to re-enter the earlier write code. It does
  not retain or substitute the preflight code. Cancelling readback repeats no
  mutation.
- An unacknowledged send ends without an OTP input or retry. A failed readback
  after acceptance reports that exact intermediate outcome; a fresh explicit
  read recovers the saved fixture result without repeating the write.
- A second installation displays its own invented values. Disconnect removes
  the private form; reconnect does not restore words. Browser console sampling
  returned no errors or warnings during these paths.
- At 390 × 844, document width was 390 px, the private section 358 px and no
  private block overflowed. Light/dark screenshots showed readable literal
  values and wrapping. The temporary viewport was reset.

Natural five-minute DOM expiry was observed after **304.973 seconds**, without
clock injection: zero private sections and zero OTP inputs remained, the expired
form message was visible and no write/SMS counter advanced. The final fixture
totals were 19 reads, four attempts, three accepted writes, seven SMS requests
and six acknowledgements, with zero ordinary service commands. The tab was
closed after verification and console sampling again returned no errors/warnings.
Native HA frontend DOM erasure has not been observed on household hardware;
server-side revocation/timer behavior is SDK-tested. The independent demo's
300 ms response delay is a fixture choice, not Verisure latency. Equivalent
official-app/HA timings remain pending real operation-specific acceptance.

## Release and household gates

The source candidate must pass documentation/dependency/distribution gates,
immutable runtime versus validated ZIP equality, draft PR publication toward
`develop` and exact-head CI. The owning compact receipt records those identities
and cleanup measurements. No merge to `develop`/`master` or household codeword
deployment is implied here.

Household codeword inspection and credential changes need their concrete
action-time workflow; the earlier key-list question does not cover them.
Credential entry/change in the browser is reserved for the owner's manual
takeover. Preserve the existing management option and rollback, at least
30 seconds between real manual provider operations, provider pauses and polling
fallback. Interior-total arming remains owner-reserved throughout the goal.
