# Password and trusted-terminal contract readiness

Date: 2026-12-03. Evidence is anonymous public ES client source and isolated
expressions evaluated with invented inputs. No account password, terminal roster,
pending authorization, SMS, grant or private traffic was requested. No production
code, credential, household option or runtime changed in this checkpoint.

This continues the [administration contract inventory](2026-12-03-protected-administration-contracts.md).
The [owner's Comfort observation](2026-12-02-connected-hardware-readiness.md)
remains separate: its welcome card is built from forecast city, temperature and
humidity, with an empty observed indoor-device list. A weather locality does not
identify a Home Assistant area or a physical temperature sensor. The provider's
locality-selection mechanism remains unverified.

## Source identity and inspection

Two anonymous, TLS-verified downloads of the pinned public
[3.9.0 main bundle](https://customers.verisure.es/3.9.0/static/js/main.92db4f09.js)
matched 1,863,042 bytes and SHA256
`08415ec41c6341df5a713a181153dadbf0cda380d3ba50e23f00a30722063b23`.
The second download followed discovery of the password caller in the first.
The complete source existed only in process memory; focused excerpts were kept.
Embedded public environment configuration was excluded from the new evidence.
No account cookie or authentication header was used. Previously pinned lazy
assets were inspected locally, without executing the application.

| Source | Relevant observations |
|---|---|
| Main 61347 | Password expression, validation message and repeated-value helper |
| Main 87294 / [lazy 9663](https://customers.verisure.es/3.9.0/static/js/9663.4b612ea2.chunk.js) | Installation-user password request, private fields, workspace selection, native follow-up and navigation to login |
| Main 57375 and 42657 | Personal-service password document and its workspace-header caller |
| Main 94894 | Post-change native biometric helper; its underlying bridge semantics are not fully established here |
| Main 36315 and 98338 | Day-based expiry helpers and tolerant date parsing |
| [Lazy 8461](https://customers.verisure.es/3.9.0/static/js/8461.4b0494bd.chunk.js), modules 48461, 4263, 92684 and 36637 | Terminal roster, edit/revoke/enroll actions, pending grants and display filtering |
| [Lazy 7719](https://customers.verisure.es/3.9.0/static/js/7719.144d48e0.chunk.js) | Account entry point, shared terminal documents and separate biometric setup mutation |

The new focused main 42657 extraction is 14,245 bytes, SHA256
`f569f63c2e12b665c3124f0e3d638a4777e985cb0a4e0d85c4e455d5a9af8e35`.
Main 98338 is 1,107 bytes, SHA256
`984531689a0f59a3180f46cbfce6bb4dbf5fa1c48a88f2d05db7f45dae1fa64b`.
Existing source identities are recorded in the earlier report. Extraction offsets
use Unicode code points in the decoded main bundle, not UTF-8 byte positions.

## Two password operations and their scope

The installation-user screen uses `mkChangeUserPassword` with
`xSResetPass(newPwd, numinst)`. It accepts a new password and repetition in private
fields; the repetition is local and is not sent by this document. The installation
number comes from the current workspace, including a Guardian-workspace fallback.
The personal-protection variant also supplies `insNumberMandatory` in request
context. No arbitrary target user ID is an argument to this reset operation.
This is not evidence that an owner may reset any selected user's password.

On `res = OK`, lazy 9663 awaits main 94894's native biometric helper, announces
completion, invokes bridge export `Qp` and then navigates to login. The helper
uses the captured new password with native exports `FU`/`Ww`, falling back to
`Fn` when unavailable or unsuccessful. These calls must not be copied into an HA
web form as if a local biometric device were available. Native cleanup details,
server session invalidation and HA credential recovery still require verification.

The personal-service document `mkSendChangePassword` instead sends
`xSSendChangePassword(newPassword, newPasswordRepeated)`. Its main 42657 caller
does provide `context.headers.insNumberMandatory`, despite the absence of
`numinst` from the GraphQL variables. This corrects the incomplete inference that
this operation is scope-free. The caller's user-management data chooses a Guardian
or Families workspace. Password submission includes neither a selected user ID
nor the installation-user `newPwd` field. Name/contact edits in that same modal
have other documents and target arguments; those do not establish password scope.

The observed personal-service password callback reports success on `OK` and
closes the modal through `onFinally`. It establishes neither independent secret
readback nor a new authenticated session. Exact subject identity, entitlement,
workspace admission, challenge transport and consent must be bound before HA
can expose this operation. The existing installation-bound management wire adds
installation/panel variables and headers; it must not be reused unchanged merely
because both password documents return `res` and `msg`.

Neither password can be compared through a plaintext readback. Provider acceptance,
credential persistence and independently confirmed reauthentication are separate
outcomes. A future HA flow must keep an accepted or ambiguous remote change from
retrying with old credentials, distinguish local persistence failure, and support
owner-driven recovery. It must not advertise “saved and verified” from `OK` alone.
No product choice about PIN confirmation also authorizes a password change.

## Password expression: observed behavior, not a server guarantee

Main 61347's normal password expression tests at least three of four ASCII-oriented
classes: lower-case letters, upper-case letters, digits and its enumerated special
characters (including the euro sign). Its length lookahead allows a match of
6–128 characters but has no end anchor. Consequently it does **not** implement a
128-character total-string ceiling. A qualifying 512-character invented string
and a qualifying first line followed by a newline both match the expression.
The four-character first-access expression is a separate validator.

The installation screen's save predicate uses the normal validator and the
nonempty equal repetition helper. The personal modal attaches the same field
validator but its visible save predicate checks changed data, nonempty repeated
passwords and equality. Whole-component input limits were not established here.
The server may impose additional constraints; these observations do not test it.
Any HA size/control-character bound must be explicit and tested rather than
claimed to be identical to an inferred official 6–128 whole-string rule.

## Terminal reads and authorization are separate operations

Service `REGDEVICES` maps to **93**. The terminal route supplies that service to
its presentation wrapper. The full `GetTrustedDevices` query selects `uuid`,
`alias`, `name`, `brand`, `OSVersion`, `status`, `biometric`, `timeStampLastAccess`,
`authorizationDate` and `expirationDate`. The small home selection is a different
projection. Neither service presence nor a successful roster query grants
permission to authorize, revoke or rename a terminal.

The lazy screen's transform preserves the current web/native device even when
its dates are absent. Other rows survive only when both authorization and expiry
are truthy. The displayed authorized collection is then filtered again by
authorization date. Empty, undisplayed, undated and expired are distinct facts;
this transform is not proof that the provider returned only authorized devices.
An HA inventory must preserve those distinctions, render labels literally, and
keep UUIDs and the full roster in its private flow rather than entity state.

`GetPendingAuth` requires an installation and device ID; test authorization adds
`authorizationType: TEST_AUTHORIZATION`. Its result contains `authId`, request
time and expiry. `UpdatePendingAuth` is a mutation with `accepted: AUTHORIZED`
or `UNAUTHORIZED`, that exact `authId` and a device argument mapped to `uuid`.
Reading this object is not accepting it. It is not a generic SMS or terminal
enrollment grant. This checkpoint adds no background pending-grant query or
automatic authorization; acceptance needs its own validated user intent.

### Editing may change trust

The observed terminal edit/enroll handler submits `UpdateTrustedDevice` with
installation, UUID, alias and **`revokeOtherDevices: devices.length > 1`**;
staff sessions additionally supply an operator. When more than one authorized
row is displayed, opening an editor first presents a revocation warning. The
same editor can offer reauthorization when expiry conditions apply. This is
stronger evidence than the label “edit” alone.

The document declares `onlyUpdateAlias`, but the inspected edit/enroll caller
does not set it. A declaration does not establish a safe alias-only variant.
Do not expose an apparently reversible terminal rename until an actual caller
or authenticated operation establishes that variant and its preservation rules.
Never derive `revokeOtherDevices` from the length of an HA-filtered collection.

`DeleteTrustedDevice` is a separate UUID/alias mutation with explicit confirmation
and a roster refetch. Revoking the current native device also invokes a local
bridge helper. Ordinary OTP, native proof, current-device revocation, enrolling
the HA transport itself and biometric setup require their own contracts.
Lazy 7719's `xSUpdateLoginBiometric` is a separate mutation and is not an alias
update or an acceptable HA fallback. No fake terminal identity or proof is used.

### Dates are display data until their transport is known

The official expiry helper combines missing expiry with a day-difference test;
the warning also depends on a resolved flag and a 90-day comparison. Main 98338
uses a tolerant date parser with Date, numeric, formatted and string paths.
These are UI observations, not a verified timestamp format, timezone or exact
authorization deadline. Preserve the provider value/provenance privately, retain
unknown dates, and do not infer an authorization grant from a display warning.
Local HA form leases must continue to use an exact monotonic deadline independent
of this calendar-day logic.

## Executed isolated checks and retained evidence

An isolated Node runner executed only the extracted password regular-expression
literal and the two terminal functions; it never executed the full client or
called the provider. All inputs are invented.

- **136 password cases** compare the actual expression with an independently
  expressed first-line/class-count oracle: 30 accepted, 106 rejected. Cases cover
  class combinations, short/long inputs, newline and Unicode distinctions.
- **Eight edit-handler cases** vary zero through three returned devices and
  ordinary/staff context. They confirm the revocation flag and absent
  `onlyUpdateAlias`; no mutation is sent.
- **Nine roster-transform cases** cover current/other device and absent/present
  date combinations, plus unchanged non-OK response identity. Date parsing is
  stubbed and is not claimed as executed official calendar validation.
- Two additional static assertions check the personal-workspace header and its
  password-only variable selection. These do not prove actor permission.

The private local evidence consists of
`/private/tmp/my-verisure-password-terminal-extra-official.json`, the runner
`/private/tmp/my-verisure-account-contract-oracle.mjs` and its result
`/private/tmp/my-verisure-account-contract-oracle.json`. They contain only public
source and invented data. Re-run with `node --check` followed by `node` on that
runner; no network or account session is needed. Their owning receipt retains
identities and verification output. These 153 isolated cases and two assertions
are not HA tests, production critical-coverage measurements, an SDK UI campaign
or household acceptance. Prior 969a4d4 runtime evidence remains its own checkpoint.

## Delivery order and acceptance gates

| Delivery | Required result before exposure | Current readiness |
|---|---|---|
| Private terminal inventory | Fixed read-only query, positive service/current HA administrator/owner scope, private bounded roster, unknown dates, exact entry/session lease and phase-owned acknowledged SMS; native and panel share admission | Public projection established; implementation and synthetic HA/REST/compiled acceptance remain independent next work |
| Terminal alias | Proven alias-only request with no trust/biometric changes, exact target and fresh preservation readback | Declaration only; alias-only caller/provider behavior remains unverified |
| Enrollment, reauthorization and revocation | Exact native/ordinary-proof contract, explicit resource/impact review, current/other-device semantics and authoritative reread | Static documents and UI side effects identified; proof, entitlement and authenticated lifecycle remain open |
| Installation-user password | Exact session subject/workspace, private collection, action-specific challenge, owner-driven reauthentication and local credential recovery | Request and native follow-up identified; authenticated scope, confirmation and recovery remain open |
| Personal-service password | Separate account/workspace transport, current subject, service entitlement/consent and confirmed session outcome | Workspace header found; subject, authenticated transport and recovery remain open |

Continue the independent private terminal read delivery while unsupported writes
stay unavailable. Missing credential proof does not block unrelated families or
the broad capability goal. The pending PIN confirmation decision and inline-key
household read question remain pending. No new household deployment, private
account access, SMS, credential change, terminal grant, arming action or merge
is implied by this contract checkpoint.

The subsequent [private terminal inventory delivery](2026-12-03-private-terminal-inventory.md)
implements the independent native/panel read, private ordinary OTP and explicit
native-proof intervention. The public-source checkpoint above remains historical;
trust-changing terminal actions and password recovery retain their separate gates.
