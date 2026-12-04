# Verisure system information

## Public official web evidence

The official 3.9.0 System Information screen opens under System Configuration.
It requires `SYSTEMINFO`, which the main bundle maps to service 94. The
screen calls `xSGetSystemInformation` once for the selected installation
number. It renders the result after `res: OK`. The view reads `panelType`,
`panelVersion` and `installationDate` as display text alongside the holder and
address fields. The HA query selects only the three technical fields and omits
the free-form provider message. [Official System Information screen](https://customers.verisure.es/3.9.0/static/js/1297.4fa2dc24.chunk.js) · [Official main](https://customers.verisure.es/3.9.0/static/js/main.92db4f09.js)

| Source asset | SHA-256 |
| --- | --- |
| `main.92db4f09.js` | `08415ec41c6341df5a713a181153dadbf0cda380d3ba50e23f00a30722063b23` |
| `1297.4fa2dc24.chunk.js` | `d908f2c6f2ba703c3c44b8c2bb995a923c2075692adf5a1b9c8a2e14dc6ece96` |
| `7706.94b435fd.chunk.js` | `b84072ad396251e4dffd6ed5731206cb2211969340add1ca164e1940d3689c03` |

The separate System Status screen assembles maintenance, routine and
installation-specific observations. The main bundle declares additional DSR
fields for RF signal and battery voltage, whose units and thresholds need
separate evidence. [Official System Status screen](https://customers.verisure.es/3.9.0/static/js/7706.94b435fd.chunk.js)

## HA scope

One explicit paced read uses the current opted-in installation, enabled HA
installation device, active administrator, Verisure owner and service 94.
Opening the panel or the link in the installation device card makes zero
provider calls. The same scope is checked before sending the request and
again before publishing the response. Both surfaces use authenticated
private HTTP with `Cache-Control: no-store`. The five-minute display expiry,
scope changes and new failed reads remove prior data. A verification challenge
stops the read and shows the official-app option.

Labels are bounded literal text. Missing or unusable fields appear separately
as unreported. The provider date is displayed as a civil value without
timezone conversion. The response is separate from Home Assistant's local
device model, area, names and identifiers, which are not written by the query.

## Synthetic candidate acceptance

- The pinned HA Core 2026.11.2 run passed 5,646 tests, including 17 focused
  cases. The new policy, native button and HTTP view have complete executable
  line and branch coverage. The focused run verifies native discovery on entry
  load, the exact minimized query, missing fields, denied users, concurrent
  reads, revoked roles, grants and sessions, backoff and verification.
- The bundled Spanish panel started with zero requests at the native-style
  link. It made one request on demand, displayed a missing version as
  unreported, retained the civil date and rendered the invented label as
  literal text. A second request received a synthetic verification challenge
  and removed the previous values. The frontend passed 277 tests with complete
  measured line, branch and function coverage.
- The 285-file package matched the staged runtime byte for byte. Isolated
  replacement and rollback restored the previous 188 files and retained the
  synthetic configuration. Pinned HA served each build's exact frontend from
  its installed files. The candidate returned HTTP 401 to an unauthenticated
  request at the new route, and the restored build returned HTTP 404. Candidate
  SHA-256 `ee9e457c92c8aebbc20158e4b40b1d01fb36e4da0dfc1666ef278f0218ec7c98`.

## Household acceptance

The earlier household FAST inventory and device data use distinct contracts.
The new service-94 result, effective entitlement and equivalent live app/HA
timing still require authenticated acceptance on the eligible installation.
[Household hardware readiness](2026-12-02-connected-hardware-readiness.md)
