# Private trusted-terminal inventory

Date: 2026-12-03. This delivery implements the public service-93 read contract in
native Reconfigure and the My Verisure panel. All provider data and UI inputs in
this campaign are invented. No household terminal inventory, pending grant, SMS
or credential was read or changed. The household management option stayed
disabled. The later local HA readiness checks below are separate from that
synthetic campaign; activation and private inventory acceptance remain pending.

## Contract and architecture

The [source report](2026-12-03-password-and-trusted-terminal-contracts.md) pins
the public 3.9.0 client. `xSGetTrustedDevices(numinst)` selects the full terminal
projection. The existing authenticated management client and entry-specific DI
provide the private port, shared pacing and provider cooldown. No new transport,
background poll, ordinary service or automation grant is added.

`trusted_terminals.py` keeps null and empty collections distinct and bounds a
roster to 256 unique UUIDs and 1 MiB. Display strings have a local 128-code-point
bound. Raw status, biometric and date fields retain bounded primitive values;
numeric values are finite and bounded by the JSON-safe integer range. These are
local defensive bounds, not asserted provider schema or password constraints.
Unknown, empty, zero, false and unrecognized reported status remain distinct.
No date parsing, inferred trust, current-device assumption or official display
filter hides undated rows. Provider UUIDs remain inside the private application
snapshot; forms submit only a local numbered selection. Duplicate aliases stay
unambiguous through that ordinal.

An entry authority registers at most 64 five-minute scopes. Their binding includes
installation, panel, capabilities and authenticated session; the raw session is
not retained in the lease. A substituted equal-valued scope object, cancelled
form, changed session/context or restarted authority cannot reuse a registration.
The existing loaded-entry/current-runtime/owner/freshness/management gate and a
positive service 93 grant are required. The actual provider wire independently
matches its token and context to the scope. Authority is rechecked before work,
after pacing/response and when delivering the result.

`TerminalDialogue` owns one request and its private result. Each read, SMS send or
verification step uses one login under the installation operation lock. Waiting
for a human releases that lock. Concurrent, expired, cancelled or late results
cannot reopen a roster. Cancellation and every terminal failure release private
references; native expiry, entry/coordinator listeners and flow removal also
revoke the registered scope. No terminal data is copied into entity state,
options, public catalogs, service events or diagnostics.

## Verification is for one read

Ordinary OTP opens only from one failed matching root and a scoped security
error. The user chooses a masked destination and explicitly requests delivery.
Only `xSSendOtp.res = OK` opens a password code field. A 6–8 ASCII digit code
replays the original blocked read once with its own security header. The proof
cannot be borrowed by another packet or credential family. There is no resend,
automatic verification, extra roster query after success or mutation builder.

Recognized `OTP-DEVICE` and `OTP-BIOMET` challenges instead produce the explicit
`terminals_intervention_required` outcome and direct the user to the official
Verisure app. They never create an SMS fallback, native identity, terminal grant
or biometric setup. Other malformed/error responses close generically without
provider messages. Authentication, cooldown and cancellation retain their domain
semantics. No enrollment, alias update, reauthorization, deletion or pending-grant
read/acceptance is implemented by this inventory delivery.

## Native and panel presentation

Opening either local menu makes no provider request. An explicit read opens the
private roster and selected details. Reconfigure and the panel use the same HA
flow and admission. HA's actual REST endpoint denies an authenticated non-admin
before querying the provider. Both surfaces support masked destinations, explicit
delivery and private code input; hiding, cancellation, unload and expiry clear
the roster and selection.

The panel uses pinned ha-ui buttons and Lit text rendering. A URL-shaped or
markup-shaped alias stays literal. The shared REST consumer validates handler,
owned flow, exact step/schema, entry, generation and form receipt. It clears
private DOM/state before awaiting submission and discards late callbacks. A
received revoked/different-entry catalog closes the flow. Other private actions
and installation controls are disabled while a private operation is open.
Numeric literals preserve the Python wire spelling without requiring JavaScript
`JSON.stringify(1)` to reproduce Python's `1.0` spelling.

## Executed verification

- The full pinned HA Core/pytest-homeassistant **2026.11.2** suite on Python
  **3.14.6** passed **3,697 tests in 77.72 seconds**. The project critical gate
  covers **49 modules**, **5,229 statements** and **1,812 branches**, with complete
  executable coverage, including
  all new policy, provider adapter, dialogue and native helper. No coverage
  exclusion was introduced.
- **144 Node tests** pass; all **12 measured policy/controller modules** have
  complete lines, branches and functions. Mypy, critical lint, architecture,
  documentation, notification coverage, dependency, frozen bundle/license and
  distribution gates belong to the owning delivery receipt.
- Actual synthetic HA REST covers administrator admission, authenticated
  non-administrator denial, acknowledged SMS, missing ACK, cancellation, two-entry
  isolation and absence from states/options/service events/logs/diagnostics.
  Native and policy tests add expiry, context loss, scope substitution, collection
  bounds, duplicate identity, malformed values, busy/reentrant/late operations,
  cooldown, cancellation and repeated cleanup notifications.
- The actual `ManagementClient` tests verify the fixed document and headers,
  request pacing boundaries, session substitution, operation timeout, original
  request replay and entry-scoped DI identity. All wire responses are invented.

