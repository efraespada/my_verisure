# Reviewed Verisure quick-locking edits for all readers

## Public official contract

The Spanish System Configuration card sends one `xSUpdMokSetting`
mutation for the selected installation. It includes one entry per reader
from the filtered VK roster, each with `zoneId` and the selected
`config.flags.quickLocking` Boolean. The shared formatter prefixes `VK`,
pads a one-digit code to two digits, and preserves the code spelling above
that range. The app uses `xSUpdMokSettingStatus` for a process reference
and re-reads the filtered roster after success. Both the read and edit
are installation-wide in this card. [Official card](https://customers.verisure.es/3.9.0/static/js/355.18bbf5c7.chunk.js)
· [Official formatter and status hooks](https://customers.verisure.es/3.9.0/static/js/main.92db4f09.js)

The reviewed public assets have SHA-256 values
`af3e35e49d2f7f85ac39e1a04a9ffe7f4d4dbde14f47462d22ea6087fde7d394`
for the card and `08415ec41c6341df5a713a181153dadbf0cda380d3ba50e23f00a30722063b23`
for the shared bundle.

## HA contract

The installation, registered reader cards and My Verisure panel link to
the same private editor. A complete, attributable filtered roster admits
a five-minute review. The phase binds the current HA refresh token,
Verisure session, installation, exact roster and reviewed values. Unknown,
unmapped and ambiguous results continue to provide read-only information.
Choosing a value previews the group change. The explicit save submits
every reviewed reader, preserving other configuration fields.

One fresh filtered read must match the reviewed roster and its values
before dispatch. A same-value request ends with that read. A changed
request makes one mutation, checks status when the provider issues a
reference, and uses an independent filtered read to confirm the same
readers and every requested Boolean. A lost session, provider pause,
expiry, competing request or an unconfirmed readback ends the attempt.
The single-use review and settings are kept in volatile private state.
Verification challenges surface the official-app continuation. An
accepted mutation with a later verification request requires a new read
after verification. This administrative control is interactive.

## Synthetic validation

- All 6,309 pinned Python tests passed. The application policy covered
  all 112 executable lines and 24 branches. The HA view covered all 44
  executable lines and 10 branches. The quick-locking transport executed
  all measured statements and branches, including the status and pause
  paths.
- The Core 2026.11.3 harness passed all 62 selected reader, doorbell and
  keypad cases. The new reader cases check the complete mutation packet,
  status and reread, same-value behavior, browser isolation, conflicts,
  expiry, concurrent requests, revoked owner authority and recovery.
- All 345 frontend tests passed with complete measured line, branch and
  function coverage. The rebuilt frontend matched its locked sources.
- In the compiled Spanish panel, opening the section made zero requests.
  The mixed roster offered both settings. Selecting an option opened the
  group review and left the write count at zero. Confirming sent one
  settings request and displayed the verified values of both readers. A
  new incomplete read kept the editor hidden.
- The candidate ZIP matched all 329 staged runtime files. Isolated Core
  2026.11.3 served the exact panel bytes for the candidate and the
  rollback; an unauthenticated write returned HTTP 401 on the candidate
  and HTTP 404 on the rollback.
  Candidate SHA-256: `0daeef223bb1b43cf641757be6f04ce30bddeb7633877c2d02e32f2dc9f53b05`.
  [Draft review](https://github.com/efraespada/my_verisure/pull/12)

## Household status

Eligible household partitioned panels and VK hardware remain unverified.
Independent live readback and equivalent app/HA timings remain pending.
A reversible group test needs a uniform starting roster and a confirmed
restoration. Individual-reader mutation semantics and the physical effect
of the flag require their own evidence.
The household panel continued serving the verified `d0a9d00` bundle.
