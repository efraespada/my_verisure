# Verisure panel power status

## Public official web evidence

The public 3.9.0 main bundle selects `powerStatus` with the alarm state in
`xSStatus(numinst)`. Its System Status consumer reads that field from the
session state and distinguishes `P` for mains power, `R` for restored mains,
`W` for battery operation and `N` for absent mains. The separate power-cut
screen contains advice and support options. The available client gives no
dedicated occurrence timestamp or measured battery level for these power
codes. [Official main](https://customers.verisure.es/3.9.0/static/js/main.92db4f09.js) · [System Status screen](https://customers.verisure.es/3.9.0/static/js/7706.94b435fd.chunk.js) · [Power-cut advice](https://customers.verisure.es/3.9.0/static/js/1381.5dbd8afa.chunk.js)

| Source asset | SHA-256 |
| --- | --- |
| `main.92db4f09.js` | `08415ec41c6341df5a713a181153dadbf0cda380d3ba50e23f00a30722063b23` |
| `7706.94b435fd.chunk.js` | `b84072ad396251e4dffd6ed5731206cb2211969340add1ca164e1940d3689c03` |
| `1381.5dbd8afa.chunk.js` | `b7b5ce02d2e904e6a07f17673fc1fb00fafb5f3ad25b953a3b5a72214c659233` |

## HA scope and request budget

The full, reduced and notification-driven alarm refresh paths reuse one
`xSStatus` read for the reported power field. The command preflight keeps its
status-only query. A GraphQL partial error scoped exclusively to the power
field preserves the existing alarm result and clears the power value. Other
GraphQL errors keep the existing alarm error behavior. The diagnostic adds
zero provider requests and starts no radio check.

The accepted power receipt is volatile and bound to the installation, provider
session, service 97 and owner grant. Viewing it requires installation management,
an enabled installation device and a current HA administrator. The dashboard
and native link use the same local catalog. Power-specific fields are removed
from alarm zones before publication and are omitted from persisted snapshots.
Command acknowledgements preserve an eligible prior receipt without changing
its time. Expiry is one configured polling interval plus one minute. A missing
code on a new accepted poll, changed session, disabled scope or reload leaves
the result unknown or unavailable according to current admission.

## Synthetic verification

Home Assistant Core 2026.11.2 passed 5,690 Python tests and the frontend passed
280 Node tests. The new power policy covered all 68 statements and 22 branches.
The installation button covered all 14 statements. The frontend power model
covered all measured lines, branches and functions. Project and notification
coverage gates, documentation links, critical lint and type checking passed.

The compiled panel showed the synthetic battery state and its HA receipt time.
On expiry it removed both and showed the stale message without issuing a
provider request. HA tests exercised the existing status poll and its partial
response, reduced-read and notification paths with synthetic transport. They
also exercised the native link and verified that an alarm acknowledgement keeps
the original receipt time.

All 287 packaged runtime files matched the Git index. Isolated Core served the
candidate bundle and the restored `d0a9d00` bundle byte for byte. The rollback
archive matched all 188 runtime files of `d0a9d00`. The retained authenticated
system-information endpoint returned 401 on the candidate and 404 after
rollback. The panel bundle SHA-256 is
`1043310894b458348f00e6e45f63e0e860e7d179b96ed280b092e619b5efffd4`.

## Household acceptance

The household FAST panel's effective power contract, state and elapsed times
have yet to be verified with the candidate installed. Live acceptance uses
the ordinary poll and avoids deliberately changing the supply or protection.
[Household hardware readiness](2026-12-02-connected-hardware-readiness.md)