Early red runs established missing policy, provider, dialogue, native routing
and Node consumer. One focused coverage invocation preimported a dotted module
before the HA test fixture and encountered NumPy's duplicate-import protection;
directory-based coverage resolved that instrumentation problem. No integration
code was changed to suppress it. Admission fixtures initially called the catalog
with the wrong shape or assigned immutable entry options; tests were corrected
to the public HA update API and selected catalog. The actual REST non-admin test
first expected 403; the current HA endpoint returns 401, and a separate successful
authenticated `/api/` read proves the actor is logged in. Native-proof presentation
was then made explicit and the full suites repeated. These fixture/instrumentation
corrections are separate from provider acceptance.

## Compiled Chrome observations

The independent loopback fixture imports no production policy and has no provider
connection. Original bundle
`652c08c461e435a0692a153af113f8c2435a08bf2d815ef539d061809acd2ecd`
verified ordinary and SMS reads, keyboard submission, duplicate labels, literal
and unknown metadata, empty/unknown rosters, send/read failures, published
permission revocation and second-entry data. It remained visible at 245.408 s
and was absent when observed at 314.711 s. Provider-fixture read/SMS counters
did not increase during that real elapsed interval; local REST/catalog requests
remain distinct from provider operations.

Final bundle
`b6bead5b6a111daf8d9ccf47d092ee2f0883e83b2937adac18237c4d756c6d56`
adds explicit native-proof intervention. The final campaign repeats native-proof,
masked-phone/ACK/password-code, keyboard and second-entry reads, mobile light/dark
and real elapsed expiry, plus final literal/unknown/failure/revocation/disconnect
regressions. The final private view remained present at **284.332 s** and was
absent when observed at **300.273 s**, with no code input or console error.
Fixture provider counters stayed at four reads, one SMS and one ACK throughout
that interval; two additional local REST/catalog requests are not provider reads.
Both owned tabs were closed and the viewport override reset. Exact final
observations are retained in the owning receipt and its original UI JSON. Mobile checks use a 390 by 844 viewport; the
private region's client and scroll widths are both 358, with no horizontal
overflow. Synthetic light/dark JPEGs retain the actual compiled view.

An initial assertion read the shadow host's `innerText` and missed visible notices;
the actual shadow-piercing messages were then observed directly. A first screenshot
clip used viewport rather than document coordinates; it was corrected and the
retained card captures visually checked. Neither observation mistake changed the
product. Timer bounds are observation intervals, not a claimed exact firing time.
Fixture timings are not official-app/HA latency comparisons.

## Release and remaining acceptance

The [implementation plan](../superpowers/plans/2026-12-03-private-trusted-terminals.md)
tracks publication and cleanup. An immutable candidate must equal the validated
ZIP and exact-head Git before promotion; exact-head CI and runtime identity are
recorded in its owning receipt. Previous household `d0a9d00`, its rollback and the
latest verified source candidate remain protected until a replacement is verified.

Actual service entitlement, authenticated roster schema, provider dates/status,
challenge types/lifetime and equivalent provider timings remain household gates.
Any household rollout/private inventory read needs its concrete action-time scope;
preserve the management option, polling fallback, provider pauses and 30-second
spacing. Interior-total arming remains owner-reserved. Password recovery and all
terminal trust-changing operations keep their separate contracts. This delivery
does not complete the protected-administration family or the broad capability goal.

## Household preparation after synthetic acceptance

The exact runtime source `d1d0950602e730c7708fcdd5b494b1a6e3d174e5` passed
all seven CI checks in the draft toward develop. Its **222-file** archive is
459,655 bytes, SHA256
`277e6443bef9629ad8323be6f9cbe3bf7af16d6606df5ce0fea8fcd4decb591f`, and
matches the validated ZIP, immutable Git and worktree contents.

HA answered HTTP 200. Its existing authenticated Chrome terminal was used only
for local readiness and staging. Sanitized reads confirmed Core **2026.11.3**,
management **false** and the recorded household `d0a9d00` frontend hash. No private
browser image, account label, credential, token or raw terminal transcript was
exported. An initially premature hash observation was discarded; the completed
command's matching file/hash output established the actual installed revision.

The public GitHub source archive was independently downloaded with verified TLS
and checked against all 222 runtime members before HA obtained the same archive.
The HA stage verifies that download, builds only runtime files and verifies a
sorted path/content-hash manifest. It also retains a private copy of the active
component; its corresponding **188-file** source manifest matches `d0a9d00`.
No active runtime file, Core process, option, UUID, registry or polling setting
was changed. The prepared directory is
`/config/.my-verisure-terminals-d1d0950.jnpOai`; original sanitized readiness JSON
and source/manifest identities are retained in the owning receipt.

Activating this prepared source requires a Core restart. Temporarily enabling
management exposes protected account controls, so the browser policy requires
action-time confirmation before that access expansion. The concrete owner
request covers installation with the verified backup, restart and, if service
93 is available, a private read followed by restoration of disabled management.
It does not authorize credential or terminal trust changes. Any SMS remains
explicitly selected and acknowledged before requesting a fresh code. Native proof
ends with official-app intervention. This prepared stage is not a rollout or a
successful household terminal read.
