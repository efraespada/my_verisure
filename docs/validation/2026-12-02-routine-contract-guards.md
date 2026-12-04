# Routine contract guards: source checkpoint

Date: 2026-12-02. Branch: `feature/app-capability-implementation`.

This checkpoint hardens existing provider actions before the separate routine
panel/native-observation work in the [implementation plan](../superpowers/plans/2026-12-02-routine-management-surfaces.md).
It does not complete that plan, change the household, enable management, accept
terms, activate a routine or operate an alarm/lock. The last verified household
runtime remains `d0a9d00`, with management disabled. Its pending key-list-only
approval is unchanged.

## Official contract observations

The public [routine client](https://customers.verisure.es/3.9.0/static/js/1243.845e08be.chunk.js)
has SHA256 `7d18123ea2282b3e54d95a89a79f15426ce2da9647f7f9f67335cb636be004f9`.
It keeps scheduler, reminder and lock sources separate. The public
[notification form](https://customers.verisure.es/3.9.0/static/js/3315.bcff70c2.chunk.js),
SHA256 `2db0d6969d1982b2ebb98c9f55651f2c1a6de6303ab7e1413d5a3bdbd1b07a73`,
submits an explicit `notify` boolean through `xSNotifyScheduler`. This setting
is independent of program activation.

The public [main client](https://customers.verisure.es/3.9.0/static/js/main.92db4f09.js),
1,863,042 bytes, SHA256
`08415ec41c6341df5a713a181153dadbf0cda380d3ba50e23f00a30722063b23`,
selects `onFly`, `cancel`, `postpone` and `postponeTime` in `ProtectMe`; the
supported name-edit mutation does not include those fields. The existing
integration had omitted them from rename eligibility. Ordinary false/null
state is now required; active, absent or malformed override state prevents a
name edit. This does not claim that the backend would reset an override, or
that the preservation semantics of those variants are proven. The official
weekday helper indexes Monday through Sunday; that observation is retained for
the following presentation work, not claimed as a shipped calendar.

## Synthetic red/green evidence

Nineteen initial regressions failed on the previous source: eleven special or
unreported reminder states still supplied an editable reference, and eight
invalid/changed displayed baselines were ignored by reminder/preference writes.
After the guards, those cases passed without mutation requests on rejection.
A separate duplicate-identity case reproduced ambiguous offered references and
now withholds both reference and state digest. Another policy regression proved
that the former time regex accepted a non-ASCII digit; the provider time builder
now accepts ASCII clock digits only.

The reminder digest covers installation, provider identity and all supported
canonical fields. Equivalent supported date spellings share a digest; changing
name, condition, activation, dates, weekdays or time changes it. Four-digit years
remain padded without converting dates across time zones. Neither the reference
nor digest grants permission; fresh owner/service/legal checks remain required.
Successful rename responses add the resulting `reminder_state`.

An optional `expected` is checked against the fresh definition/preference before
the same-value shortcut. Stale caller views therefore cannot be silently
accepted as no-ops. Older explicit callers may omit the baseline. After a
mutation, the existing new read still verifies the full supported definition;
a special state appearing in that read cannot be reported as confirmed.
No failed/ambiguous operation is replayed.

## Verification scope and remaining acceptance

Focused provider, policy and actual HA service-dispatch tests passed 461 cases.
Both the reminder builder and provider adapter measured complete executable
line/branch coverage in that run. The full pinned HA suite passed 2,668 cases in 43.12 seconds, including the
notification and project gates. All 26 critical modules measured complete
executable line/branch coverage (2222 statements, 816 branches). Type checking
covered 371 files; lint, architecture, documentation and dependency checks passed.
Source/archive and exact-head CI results belong to the delivery receipt. The critical coverage gate now includes
the complete reminder policy, rather than relying on aggregate coverage.

All data and transport replies were synthetic. No private UI/capture, credential,
provider account data, household query or write was used. The existing public
contracts gain selected fields, not another request: pre-read conflict and
same-value no-op each need one provider read; a changed supported mutation keeps
its pre-read/write/readback sequence. Invalid baselines fail before provider
access. No comparable official-app operation/timing was performed.

Routine panel/native observations, legal-state presentation, native preference
controls and complete renderer acceptance remain in the plan. Effective time
zone, DST, activation, calendars, special reminder states, broader scheduling
mutations, live changed-value acceptance, review/promotion and deployment remain
open. Notification read/no-op household evidence is still the separate dated
[earlier report](2026-12-01-installation-management-ha.md).

The first full run also exposed an unrelated unstable delay-policy test: it
looked for numeric setting text in the default object representation, and a
memory address happened to contain those digits. The test now compares the
intended default-representation contract, without changing production delay
behavior. The repeated full suite above includes that correction.
