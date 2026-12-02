# Household device panel validation

Date: 2026-12-02, Europe/Madrid. HA Core: `2026.11.3`.
Status: corrected rollout, native options restoration and paired read acceptance
verified. Management and the empty automation grant list have been restored.
APP-9 and the persistent app-parity goal remain open.

## Initial rollout

The initial source was `4e1bc9c720b645cf5af3a20e25bcf250d520953d`.
All seven exact-head CI checks passed before installation. The normalized
production archive contained 188 runtime files, excluding tests/caches and
with owner/group names removed. Its SHA-256 was
`7814fabb043304ede7022f260aba258c0f053a3db337d26a708be1d232d61b0d`.

A direct restricted artifact transfer timed out without replacing any code.
The temporary server was stopped. HA File editor then uploaded the same package;
its checksum and all staged runtime checksums passed. `/config` resolves to
`/homeassistant`; a first file lookup did not traverse that root symlink.
No firewall or network protection was changed.

The prior `6ef06d0` directory remains in a private HA stage as the known-good
rollback. Core check passed, the active 188 files matched, and one Core restart
completed. A second post-restart verification again matched all 188 files.
Entry storage, credentials, device identity and provider settings were not edited.

Anonymous SHA-256 comparisons preserved all 28 earlier entity identity/name/area
rows and all 22 device identity/name/area rows. Thirteen supported program-read
buttons increased the entity registry total to 41. The non-secret option
projection matched exactly: management disabled, no automatic grants, push
enabled and ten-minute polling. The owner-only interior-total boundary remained.

## Initial UI and log observations

Chrome used a dedicated My Verisure tab group. The real administrator panel
loaded at `/my-verisure`, offered one ready installation for explicit selection
and rendered 21 physical-device cards. With management disabled it displayed
the reason and offered zero executable device actions. No private screenshot,
device label, installation title or registry identifier is retained here.

A 2,000-line Core sample contained 80 lines mentioning My Verisure, zero
My Verisure error/critical entries and zero explicit provider-pause signals.
A common Lovelace resource-load error had also appeared before opening the new
panel; its private URL is not retained and it is not attributed to the panel.

## Corrections found during acceptance

The native Configure link redirected to `/my-verisure` because the registration
declared `config_panel_domain`. That association replaced the options entry
point while this partial panel still relied on native options/private flows.
The corrected source removes the association; a red/green regression assertion
checks that the administrator sidebar panel is not a domain configuration panel.

Source inspection of the read-only installation also found that program results
were only rendered with write controls. The corrected renderer shows day/night
observations with read permission and keeps mutation buttons behind their own
permission. The native read button now projects only shared day/night/total
observations. Its regression verifies false values and excludes aliases.

Corrected source: `8ddd3f03c6ae50c53fe8ec7ba4e17666dfc7e263`.
Its normalized 188-file archive has SHA-256
`fb869abdbabc7cc09e84bcd35e9e7928782890531851872133190b199d00c907`.
All seven exact-head CI checks passed. The received archive, all staged files,
all active files before restart and all 188 files after restart/final acceptance
were verified. Core check and the corrected restart passed. Configure again
opened the native options form. The original `6ef06d0` rollback remains intact;
the intermediate `4e1bc9c` directory is retained privately until rollout review.

The complete corrected synthetic suite passed 2,275 cases, contextual coverage
and existing project gates. Type checking covered 355 files; critical lint,
architecture, documentation, dependencies and distribution passed. The 13 Node
controller cases retained 100% line/branch/function coverage, and the locked
bundle/licenses reproduced. Added native read-result lines and branch arcs had
zero misses. A compiled synthetic read-only fixture verified unknown, confirmed
false/true, failure/history, zero mutation buttons and separation from a writer
installation. These synthetic checks are not household provider-read acceptance.

## Paired program reads and restoration

The owner had authorized temporary management for read-only comparisons. The
options form retained an empty automatic-action selection. After management was
enabled and the entry was ready, the panel offered 13 program-read buttons and
26 day/night observation sections. It offered zero device mutation controls.
Native discovery likewise supplied 13 read buttons. This does not establish a
live writable target or explain the missing positive write eligibility.

One uniquely named MG/ShockSensor was matched between the installation-scoped
panel and HA's native device list. The label and registry identifiers were used
only for that UI selection and are not retained in evidence.

| Surface | Authoritative result observed |
|---|---|
| Panel explicit program read | Day participation true; night participation true; confirmed device-program source and observation time |
| Native device-page read button | Day, night and fixed total participation true in the shared Settings observations, with a new authoritative observation timestamp |

These values describe sensor participation. No alarm command was invoked.
The native operation started 93.25 seconds after the panel result was observed
complete, exceeding the 30-second separation. Exactly two manual program-read
controls were invoked; this is not a count of provider HTTP requests. Normal
polling and push remained enabled.

Native results were inspected through the entity's **Menu → Details →
Attributes → Settings** view. After the five-minute cache lifetime, current
values were null/stale while the separate last-confirmed values, device-program
source and timestamp remained visible. Expiry was observed without another
manual program read. Latest-timestamp propagation back to the already-open
panel was not proven: the immediate read after a local refresh still showed its
earlier observation before that asynchronous response was observed. Synthetic
shared-result and catalog tests remain the evidence for that publication path;
no stronger household auto-refresh claim is made here.

The panel command had an 8.074-second observer interval, including CUA input and
observation overhead. The native authoritative timestamp came from another host
clock. These are not comparable end-to-end performance measurements. An official
app sample and per-operation HTTP request counts remain open.

Management was then unchecked, submitted, and the final **Finish** confirmation
was closed. A fresh options form and persisted non-secret projection confirmed
management disabled, zero automatic grants, push enabled and ten-minute polling.
Final anonymous row comparisons still preserved all 28 earlier entity rows and
all 22 device rows. The registry held 41 entities and 22 devices. The final panel
rendered one ready installation and 21 cards with a disabled-management reason
and zero executable controls. The native read button was unavailable and its
Press button disabled.

A final 2,000-line Core sample contained 92 My Verisure lines, zero My Verisure
error/critical entries and zero explicit provider-pause signals. Only sanitized
counts, schema/result booleans and source checksums were retained. No private
capture, credentials, codes, tokens, real labels or raw logs were saved.

## Remaining scope

No provider write, new SMS cycle, alarm actuation, camera request, lock action,
appointment or guided battery case was used for this rollout. The previously
completed reversible key-alias cycle remains the protected live-write evidence.
PIN, keyword, password, terminal and other protected operations still need their
own official contracts. Embedded protected forms and the remaining panel families
remain open. Eligible partitioned-panel, indoor Comfort, Verisure camera/video
and Verisure lock targets have not been established in this installation.
No comparable official-app timing or request-count improvement is claimed.
