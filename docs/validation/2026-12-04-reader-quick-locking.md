# Reported Verisure reader quick-locking settings

## Public official contract

The Spanish web client 3.9.0 uses **Cerrar puerta sin autenticación**
for its reader quick-locking setting. System Configuration opens this
card for the selected installation owner on the panel families in the
partitioned predicate. Those families are SDVECU, SDVECUD, SDVECUW,
SDVECU-D, SDVECU-W and MODPRO. The card sends `xSDeviceList` with
`filterByType: "VK"` and reads `config.flags.quickLocking` per reader.
The branch uses the owner and panel predicates directly, with no separate
numbered service check for this card.
[System Configuration](https://customers.verisure.es/3.9.0/static/js/355.18bbf5c7.chunk.js)
· [Owner and panel predicates](https://customers.verisure.es/3.9.0/static/js/main.92db4f09.js)
· [Spanish catalog](https://customers.verisure.es/3.9.0/static/js/3542.96afba98.chunk.js)

The same source shows an installation-wide update that builds one
`xSUpdMokSetting` entry for every returned reader and refetches the
filtered list on successful status. This controller does not establish
individual-reader update semantics, current household eligibility or the
physical effect of the flag.

| Asset | SHA-256 |
| --- | --- |
| `355.18bbf5c7.chunk.js` | `af3e35e49d2f7f85ac39e1a04a9ffe7f4d4dbde14f47462d22ea6087fde7d394` |
| `main.92db4f09.js` | `08415ec41c6341df5a713a181153dadbf0cda380d3ba50e23f00a30722063b23` |
| `3542.96afba98.chunk.js` | `c47fd9587ad1bb79948247b2ba74f9d02baead4d99512f025b1bf6df07ff6d67` |

## HA contract

The installation device and registered VK reader cards link to the same
private panel section. Opening a link makes no provider request. One
explicit read requests the filtered roster under the current owner scope
and an active HA administrator session. The response is uncacheable, and
the panel retains it for no longer than five minutes. It drops the result
on navigation away, loss of grant or a different installation selection.

Only the exact type, physical identity and numeric code can attribute a
row to a registered reader. The response carries opaque local references
and boolean or unknown values. Invalid, foreign or duplicate rows never
supply a boolean. The panel distinguishes an explicit empty roster from
mixed, fully enabled, fully disabled and incomplete results. An
unreported reader or opaque provider-only row prevents a complete
installation result. Local labels come from the already admitted device
catalog. The action performs no door command, settings mutation, SMS
delivery or extra poll.

## Synthetic validation

The compiled Spanish panel opened from the installation link with zero
queries. A mixed response showed two individual settings. A partial response
kept the known setting, showed the second reader as unreported and counted
the unmatched record. A simulated verification challenge discarded the previous
observation. Removing the owner grant while a result was visible removed the
section. Each explicit read made one private request.

The pinned Core 2026.11.2 suite passed 6,184 tests and Core 2026.11.3 passed
21 selected reader and doorbell cases. The new policy, native link, HTTP
view and changed provider adapter passed complete measured executable
line and branch coverage. All 331 Node tests passed with complete measured
line, branch and function coverage. The distribution matched all 325
staged runtime files. Isolated Core 2026.11.3 served the exact candidate
and rollback frontend without setup errors and returned 401 and 404 for
the new private route, respectively.

## Household status

Eligible partitioned hardware, authenticated reader settings and the
comparison of equivalent Home Assistant and application timings remain
pending. The documented household panel is FAST and its frontend asset still
matches `d0a9d00`. Verification and physical
readback of a real quick-locking change require separate evidence.
