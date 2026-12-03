# Verisure installation alias

## Public official web source

The 3.9.0 installation profile reads `InstallationFullData` and passes the
observed `installationNumber` and alias to the alias editor. The editor uses
`SECONDINSTALLAD` (installation service 90) and submits
`xSUpdateInstallationAlias(numinst, alias)`. The UI uses JavaScript string
length, requiring one to 15 UTF-16 code units. A successful response updates the
local app selection. The save path does not independently confirm the remote
alias. Removing an installation is a separate action in the official screen.
[Official main bundle](https://customers.verisure.es/3.9.0/static/js/main.92db4f09.js)
· [Official installation profile](https://customers.verisure.es/3.9.0/static/js/7483.93fffcc5.chunk.js)
· [Official alias editor](https://customers.verisure.es/3.9.0/static/js/9899.ce9e16b1.chunk.js)

The main asset SHA-256 is
`08415ec41c6341df5a713a181153dadbf0cda380d3ba50e23f00a30722063b23`.
The alias editor SHA-256 is
`d3176f83252107b7e62f0669a0cc8ec15b83a1a9fb2ed1d5fa526d0f0efd6132`.
The separately observed [contact language delivery](2026-12-04-contact-language.md)
records the profile asset's SHA-256. The HA read selects `installationNumber`
and `alias` only. It checks the response identity against the chosen installation.
HA preserves printable aliases literally and rejects blank or nonprintable edits.

## Synthetic candidate acceptance

- The installation-device button and My Verisure panel use the same private
  owner/administrator admission and `no-store` route. Opening the link makes
  zero provider calls. The candidate adds no background lookup or automation
  write. The catalog and the native notification do not contain the remote alias.
- The real HA adapter tests exercised a complete synthetic alias and restoration
  cycle. Each confirmed change had one current-state read, one mutation, and
  one independent readback. A same-value request stopped after preflight.
  The local device identifier, local name override and config entry title
  were checked before and after the cycle. Alias text and unrequested data did
  not appear in client logs, and the HTTP body stayed bounded and private.
- The review is single use and bound to the initial alias, HA actor, provider
  session, installation and a five-minute deadline. Concurrent, expired,
  wrong-installation and mismatched-baseline requests did not replay the write.
  Transport pauses, a prewrite challenge, an accepted write with challenged
  readback, and a mismatched or unavailable result have tested recovery behavior.
- The compiled Spanish panel preserved the selected local HA name and rendered
  a synthetic angle-bracket alias as literal text. It sent the Unicode draft
  only after explicit confirmation and displayed the returned remote alias.
  A simulated accepted second write with challenged readback cleared the
  editor and asked the owner to check the alias in the official app.
- The pinned HA Core 2026.11.2 suite passed 5,575 cases, including all 47 cases
  in the focused alias and contact-flow run. The new application, HTTP and
  native-link modules have complete executable line and branch coverage. The
  frontend passed 268 cases with complete measured line, branch and function
  coverage. The 276-file package passed isolated replacement and restoration
  of all 188 previous runtime files with the synthetic configuration preserved.
  Candidate ZIP SHA-256
  `fde9ea77154015e1d871d02a4b18437f09d2300091cc93233fbed5eb9c961944`.

## Household and confirmation gates

Household service entitlement, authenticated response behavior, timing and a
reversible real change remain pending. A provider challenge requiring a code
stays in the official journey until the exact alias-specific flow has been
verified. The provider mutation has no observed compare-and-set argument.
This delivery is separate from the previously verified household key alias.
