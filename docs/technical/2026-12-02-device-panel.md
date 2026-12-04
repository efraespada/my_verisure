# Physical-device panel and native controls

Date: 2026-12-02. Source follows `59f2d15` on the management feature branch.
This increment supplies a compiled product panel and native HA controls for the
four existing physical-device operations. Synthetic acceptance passed. The
corrected household runtime is `8ddd3f0`;
rollout, native options restoration and paired program reads are verified.
`6ef06d0` remains the known-good rollback. Broader APP-9 acceptance remains open.

A later branch increment embeds the existing protected key-alias REST forms
with synthetic UI and real HA transport acceptance. It is not yet a household
deployment. See the [inline alias report](../validation/2026-12-02-inline-key-alias.md).

## Shared actions and permissions

| Operation | Panel | Native HA device page |
|---|---|---|
| `rename_device` | Validated remote-name form | Configuration text entity |
| `get_sensor_modes` | Explicit read button | Configuration button |
| `set_sensor_modes` | Separate day/night controls | Separate nullable switches |
| `set_device_chime` | Explicit enable/disable | Nullable configuration switch |

All executions use the same administrator services, provider owner/resource
checks, entry management gate, origin policy and coordinator confirmation.
Native controls preserve the initiating HA context. Scripts retain automatic
admission and require the exact write grant. Discovery uses existing positive
capabilities independently of the global gate; disabled management leaves these
controls unavailable. Permission changes, stale snapshots, disabled/removed
registry targets and entry closing prevent execution. No startup or discovery
provider requests are introduced.

Native identities include the entry, opaque physical reference and field. They
attach to the existing physical device and preserve local names, areas, existing
alarm/camera entities and targets. New inventory rows add controls once. Ordinary
HA platform unload removes active entities/listeners; HA may retain unavailable
registry placeholders, which is not an active integration entity.

Both surfaces read `management_device_settings`. False, unknown, pending,
unconfirmed and stale values remain distinct. A failed edit never substitutes an
old inventory alias as current. Aliases incompatible with HA's native text
constraints are unknown in that entity; the catalog still displays its bounded
inventory label. Program/chime freshness and separate last-confirmed history
follow the shared observation policy. Chime is a completed panel command, not
independent chime telemetry. Confirmation does not add a redundant provider read.

## Panel lifecycle and frontend consumer

The administrator-only `/my-verisure` panel is registered at component lifetime.
Its local static path and sidebar registration are idempotent across entry
reloads. Another component's route is never replaced. Removing every entry leaves
an empty local installation selector; the component-owned path contains public
code/notices only. A changed bundle hash versions the module URL. No CDN is used.

The renderer selects installations explicitly, hides denied operations and
displays certainty, source and observation time. Entry selection is frozen during
a command; duplicate submission and late selection responses cannot redirect a
change. Failed or malformed results produce a fixed safe error and a local
catalog reconciliation, without replay. A protected intervention response is
shown without requesting SMS. Secret input is absent from this consumer.

The panel refreshes the local catalog every 15 seconds only while visible and
idle, and after an operation. These WebSocket requests do not query Verisure.
Disconnect clears the timer and ignores late replies. Existing provider polling
and push remain the update sources.

`frontend/` contains the source, synthetic transport, lock and build/check tools.
The shipped 54,005-byte module consumes `@vypdev/ha-ui@0.1.0-next.5` card/button classes
under caller-owned integration tags. It does not replace `vyp-*` registrations.
The package source was matched to upstream `d7495ca304e0aaece0ddd499e792094fa41e5f53`;
its npm SHA-512 integrity is pinned in the lock. Lit 3.3.3 and esbuild 0.28.2 are
also pinned. Upstream MIT/Apache/CC BY notices and the Lit runtime licenses are
included and compared with installed dependencies by `pnpm check`.

The Python harness now includes `home-assistant-frontend==20261028.6`, matching
Core 2026.11.2's own manifest. This exercises the real dependency setup rather
than replacing it with a fake frontend component. The earlier missing-assets
failure and a native post-save availability publication defect were identified
and corrected before acceptance.

