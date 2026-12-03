# Installation-user PIN contracts and construction checkpoint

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
original alias and original login. Main 46827's general diff can also remove
hardware, digital access, notification flags or personal-service invitations.
The required `UserInput` fields and a safe minimal PIN-only legacy payload have
not been established by a sanitized authenticated exchange or schema. Do not
guess a sparse payload, send a broad unvalidated object, or substitute one status
document for the other. The modern builder is not offered for an unknown rollout.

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
exactly `userId` and the two-field PIN input. The surrounding HA scope/actor,
session, protocol and SMS lifetime still need their own adapter implementation.
No service, native action or panel control exposes this constructor yet.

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
pacing/cooldowns and interactive expiry are not implemented by a delay function.
No real provider/app latency comparison is available for this operation.

## Executed independent construction verification

The focused policy suite passes **59 cases**, measuring all **120 executable
statements and 36 branches** with no exclusions. It covers malformed/unknown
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

Full integration/REST/compiled UI, legacy schema and rollout selection, scoped
SMS/status/readback orchestration, the owner's confirmation decision, household
acceptance and equivalent provider timings remain in the
[implementation plan](../superpowers/plans/2026-12-03-protected-user-pin.md).
Browser credential entry/change is reserved for owner takeover. Interior-total
arming remains reserved to the owner throughout the original capability goal.

## Repository checkpoint verification

The full pinned HA 2026.11.2 suite passes **3,267 cases in 63.23 seconds**.
All **38 critical modules**, **3,880 statements** and **1,358 branches** measure
complete executable coverage. Mypy passes **401 source files**; critical lint,
architecture and documentation checks pass. The compiled consumer remains byte-
identical to `5ba8163`, so its 121 Node cases and compiled Chrome acceptance
are unchanged-consumer evidence, not a PIN renderer claim. Source/archive/CI
identities and cleanup belong to the owning compact receipt. No interactive
PIN delivery or household acceptance is implied by this construction checkpoint.
