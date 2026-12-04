# Installation contact language

## Public official web source

The December 4 public 3.9.0 runtime maps `/installation-profile` to modules
5235 and 7483. Module 42774 reads `xSGetSrvCommData(numinst)` for the
selected installation with network-only fetch. The screen selects the current
language by matching `data.lang` to `languages[].id`, displays the matched
description and offers this editor to `OWNER` or `ADMIN`. The profile menu does
not specify a separate service ID for the language editor. Other links on the
screen have their own service checks. [Official main bundle](https://customers.verisure.es/3.9.0/static/js/main.92db4f09.js)
· [Official profile screen](https://customers.verisure.es/3.9.0/static/js/7483.93fffcc5.chunk.js)

The main asset SHA-256 is
`08415ec41c6341df5a713a181153dadbf0cda380d3ba50e23f00a30722063b23`.
The profile chunk SHA-256 is
`9ab6b64826b2d50de3a67b50f6b7a2281f1b6c79bfb3d5b34eb112ef567d797d`.
The owner edit selects an offered ID and calls
`xSUpdateInstallationContactLanguage(numinst, language)`. The optional
`operator` is populated by the separate staff journey when a staff credential
is present. The official editor updates its local selection after completion;
its handler does not establish an independent readback or a specific SMS flow.
HA excludes the profile's co-queried addresses and contact channels and uses
the scoped owner operation only. Account login language, direct phone or email
changes and their verification remain distinct operations.

## Synthetic candidate acceptance

- The selected installation and active HA administrator share the same private
  route via the device link and panel. Selecting a language is local until
  explicit confirmation. No contact data appears in the catalog or state. The
  review is bound to the installation, provider session, HA actor and exact
  baseline, lasts five minutes, and is consumed before provider preflight.
- The HA adapter sent exactly one minimized `xSGetSrvCommData` for the first
  read. A changed value needed three calls in the confirmed save: one preflight,
  one owner mutation with `numinst` and `language`, and one separate readback.
  The options returned after saving came from that readback. A no-op needed
  only preflight. Conflicts, an unsupported choice, expiry and revocation sent
  no mutation. A verification challenge or mismatch did not cause a retry.
- The compiled Spanish panel started with zero requests from the device link.
  It offered two invented provider values and enabled confirmation after a
  selection. It displayed the confirmed replacement after one explicit save.
  The second simulated save acknowledged the update but required verification
  for its result. The panel removed the choices and asked the user to verify
  the current language in the official app before trying again.
- The pinned HA Core 2026.11.2 suite passed 5,537 cases. The new application,
  HTTP view and native-link modules have complete executable line and branch
  coverage. The frontend passed 263 cases with complete measured line, branch
  and function coverage. Type checking, architecture, lint and bundle consistency
  passed.
- The 273-file installable package was checked with an isolated replacement.
  Rollback restored the 188 previous runtime files and preserved the synthetic
  configuration. Candidate ZIP SHA-256
  `08bc731747cf7405022d46d9221112abf764b92c022232cd9e5089d085f3b58b`.

## Household gates

Authenticated provider language IDs, exact timing and an independently confirmed
reversible change remain pending in the household. There was no household
change or installation. An authenticated challenge contract for this operation
is required before an in-HA SMS flow. Automation has no language-write grant.
