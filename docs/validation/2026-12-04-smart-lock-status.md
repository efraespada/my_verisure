# Verisure smart lock status

## Public official web evidence

The 3.9.0 welcome card takes its initial roster from service 519 and
reconciles it with `xSDeviceList` rows of type `DR`. It builds a zone from
the device type and numeric slot. Before reading status, the client checks
service 52. Its network-only `xSGetLockCurrentMode` call supplies the selected
installation number and receives `res` and `smartlockInfo` with `deviceId`,
`lockStatus` and `statusTimestamp`. The current-mode request needs no polling
counter. [Official main](https://customers.verisure.es/3.9.0/static/js/main.92db4f09.js)
· [Welcome-card source](https://customers.verisure.es/3.9.0/static/js/3835.8f0ab528.chunk.js)

The official state mapping labels code 1 unlocked and code 2 locked.
Code 3 identifies a blocked motor. The remaining known codes represent
unknown, busy, connection failure, battery failure and timeout. Home Status
uses the associated magnetic sensor independently to show an open door and
interprets the numeric status timestamp as milliseconds for display.
[Home Status source](https://customers.verisure.es/3.9.0/static/js/668.bf8c0080.chunk.js)

| Source asset | SHA-256 |
| --- | --- |
| `main.92db4f09.js` | `08415ec41c6341df5a713a181153dadbf0cda380d3ba50e23f00a30722063b23` |
| `3835.8f0ab528.chunk.js` | `b7bc96a7c593ed7a6d12548d887aad007032512fb0610267f289842402c46564` |
| `668.bf8c0080.chunk.js` | `879d3693d6d862ca3a579a286fef26a950f14a2cc58098f7219a067ee53e7306` |

## HA contract

HA binds the read to the installation, provider session, exact enabled
lock roster and identified HA administrator. It requires both service grants,
management opt-in and an active lock with a unique slot. It reuses the saved
installation inventory and issues one paced query for the complete admitted
roster. Labels and observation data travel over authenticated private HTTP
with `Cache-Control: no-store`. The catalog publishes the opaque scope, and
the native buttons link to the same panel section without running the query.

The web client's identity comparison accepts substrings. The HA candidate
requires equality after normalizing a numeric slot or its `DR` form, so a
reply for `112` cannot address slot `12`. Duplicate normalized observations
produce an unknown state for that target. Unmatched reply rows, transport
IDs and extra provider fields stay out of the result. Missing or unsupported
timestamp formats are represented separately from a reported lock state. An
SMS or other verification request ends the read and directs the administrator
to the official app. The integration does not publish an HA lock entity or
issue a motor command from this view.

## Synthetic candidate acceptance

- The pinned HA Core 2026.11.2 run passed 5,629 tests, including 32 focused
  cases. Executable line and branch coverage is complete for the new
  application policy, native controls and HTTP view. The focused run exercised
  both device cards, exact wire fields, missing and duplicate identities,
  non-administrator denial, changed authority, contention, timeout, provider
  backoff and verification intervention.
- The bundled Spanish panel opened at the native-style link with zero provider
  requests. One click displayed the last reported state and observation time,
  an independent battery error and an unknown state. The invented alias with
  angle brackets rendered as literal text. A second explicit read received a
  simulated 409, removed the prior result and showed the verification notice.
  The frontend passed 274 tests with complete measured line, branch and
  function coverage.
- The 282-file candidate matched the staged runtime byte for byte. Isolated
  replacement and rollback restored the previous 188 runtime files and left
  the synthetic HA configuration byte-identical. Candidate SHA-256
  `c189ad3dbab3bea6ccd6e856127d14e47dc1d2f89f1600daf20bdf61e402b897`.

## Household acceptance

The available Nuki Smart Lock Ultra belongs to Matter. An eligible Verisure
resource is still needed to verify exact model, identifiers, effective grants,
reported state, state age and equivalent app and HA elapsed times. Lock,
unlock, unlatch, calibration and settings retain separate acceptance steps.
[Household hardware readiness](2026-12-02-connected-hardware-readiness.md)