## Verification

| Check | Result |
|---|---|
| Full pinned HA suite | 2,275 passed |
| Full contextual suite and existing gates | 2,275 passed |
| New native/panel adapters | 143 executable statements, 24 branches; 100% |
| Frontend controller | 13 Node tests; 100% lines, branches and functions |
| Python type checking | 355 files passed |
| Critical lint, architecture, docs and dependencies | Passed |
| Product bundle and license reproduction | Passed from locked sources |

HA cases include real native-platform service dispatch with administrator
context, automatic/non-admin denial, false/null state, pending/failure, role and
registry revocation, dynamic discovery, identity, platform unload, administrator
panel registration, route collision and HTTP asset delivery. The existing
critical authorization and mutation-builder complete-coverage gates remain.

Chrome acceptance used the exact product bundle with an isolated synthetic HA
transport: explicit selection, keyboard Enter producing one alias command,
Space producing one program read, confirmed false participation/chime, invalid
input producing no command, safe error/recovery, installation isolation and
permission revocation. Desktop light and 390×844 mobile dark rendering were
inspected; mobile document/scroll widths were both 390. Browser warnings/errors
were empty. All data were synthetic; temporary tabs and viewport overrides were
closed/reset. The fixture has no real HA or provider connection.

The owner's welcome-screen weather crop remains consistent with the previously
observed official forecast contract. A locality and temperature/humidity pair
do not establish indoor telemetry. No private crop, locality or measurement
values are retained here. See the [household hardware report](../validation/2026-12-02-connected-hardware-readiness.md).

## Delivery limits and continuation

This slice implements device settings in both surfaces. Inline protected SMS
forms and the remaining installation/account/media families remain APP-9 work.
The panel links to HA's existing protected reconfiguration surface; that link
does not claim embedded SMS completion. PIN, keyword, password and terminal
changes still require their own official contracts. Live writable targets,
other roles/hardware, latest-timestamp refresh across already-open tabs and
comparable official-app timing remain separate acceptance work. Interior-total
arming remains owner-only.

Continue toward the draft PR to `develop`, then the later `master` delivery;
neither this report nor synthetic success closes the persistent parity goal.

## Household rollout follow-up

The initial `4e1bc9c` rollout completed Core check and restart on household Core
2026.11.3. All 188 runtime files matched the received archive. Hash comparisons
preserved all 28 earlier entity identity/customization rows and all 22 device
rows; the non-secret management, automation, push and polling options matched.
The panel rendered one explicitly selected installation and 21 physical cards,
with no executable actions while management was disabled. Thirteen supported
program-read buttons brought the entity registry total to 41. No provider write
was performed. A 2,000-line Core sample contained 80 My Verisure lines, zero
My Verisure error/critical entries and zero explicit provider-pause signals.

This acceptance found a navigation regression: assigning `config_panel_domain`
redirected HA's native Configure action back to the partial custom panel. The
follow-up removes that association and adds a failing-then-passing registration
assertion, preserving the native options/private flow entry points.

The read-only household presentation also exposed an inspection finding: program
values were rendered only alongside write controls, and the native read button
did not project its result fields. The follow-up renders day/night observations
whenever program reads are permitted, while keeping mutation buttons conditional
on write permission. The native button exposes only the shared day/night/total
observations; aliases and unrelated fields are excluded. Regression tests cover
false values and the allowlist. A compiled synthetic read-only fixture confirms
unknown, confirmed false/true, failure/history, zero write buttons and isolation
from an installation with write permission. Corrected household rollout, native
options, two explicit program reads and final
management restoration are verified in the [household report](../validation/2026-12-02-device-panel-ha.md).
The same 22 devices and earlier 28 entity identities/customizations were preserved;
13 read buttons brought the total to 41 entities. The household offered no device
mutation controls; their live acceptance remains open. Native stale/null state
and separate last-confirmed history were observed after expiry. Latest-timestamp
refresh across the open tabs was not proven. Broader APP-9 work remains open.
