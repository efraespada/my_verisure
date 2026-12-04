# Magnetic contact state through the My Verisure panel and HA device cards

## Official web source

The public Verisure web bundle for version 3.9.0 was fetched over HTTPS
without a customer session or cookies. The main asset measured 1,863,042 bytes
with SHA-256 `08415ec41c6341df5a713a181153dadbf0cda380d3ba50e23f00a30722063b23`.
The Home Status route is `/home-status` and uses `HOMESTT` (service 531).
Module 73839 declares `xSGetDSRDevicesInfo`. Module 75519 joins its
`zoneId` to the inventory device address using the formatter from module
8055. Module 3119 admits `MG` and `MR` and displays `magneticState.value`
(`open` or `closed`) and `magneticState.timestamp`. For example, an
invented MG code `1` joins to `MG01`, and an invented MR code `010`
joins to `MR010`. Door and window categories have a separate query.
[Official Verisure bundle](https://customers.verisure.es/3.9.0/static/js/main.92db4f09.js)

The integration requests only `res`, `devices.zoneId`, and
`devices.magneticState { value timestamp }` for the selected installation.
Provider-reported time is retained verbatim when valid. HA records its own
receipt time separately and keeps the observation current for five minutes.
The branch uses a generic opening diagnostic for both device types.

## Synthetic verification

The pure projection covers ASCII address normalization, stable HA references,
ambiguous matches, omitted and duplicate reports, unknown values and invalid
timestamps. Scope binds a read to the current panel, owner entitlement,
session and eligible device references. An installation or device button
uses the same management action as the panel and updates all eligible contacts
with one paced request. The adapter reuses current inventory and makes no
additional list or category request. Expiry, failure, unload, scope change and
late concurrent results clear or reject current observations. A read challenge
returns intervention required, with no SMS sent by HA.

The HA harness exercised the actual service and native device registry,
diagnostics, WebSocket catalog, and authorization. The compiled panel was
tested in Chrome against an invented installation. It displayed open, closed
and unknown after one action, showed both dates independently, and cleared
current observations on a failed second read. Permission removal hid the
section without another contact action. The loopback demo required one reload
to initialize. The accepted bundle was
`46957a7afdbd0f2e9d97e2147b67aebc5f50944490a4f99d2b2d0dfa89eddc14`
and the browser reported zero console errors for the scenario.

The pinned HA Core 2026.11.2 harness passed 4,810 Python tests. The three
new critical modules covered all 239 executable statements and 66 branches.
The 206 Node tests covered every measured line, branch and function. All
248 installable ZIP entries matched their staged source bytes.

## Household acceptance

No authenticated DSR request, household deployment, or physical contact test
was performed for this slice. Household acceptance needs an owner session
with service 531 and an identifiable eligible contact. Compare the same
read in Home Status and HA, including the reported time and elapsed time.
RF, battery, firmware, device loss, arm state and diagnostic report semantics
require separate evidence.
