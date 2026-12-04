# Verisure panel Wi-Fi signal

## Public official web source

The Spanish 3.9.0 `/wifi-settings` screen uses service 509 and starts
measurement when the current panel is reported as Wi-Fi connected. The
official ordinary `xSStatus` request supplies the Boolean `wifiConnected`.
The Wi-Fi page classifies SDVFAST and SDVFSW as FAST and the supported
SDVECU variants and MODPRO as CU. The page measures after obtaining the
network name. Home Assistant uses the current ordinary connection receipt
and starts the chosen measurement directly.
[Official configuration guide](https://www.verisure.es/cliente/configuracion-sistema) · [Official Wi-Fi screen](https://customers.verisure.es/3.9.0/static/js/6712.14eb0673.chunk.js) · [Official main bundle](https://customers.verisure.es/3.9.0/static/js/main.92db4f09.js)

The FAST screen starts `xSWifiFastStrength` and polls
`xSWifiFastStrengthStatus`. CU uses `xSWifiCuStrength` and
`xSWifiCuStrengthStatus`. The start sends only `numinst`. Status requests
use the returned reference and counters beginning at one. Provider
`WAIT` continues that request. The terminal result uses string status
codes `"0"` for disconnected and `"1"` to `"4"` for ascending levels. The
FAST screen checks `connectedToRouter` as part of interpreting the result.
HA reports an explicit router loss as disconnected and uses a positive
router flag for a FAST measured level. An unfamiliar or incomplete result
stays unknown. The displayed value is the provider's four-level scale.
Mobile Wi-Fi scans use a separate bridge and separate signal values.

| Asset | SHA-256 |
|---|---|
| Main | `08415ec41c6341df5a713a181153dadbf0cda380d3ba50e23f00a30722063b23` |
| Wi-Fi settings screen | `b6a809724a175341ba4cda05c42c3f3d28cef481c2885edd9169d989e19484e1` |

## Synthetic candidate acceptance

- The enabled native installation button and the My Verisure panel use
  the same explicit measurement. A current Verisure owner scope, an
  authenticated HA administrator, service 509 and a current connected
  receipt are required. The receipt is bound to the exact network
  configuration generation and provider session. Alarm and power state
  still publish on the existing schedule. An older status schema that
  rejects the optional Wi-Fi field uses the existing power/status query
  for subsequent reads from that API client.
- The fixture confirms one diagnostic start and bounded polls at the fixed
  Spanish GraphQL origin, with redirects disabled. Only the current state,
  level and receipt time enter the authenticated uncacheable response.
  The scope is checked before, during and after the paced operation.
  Revocation, expiry, concurrent requests, timeout, malformed responses,
  provider backoff and verification produce the expected outcomes.
- Signal measurements expire in the browser after five minutes. The
  private result stays out of entity state, logs and persisted snapshots.
  A verification challenge stops the operation at its discovered phase.
- The compiled Spanish panel in Chrome opened the native link with zero
  measurements. Four explicit clicks rendered level 3 of 4, a reported
  disconnection, an unknown level and official verification guidance
  after provider acceptance. Hide cleared the result and administrator
  revocation removed the control.
- The pinned Core 2026.11.2 suite passed 5,927 cases. The new panel
  observation and signal policies, native link and HTTP view have complete
  measured line and branch coverage. The Node suite passed 311 cases with
  complete measured line, branch and function coverage.
- Core 2026.11.3 passed 95 compatibility cases across signal, panel power
  and Wi-Fi configuration. The isolated candidate boot served the exact
  bundled panel and required authentication on the signal route. The
  rollback boot served the prior panel and returned HTTP 404 for that
  route. All 309 candidate runtime files matched the Git index. Candidate
  ZIP SHA-256 `cfc10c4c90534ed3143c2b6f60ec165a75dbde39b5202532f1694b0a1d62d2a3`.

## Household acceptance

The household FAST SSID read established configuration in earlier evidence.
A current positive status flag, live signal result and equivalent app/HA
timings remain pending for this diagnostic. The doorbell routes retain their
reader identity and readback gates.
[Household device settings evidence](2026-12-02-device-panel-ha.md) · [Doorbell routing evidence](2026-12-04-doorbell-routing.md)
