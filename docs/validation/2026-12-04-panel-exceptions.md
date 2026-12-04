# Verisure panel exceptions

## Official public contract

The Spanish web client 3.9.0 selects `status`, `timestampUpdate`,
`wifiConnected`, `exceptions { status deviceType alias }`, `powerStatus`
and `keepAliveDay` on its normal `xSStatus` operation. The home status alert
list uses the exceptions selection, the reported device alias and its type.
The same bundle classifies string codes 0 through 5 as open zone, tamper, low
battery, AC fault, supervision and battery fault. It also classifies structured
codes 61303 and alarm-manager.usm3 as open-zone notifications. The projected
output retains unknown alerts without inferring their meaning. The bundle SHA-256
is `08415ec41c6341df5a713a181153dadbf0cda380d3ba50e23f00a30722063b23`.
[Official Spanish web bundle](https://customers.verisure.es/3.9.0/static/js/main.92db4f09.js)

The public Wi-Fi Sensing screen describes the separate GC service. Its screen
chunk contains copy and imagery. The main bundle has a configuration probe
that returns activation, binding and settings. Occupancy telemetry requires
separate observation and evidence.
[Official Wi-Fi Sensing screen](https://customers.verisure.es/3.9.0/static/js/6306.165ccfe6.chunk.js)

## Synthetic verification

The normal alarm poll, alarm-only refresh and current-state reconciliation each
use one status request with the official exception selection. Opening the view
from the native device or the sidebar reads the same uncacheable, authenticated
local endpoint and adds zero Verisure requests. A schema rejection naming only
optional fields can retry after those fields are removed. A resolver error scoped
to the exceptions selection leaves the alarm and independent diagnostics usable.
Command preflight keeps its status-only query.

Tests distinguish explicit empty, missing, stale, incompletely decoded and
populated results. The owner, loaded entry, admin session, opaque scope and
service grant are checked at admission. Logout, session changes, disabling
management and expiry remove access to the prior alert values. Both ordinary
alarm state and the persistable snapshot remain free of alert details. The
projection returns a low-battery alert independently from battery fault and
tamper. Local receipt time measures arrival in HA.

The compiled browser test used the native-link route and an invented
installation. Opening the panel performed zero local alert reads. Three
explicit opens showed a partial alert list, a confirmed empty list and an
unknown result respectively. A markup-like alias rendered literally. When the
receipt expired its rows disappeared, and revoking the administrator permission
removed the section. Selected Home Assistant Core 2026.11.3 checks passed
against the synthetic provider.

Verification passed 5,971 pinned HA/Python tests, 314 Node tests and 94 selected
Core 2026.11.3 tests. The new alert policy, native link and private endpoint
achieved complete measured Python line and branch coverage. The Node suite
achieved complete measured line, branch and function coverage. The package
matched 312 runtime files in the Git index. Isolated Core 2026.11.3 served the
exact compiled panel and required authentication on the new endpoint. The
documented rollback also served its exact compiled panel and returned 404 for
the new endpoint.

## Household status

Authenticated FAST exception values and timings against the official app are
pending. The public bundle and synthetic values establish the operation and
its presentation. No household manual alarm action was performed for this slice.
