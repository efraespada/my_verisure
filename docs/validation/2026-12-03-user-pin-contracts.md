# Installation-user PIN contracts and private operation workflow

## Evidence boundary

This continues the [protected administration research](2026-12-03-protected-administration-contracts.md).
Anonymous public source and invented offline cases are the only evidence here.
No account roster, PIN, terminal inventory, provider challenge or private traffic
was fetched. No household management option, credential or device assignment
was changed. The household remains at `d0a9d00`; the published interactive
codeword candidate at `5ba8163` remains separate.

The public [3.9.0 main bundle](https://customers.verisure.es/3.9.0/static/js/main.92db4f09.js)
was reverified with normal TLS, no cookies/authentication and no redirects:
1,863,042 bytes, SHA256
`08415ec41c6341df5a713a181153dadbf0cda380d3ba50e23f00a30722063b23`.
The [user detail chunk](https://customers.verisure.es/3.9.0/static/js/8956.91bfb1db.chunk.js)
retains SHA256
`5d1417b11a98eada832470437faf602169dd24f0dac89458e62c9d600ce67f2b`.
Source is inspected/parsed without executing the full bundle. Only isolated
pure PIN expressions are executed in the offline comparison described below.
Public environment configuration is excluded from retained focused excerpts.

## Route, actor and protocol selection

Main 47378's owner hook compares the selected installation role with `OWNER`.
User detail lazy8956 permits the owner to edit eligible user devices, suppresses
the devices section for `MINIMUM`, and uses separate role predicates for arm
permissions. A PIN edit is not evidence for granting digital access, changing
roles, arm permissions or tracking. The HA owner/administrator policy remains
stricter than the app's separate own-user exceptions.

The devices section consults `update_users_devices_rollout` (main 83144 export
`ZC`). Main 9177's boolean selector reads session feature flags and defaults to
false on failure. The rollout selects a wire/UI contract; it is not an actor
authorization grant. HA currently lacks this web rollout state. No Firebase or
other new origin was queried, and no flag was inferred from panel identity.

| Variant | Caller and document | Confirmation |
|---|---|---|
| Positive modern rollout | Lazy8956 `EditUserDevices`; main 87294 `xSUpdateUserDevices(numinst, userId, input: UserDevicesInput!)` | `res`, `msg`, `referenceId`; main 40858 `xSUpdateUserDevicesStatus(referenceId)` has no counter argument |
| Other/default rollout | Main 65739 generic user editor; main 87294 `mkEditUser` → `xSEditUser(numinst, panel, input: UserInput!, dataToUpdate, alias, userToOperate)` | Main 40858 `xSEditUserStatus(referenceId, counter)`; its input and target contract differ from the modern path |

The legacy caller passes a filtered full user object, changed-field names, the
original alias and original login. Main 46827's normalizer/diff establishes the
default PIN-only projection: preserve all requested contact/access/notification
and schedule fields, project assigned hardware metadata, supply the new `pin`
and `codeDuress`, and select exactly those names in `dataToUpdate`. It also
supplies an empty `password` outside the changed selectors. This is a static
client contract, not authenticated schema/server acceptance.

The typed default builder accepts only that bounded fixed projection and a fresh
equal original. An independent counterexample found that conventional `tag` and
`ngsTag` together make the official generic normalizer add an incidental hardware
removal. That contradictory baseline stays readable but cannot be edited through
this builder. A PIN-only intent never inherits that removal. The modern minimal
two-field builder remains distinct, without automatic protocol fallback. The
trusted application can explicitly select the observed default contract; this
does not claim HA has retrieved the account's actual rollout flag.

## PIN and duress are one explicit intent

Main 46827 exports PIN length four, preserves leading zeroes, and derives the
duress code by adding two modulo ten to the last digit. Main 61347 validates
the digit/length rule and four explicitly forbidden values. The UI in main
95093 updates PIN and derived duress together. `MODPRO` hides the duress display
through main 75785's panel helper; hiding does not demonstrate a different
mutation or permission to omit duress.

The modern builder in lazy8956 sends `code` and `codeDuress` when a new PIN is
entered. Empty values can remove an existing PIN. Separately computed
`tagId`, `keyfobId` and `ngsId` differences can reassign/remove hardware. A
PIN-only HA intent must include exactly the new code and derived duress, with
explicit review, and exclude these assignment fields. Existing PIN presence
does not prove a no-op because the old secret is unreadable.

The current pure `user_pin.py` implementation bounds private requested metadata,
keeps unknown presence/assignment distinct from absence, rejects duplicate user
IDs and requires a positively selected modern protocol for its constructor.
It rejects `MINIMUM`, unknown roles, unknown PIN presence or an assigned device
without an identity. It rechecks the complete observed baseline before building
exactly `userId` and the two-field PIN input. The private application and HA adapters now bind actor freshness, installation,
session, panel/capabilities, protocol, baseline and request identity.
No ordinary PIN service exposes these constructors. Private native/panel reads
and the separately gated prepared edit are recorded in the
[form acceptance report](2026-12-03-private-user-pin-forms.md).

## Operation completion and readable evidence differ

The official `mkUsers` → `xSUsers(numinst, panel)` document (main 40858) returns
user ID, role, alias/login, app access, PIN presence, device assignments and
other access metadata. It returns neither the old PIN nor the saved PIN or
duress value. The detail component performs a no-cache users reread after an
update. A fresh positive `hasPin` proves presence; it cannot compare the requested
secret. An authenticated operation reference can separately prove completion of
the exact submitted request. Do not label presence alone as a verified PIN value.

A product question remains pending: whether to expose operation-confirmed plus
presence/preservation-checked results explicitly, or retain read-only behavior
until a stronger confirmation exists. The preselected option and elapsed time
do not resolve that question and authorize no real credential change.

Main 75519's shared mutation/status hook immediately completes an `OK` response
without a reference, or polls the returned reference before completion. Main
33300 distinguishes `WAIT`, `OK`, `ERROR` and an invalid result. Its schedule is
ten 1-second, eight 2.5-second and six 5-second intervals, with a bound constant
of 24. The generic hook checks the bound after transport, so that constant must
not be claimed as an observed server retry policy. The proposed HA pure policy
caps requests locally at 24 and requires a separate operation deadline; transport
pacing/cooldowns still apply independently of application delays.
No real provider/app latency comparison is available for this operation.

## Executed independent construction verification

The original modern-policy checkpoint passed **59 cases**, measuring its then
**120 executable statements and 36 branches** with no exclusions. It covers malformed/unknown
resources, duplicate targets, immutable construction, direct attempts to forge
completion, stale baselines, preserved assignments and private representations.
Empty labels, unavailable values and unsupported roles remain distinguishable.
Dispatch acceptance, reference-pending status and preservation reads are distinct
types/methods, not an assertion that the PIN value can be read.

An independent offline oracle evaluates the exact public validation/matcher/
duress expressions in an empty Node VM, with translation replaced by a fixed
invalid marker. It executes no full bundle, account code, HTTP or browser.
All **10,000 four-digit candidates** match the HA constructor: **9,996** accepted
and **four** rejected; every accepted derived duress value matches. The ordered
oracle result SHA256 is
`d8993fbbd124152bf70b92e291a1acb0e9777e6748be771a9fe2342f32e88ccf`.
The owning local receipt retains expression/source identities and reproduction
inputs. These are exhaustive synthetic construction checks, not PIN hardware
acceptance or an authenticated provider exchange.

## Default-constructor independent evidence

The new invented fixture and isolated exact official normalizer were compared
across **1,008 combinations** of hardware, PIN presence, app access, notification
flags and candidate PINs. **756** safe projections match byte-equivalent parsed
wire objects; **252** contradictory dual-tag cases are rejected before mutation.
The ordered result SHA256 is
`74067413f5fd286555ba0049eed86ae68c4a032ebddbcbbe59d230e61d50a6fe`.
The case corpus SHA256 is
`adf645bd510af49771a0dd28c53e8204f8fe0031dc913c30dbae4c201f05bc88`.
The isolated Node harness substitutes generic deep-equality/omit helpers and
executes no full application, network or account code. It establishes client
projection agreement, not provider validation or account eligibility.

## Private transport and orchestration

`private_sms.py` shares the previously implemented codeword OTP policy through
nominal request subclasses. A codeword proof cannot continue a PIN packet.
Each proof is bound to the exact original object and frozen five-minute deadline;
one selected masked phone, acknowledged delivery and one code replay are allowed. Deadline validation compares against the original factory addition,
not a subtraction that can round 300 seconds upward. CI reproduced this at a
short runner uptime, affecting PIN and codeword challenge creation; a fixed
`212.0007` clock reproduces the rejection offline. The regression accepts that
exact factory deadline and rejects even its next representable extension, without
adding clock grace or extending the scope.
Native device/biometric proof remains unsupported. Ordinary automation receives
no PIN action. Shared response decoding requires the exact failed GraphQL root
and single ordinary-OTP error; partial/foreign/error responses cannot confirm it.

`UserPinAuthority` bounds registered forms and revisions per entry; dispatch
revokes competing old forms while its own original lease may finish. Private
collections reject duplicate identities, more than 256 users and aggregate
legacy snapshots above 1 MiB. No roster or intent enters ordinary entity state,
options, events, public catalog or diagnostics. The transport independently
compares its actual installation/session/capabilities with the original scope
before wire admission, alongside the coordinator's current owner/entry checks.
A synthetic cross-context regression reproduced an incorrectly paired transport
context before this guard; it now fails before any provider request.

`user_pin_dialogue.py` owns initial read, exact-target fresh preflight, one write,
reference status and independent readable-preservation confirmation. Every phase
can have its own SMS continuation. A challenged write repeats its preflight
before using the original code. If that read also needs SMS, the entered write
code is discarded; the original acknowledged proof is held, and the owner must
re-enter that code after the distinct query proof completes. No code/hash is
borrowed and no accepted mutation is resubmitted. Provider invalidation of the
older proof remains an unverified concurrency limitation; failure reconciles
rather than resending or compensating automatically.

Status reads consume at most **24 actual query attempts**, including challenged
queries and their code replays. The original default-protocol counter stays
unchanged on a replay. The observed 1/2.5/5-second delays and status transport
share **65 seconds of active work**; human SMS waiting pauses that budget while
the original absolute five-minute lease keeps running. Late completion, backward
clocks, exhaustion, unsupported proof, failure or cancellation close the private
intent. A 24th challenge is discarded without offering a useless SMS, and a
24th WAIT stops before another delay or request. Provider cooldowns and shared
transport pacing remain independent, stricter bounds.

The coordinator holds the common operation lock for each uninterrupted logical
chain, logs in once per chain and releases it for interactive SMS. Admission is
rechecked before each wire step and publication. Results distinguish acceptance,
operation completion and preservation checks. `operation_confirmed` means only
those last two proofs; the saved secret value remains unreadable.

The [prepared native/private REST/panel presentation](2026-12-03-private-user-pin-forms.md)
now has synthetic acceptance with read-only production admission. The owner's confirmation decision,
authenticated schema/rollout acceptance, household validation and equivalent
provider timings remain in the
[implementation plan](../superpowers/plans/2026-12-03-protected-user-pin.md).
Browser credential entry/change is reserved for owner takeover. Interior-total
arming remains owner-reserved throughout the original capability goal.

## Repository checkpoint verification

The full pinned HA 2026.11.2 suite passes **3,502 cases in 61.81 seconds**.
All **44 critical modules**, **4,572 statements** and **1,592 branches** measure
complete executable coverage. Mypy passes **415 source files**; critical lint,
architecture and documentation checks pass. The compiled consumer remains byte-
identical to `5ba8163`, so its 121 Node cases and compiled Chrome acceptance
are unchanged-consumer evidence, not a PIN renderer claim. Source/archive/CI
identities and cleanup belong to the owning compact receipt. No interactive
PIN delivery or household acceptance is implied by this private-backend checkpoint.
