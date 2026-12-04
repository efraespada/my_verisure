# Verisure SVK keypad sound edit

## Official web evidence

The public 3.9.0 Sound and Volume form sends the entry/exit, general and voice
presets together for one changed keypad zone. Module 75519's exported update
helper uses `xSUpdateSVKConfig(numinst, zoneId, input: XSUpdateSVKConfigInput!)`.
It completes an immediate response without a reference. When a reference is
present, it reads `xSUpdateSVKConfigStatus(numinst, referenceId, counter)` from
counter one. The shared policy in module 33300 advances on `WAIT`, ends on
`OK` and treats `ERROR` or an unrecognized status as a failure. The web form
then renders the result from the update/status response. The public source
shows the update form's grant and rollout, with no established SMS sequence
for this operation.
[Sound and Volume form](https://customers.verisure.es/3.9.0/static/js/4147.beaf520e.chunk.js) · [Official main](https://customers.verisure.es/3.9.0/static/js/main.92db4f09.js) · [Asset hashes](2026-12-04-svk-sound-levels.md)

## Home Assistant behavior

The installation and keypad buttons open the same private panel view. Opening
the view makes zero provider calls. An explicit read requests one selected
keypad under the active management, administrator, owner, service 508 and
registry checks. Complete preset values and a reported serial create a
single-use five-minute review. The cached review stores an opaque token and
a fingerprint of the levels and reported identity. It binds the actor,
provider session, installation and keypad. Incomplete readings remain visible.

Saving consumes the review and compares it against a fresh read of that same
zone and serial. Equal values end after preflight. A changed value sends the
three validated presets to the reviewed zone once. A reference starts the
shared paced status loop. Provider completion requires a fresh readback that
matches all three presets and the serial before HA reports success. The
observed provider input carries no conditional revision. Expiry, permission
loss and an uncertain result require a new explicit read. A verification
challenge surfaces the official-app continuation. The edit is interactive.

The explicit fresh review and readback add two targeted reads to a successful
change. The panel omits the official view's eager enumeration of all keypads.
Authenticated comparative timing remains open with eligible hardware.

## Synthetic verification

The complete HA Core 2026.11.2 run passed 5,758 Python tests. The keypad
policy, native link and HTTP view covered all 221 statements and 48 branches.
The reused private HTTP admission and bounded JSON body reader covered all 52
statements and 14 branches. The panel and device links issue zero provider
requests on open. The actual HTTP route tests assert the exact projected
packets, a `WAIT` followed by `OK`, immediate completion, synchronous no-op,
competing changes, the wrong keypad, expiry, backoff, actor/scope checks,
response mismatch and intervention before and after acceptance.

All 293 frontend tests passed with complete measured line, branch and
function coverage. The compiled Spanish panel started with zero requests,
read only the second keypad, enabled Save after selecting voice 75 dB, and
showed the matching confirmation with entry/exit 62 and general 77 unchanged.
It displayed an incomplete read without a save control, reported an explicit
verification challenge and removed all controls on admin revocation with no
extra request. The browser reported zero console errors. Bundle SHA-256
`e0d4383f679213f5d972b51521631e8c9de30e3ebbc40397f33de379535da133`.

All 293 runtime package members matched the candidate tree. Core 2026.11.3
passed 44 selected keypad and installation-alias HTTP tests. An isolated Core
2026.11.3 boot served the exact candidate panel and required authentication
on the edit route. The documented `d0a9d00` rollback served its exact panel
with the edit route absent.

## Household acceptance

The household device inventory has 22 My Verisure devices and supplies no
positive identification of a compatible SVK. The live rollout, grant,
write, fresh provider values, physical sound and comparable timing need an
eligible device. The household alarm and settings were untouched in this
verification.
