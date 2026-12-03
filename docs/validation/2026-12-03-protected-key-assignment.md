# Protected physical key assignment transport

The subsequent [HA assignment validation](2026-12-03-key-assignment-ha.md)
records native and panel controls and their separate synthetic acceptance.

## Official-client evidence

The public, versioned web build 3.9.0 opens the partitioned key editor with the
current key and its attached user. The assignment selector queries `xSUsers`
with a network-only fetch policy. It filters the `MINIMUM` role and distinguishes
a remote holder (`keyFob`) from the tag-family holders (`tag`, `ngsTag`,
`ngsSticker`). The editor warns when moving a key into an occupied slot. That
case requires separate displacement and restoration evidence before admission.

The editor sends one `xSUpdateKey` containing `oldUserId` and `newUserId`. An
assignment-only change leaves the activation and tracking selectors at `0`.
The status request keeps its fixed `activate=1` selector. The partitioned editor
skips the separate legacy tracking stage. The versioned editor and main bundle
were inspected without an authenticated write or a remote rollout query.
[Key editor](https://customers.verisure.es/3.9.0/static/js/3809.48487030.chunk.js)
· [Main bundle](https://customers.verisure.es/3.9.0/static/js/main.92db4f09.js)

## Synthetic transport evidence

This checkpoint admits initial assignment and transfer to a free compatible slot
on supported partitioned panels. The private key adapter needs a complete, unique
slot, serial and CU binding, a clear lost-key observation, and agreement between
the key and user rosters about the previous owner. The request keeps one explicit
destination in the reviewed installation and session. Affected users need a
recognized eligible role, known PIN presence and app access, and observed mode
permissions. Only the private choice token, alias and role are returned by the
destination selector. No PIN, contact details or saved SMS information is read.

Review takes one `xSKeys` and one `xSUsers` read. Both reads repeat before the
write. The fixed `xSUpdateKey` packet changes the user fields and preserves the
key alias, activation, tracking and notification settings. A returned reference
uses the existing bounded status poll. After acknowledgement, one fresh read of
each roster must confirm the new owner, removal from the previous owner's slot,
and preservation of other key slots, role, app access, PIN presence and mode
permissions for each affected user. An incomplete read or changed baseline keeps
acknowledgement separate from confirmation. An attempted request cannot replay.

When challenged, a successful masked-destination send must precede one proof
submission. The verification is specific to the prepared request and the same
five-minute scope. Before the authorized replay, both rosters are read again.
The SMS header reaches only the exact key mutation. An expired or revoked scope,
lost acknowledgement or provider refusal requires a new review. The assignment
transport has no generic user editor, secondary tracking write or automated
SMS path.

Pinned Home Assistant Core and its official test harness 2026.11.2 under Python
3.14.6 passed 4,550 tests, including 40 assignment cases. The 64 gated modules
cover all 7,842 executable statements and 2,676 branches. The 182 Node tests,
frozen frontend, critical lint, mypy, architecture and documentation checks
passed.

## Release boundary

This increment provides the policy and private provider adapter. HA card and
panel admission, serialized interactions and release acceptance remain open,
along with live first assignment and transfer, occupied-slot recovery and
equivalent app/HA elapsed timings. No private Verisure session or household HA
operation formed part of this checkpoint. The household FAST inventory does not
provide the complete hardware binding this transport requires.
[Household key evidence](2026-12-01-installation-management-ha.md#diagnóstico-del-renombrado-en-fast)
