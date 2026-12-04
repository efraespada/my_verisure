# Panel delay controls: synthetic implementation and acceptance

Date: 2026-12-02. Branch: `feature/app-capability-implementation`.

This increment adds shared legacy and partition/mode delay observations, native
installation-device read/select controls and panel editors. It also corrects the
legacy setter: mutation status had returned requested values without reading the
saved configuration. No household permission, delay, alarm or other provider
setting was changed by this campaign. The current household runtime remains
`d0a9d00`, with management disabled; its separate key-list-only approval request
remains pending. This source increment is not deployed there.

## Contract and safety

The existing official contracts and household four-field FAST reads are recorded
in the [settings SDD](../../specs/installation-and-device-settings.md) and
[hardware readiness](2026-12-02-connected-hardware-readiness.md). The panel shown
in the household still uses the legacy contract. A compatible partitioned
Verisure panel has not been identified. Nuki/Reolink devices belong to other HA
integrations and do not provide evidence for these Verisure contracts.

An immutable edit policy accepts exact offered integer values, rejects unknown
fields/booleans and optionally binds the whole current resource as `expected`.
The existing public actions remain compatible without this optional baseline;
both interactive surfaces always provide it. A legacy setter reads all four
current times, rejects an expected-state conflict before mutation, skips a
same-value mutation and otherwise requires an independent fresh four-field read
matching the desired program. Partition edits preserve unrelated fields/modes
and use the same expected-state and fresh-readback rules. No write is replayed.

The regression was reproduced against the previous commit's legacy `_delays`
method in an isolated subprocess: an acknowledged mutation followed by a
different fresh program did not raise. The corrected client rejects that case.
Tests additionally cover unavailable baselines, malformed values, missing
permissions, failed readbacks, provider pauses and same-value no-ops.

## Shared results and HA behavior

`PanelSettingsState` owns bounded records per installation/panel/session and
stable partition/mode identity. Pending intents are single-use and bind the
concrete change. A whole read replaces the observed inventory; a confirmed write
updates only its resource. A partition write never re-dates another mode or the
whole-read receipt. Unknown and zero differ. Current observations expire after
five monotonic minutes and retain separately dated successful history. Failure
or cancellation clears current authority; session, panel or permission changes
discard it. Late/superseded results cannot publish.

The HA adapter owns one expiry timer and coalesced local notifications, with no
provider poll or durable settings cache. Entry cleanup drains operations and
closes the adapter. The coordinator uses the existing operation/publication
locks and generation guards. The administrator-only catalog exposes the same
observations and current effective choices as native controls.

The native read button and selectors attach to the existing installation device.
They preserve unique IDs and user names/areas. Partition labels follow later
confirmed resource labels without changing identity or user overrides. Discovery
uses cached positive entitlements and performs no request; partition selectors
require observed resource IDs. Setters require a complete current baseline and
allowed choices. Disabled/unloaded entries, missing/disabled registry devices,
stale data, revoked roles, unknown fields and expired results are unavailable.
Original HA contexts flow through the same administrator services: automation
writes still require exact opt-in, and challenges terminate with intervention
required without sending an SMS.

## Compiled UI observations

The checked-in compiled ha-ui consumer was exercised in an isolated Chrome demo
with synthetic HA responses and no provider connection:

- Selecting/opening an installation performed zero service commands. An explicit
  legacy read displayed four times and the offered seconds. A keyboard edit
  changed one time from 30 to 60 seconds and displayed a verified result.
- Switching installation cleared the resource view. An explicit partition read
  displayed two distinct modes. Editing the first entry time to 90 seconds
  preserved its other field and both values/timestamps of the second mode.
- Expiry removed current values and disabled editors while preserving dated
  history. An explicitly failed read showed unconfirmed observations, with no
  automatic retry. A subsequent private key form disabled the time controls and
  was cancelled without an alias submission or SMS.
- Revoking the synthetic management permission and refreshing the local catalog
  removed the controls. Five explicit synthetic commands produced five service
  commands and zero synthetic SMS. Background catalog refreshes remained local.
- A 390 × 844 dark-theme view showed the target labels and controls without
  horizontal overflow (`scrollWidth == clientWidth == 390`). Enter activated read
  and save; the viewport was reset and the temporary tab closed.

The JavaScript delay projection additionally rejects malformed identities,
ambiguous resources, out-of-range options, stale/future receipt times, changed
baselines and unexpected result fields. It reconciles once locally after every
explicit operation. Current values do not become optimistic saved values.

## Verification and limits

The full pinned HA suite passed 2,451 cases in 32.66 seconds. Notification
complete-coverage and project critical-module/baseline gates passed, including
all 22 complete-coverage modules. Node verification passed 55 cases with 100%
executable line, branch and function coverage across all four policy/controller
files. The renderer is covered by the distinct compiled-browser observations
above, not by that Node coverage percentage. Exact-head CI is recorded with the
delivery. The catalog, SDD, service object examples and native English/Spanish
labels are part of the change.

Household delay/native-panel read acceptance for this build, authorized reversible
delay writes, partition hardware and matched official-app/HA timings remain
open. There was no official delay operation in this synthetic campaign, so no
equivalent latency claim is made. The provider readback adds necessary requests;
discovery/expiry/local catalog refresh add none. The broader settings capability,
APP-9, draft PR promotion and persistent goal remain incomplete.
