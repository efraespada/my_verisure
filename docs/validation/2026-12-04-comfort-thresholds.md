# Reviewed Comfort alert thresholds

## Official source

The retained Verisure 3.9.0 Comfort module queries `xSComfortConfig` for one
zone and sends that zone with both temperature and humidity ranges in
`xSUpdateConfortDeviceConfig`. The client sets the temperature editor bounds
to 0–40 °C and the humidity bounds to 0–100%. The editor starts with the
provider-reported thresholds when present. Its local default values give no
authority to write when the provider read is missing or invalid.
[Official Comfort module](https://customers.verisure.es/3.9.0/static/js/4097.55ff46ce.chunk.js)

The retained public asset has SHA-256
`e0f82d774e17249bb6ac5040744142010cd9b3610c45b8fa026f589fcee9cd6e`.
The visible web client identifies the settings resource by installation and
zone. There is no physical serial or atomic compare-and-set in this contract.

## Home Assistant behavior

The native installation link opens the same Comfort panel and permissions.
A current indoor observation offers a settings control only for a unique
reported zone. The query selects the zone in the same request as the existing
Comfort readings. HA leaves it in the server and sends an opaque reference
bound to the installation and Verisure session. Outdoor forecasts and
duplicate or absent zones offer no editor.

An explicit review reads a fresh zone roster and the four returned limits.
A five-minute single-use review binds the active HA refresh token, Verisure
session, installation, zone and observed values. The user must confirm the
four proposed whole-number values. The adapter checks the current zone and
baseline again, rejects stale or competing edits, and sends at most one
mutation. It rechecks expiry at provider admission. After an accepted write,
an independent read still runs under current authority and must confirm all
four settings. An equal-value request uses two reads and sends no mutation.

The UI uses bounded uncacheable authenticated HTTP. A pause or a verification
challenge stops the flow. Following an uncertain save or a verification
required after acknowledgement, an explicit fresh read reconciles the result.
The branch has evidence for the ordinary operation only. Interactive
verification for this specific mutation requires official contract evidence.
Existing automation actions keep their inputs and confirmation behavior.

## Synthetic verification and household gate

HA tests cover unique and duplicate zone identities, cross-session and
cross-device requests, all four limits, stale values, expiry in the provider
queue, competing submissions, provider pauses and challenges, and independent
readback. Browser-side tests require an explicit save and exact readback.
Confirmed settings in these tests belong to a synthetic zone.

The compiled Spanish panel in Chrome at 390 × 844 opened on the native anchor.
Editing the humidity limit made no request until the explicit save. The
simulated provider then confirmed the four settings. A second review followed
by an injected conflict removed the editable result, and a forecast-only
observation removed the threshold control. The case had no page errors or
horizontal overflow. Core 2026.11.3 passed 604 focused cases, including the
existing automation service path and recovery after a timed-out review.

The household Comfort inventory previously contained no indoor resource.
Physical-device registry mapping, live alert thresholds and equivalent HA
and official timings remain open. No household write or SMS was used here.
[Household hardware readiness](2026-12-02-connected-hardware-readiness.md)
· [Private Comfort validation](2026-12-04-private-comfort.md)
