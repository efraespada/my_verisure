# Verisure smart lock settings

## Public official contract

The Verisure self-energy user manual presents the door-opening assistant and
automatic locking as separate settings. The 3.9.0 web settings screen checks
service 519 and resolves the selected `DR` lock. The official door assistant
slider uses 0, 3, 5, 10 and 15. The auto-lock selector uses 30, 60, 300, 600,
900, 1200 and 1800 seconds. [Verisure user manual](https://www.verisure.es/sites/vs-es/files/flmngr/documentos/manuales_guias/Manual_de_usuario_self_energy_2026_en.pdf.pdf#page=13)

The partitioned branch calls `xSGetSmartlockConfig` with the installation,
panel, numeric device identifier as text, `deviceType: "DR"` and `keytype: "0"`.
The selected FAST/FSW settings branch uses `xSGetDanalockConfig` and the
`xSGetDanalockConfigStatus` continuation. The settings screen uses
`xSGetAutolockConfig` on an eligible partitioned panel when the only lock
lacks an auto-lock object. The installation-wide query takes only the
installation number. [Official main](https://customers.verisure.es/3.9.0/static/js/main.92db4f09.js)
· [Official settings screen](https://customers.verisure.es/3.9.0/static/js/556.2d075a0c.chunk.js)

| Asset | SHA-256 |
| --- | --- |
| `main.92db4f09.js` | `08415ec41c6341df5a713a181153dadbf0cda380d3ba50e23f00a30722063b23` |
| `556.2d075a0c.chunk.js` | `d8eb85eab40460856355e74559a53468c1a9a48db24e70d95ac1b370325ab517` |

## HA contract and synthetic evidence

The installation and native lock links open the same panel section without a
provider request. An explicit read addresses an opaque lock reference and
requires an enabled, unique lock, active HA administrator session, current
Verisure owner, management opt-in and service 519. The assistant setting,
auto-lock boolean and reported supported timeout are independent fields. The
panel shows the receipt time and clears the result on expiry, cancellation,
scope change or a failed reread. Serial numbers and calibration parameters
stay outside the response.

The normal partitioned path sends one read. A missing auto-lock member can
add one installation-wide read when the inventory contains exactly one
provider lock and that lock matches the verified device. An incomplete
identity, inactive or unregistered additional lock prevents this fallback.
FAST/FSW sends one start request and bounded status polls for its reference.
Both paths require that the response identity normalize to the admitted
device slot. The installation operation lock and request pacing also cover
the fallback and continuation.

The synthetic provider covers the exact queries, preservation of leading
zeros on outgoing IDs, normal and waiting replies, foreign or missing
identity, additional lock rows, concurrent admission, grant revocation,
timeout, cancellation and verification-required responses. It simulates no
actuation or configuration change.

The compiled Spanish panel opened with the native-style link to one of two
invented lock cards. It made zero reads on opening and three explicit reads
during the test. The first card showed disabled door assistance and auto-lock
alongside the reported 30-minute delay. A read of the second card removed the
first result, a verification requirement cleared the second result and
revocation removed the view. A markup-like alias rendered literally.

The pinned suite passed 6,019 HA/Python tests. Core 2026.11.3 passed 80
selected lock cases. The new application policy, native link and HTTP view
achieved complete measured Python line and branch coverage. The Node suite
passed 318 tests with complete measured line, branch and function coverage.
The candidate archive matched 315 runtime files in the staged source. Isolated
Core served the exact panel and required authentication on the new endpoint.
The restored package served its exact panel and returned 404 for the endpoint.
This boot check covers the integration and its web routes. The isolated Core
environment logged missing optional dependencies for other components.

## Household status

The household lock remains a Matter-connected Nuki. Eligible Verisure
hardware is required to verify device-specific settings and field semantics,
actual permissions, equivalent timings, edit readback and calibration.
