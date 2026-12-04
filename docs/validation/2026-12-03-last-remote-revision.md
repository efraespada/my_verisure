# Last remote inspection date and report in Home Assistant

## Official web source

The versioned Verisure web bundle 3.9.0 measured 1,863,042 bytes with
SHA-256 `08415ec41c6341df5a713a181153dadbf0cda380d3ba50e23f00a30722063b23`.
The System Status route uses DYNAMICINFO (service 97). Module 75519 reaches the
remote inspection date from the maintenance summary when the visit or battery
path does not surface a case. Those sources use GC (67) and DIY (66). The
country rule in module 28584 includes Spain, where the integration's existing
transport is configured. The request maps the selected installation's
`xSSrv.installation.instIbs` into `xSGetLastRemoteRevision($numinst, $instIBS)`.
The official formatter interprets the returned value as a calendar date and
its summary applies a three-month display cutoff. The report uses a separate
`xSGetRemoteRevisionReport` document and upload-date argument.
[Official Verisure bundle](https://customers.verisure.es/3.9.0/static/js/main.92db4f09.js)

HA adds a dedicated explicit date read with the same positive service and
installation requirements for its Spanish transport. It uses the installation
identity already held in the service snapshot and requests `res` plus
`lastRemoteRevision { date }`. An inspection date is preserved as a
calendar date. It does not establish a current health assessment, an overdue
status or the existence of a report. A response without a date is unknown.

## Synthetic verification

One scoped action is available from the My Verisure panel, the native
installation card and the HA administrator service. The sensor and panel use
the same volatile observation, with a separate HA receipt time. The read checks
current scope before and after the paced packet and again before publication.
Expiry, failure, unload and permission changes remove current observations.
Automated reads that encounter a challenge end with intervention required.
The date action performs no background request, preliminary visit or battery
query, download or write.

The HA harness exercised the actual service and registry and compared the
single fixed GraphQL packet. It covered calendar validation, absent dates,
an unrelated or changed installation identity, revoked permission before
dispatch and during transport, changed session, credential challenge and a
late response from an earlier request. Redaction assertions covered the
native and administrator observations.

The compiled Chrome preview showed the invented date and separate receipt,
then an explicit missing date and a failed third read. Revocation hid the
section on the next local catalog update. The cumulative ordinary service
counts were 0, 1, 2, 3 and 3, with zero console errors. Bundle SHA-256
`5347f63933370d4501a22cf8dbfa14be70c91c8d3dbeb394c0a038d4f3134152`.

The pinned HA Core 2026.11.2 run passed 4,856 Python tests. The new policy,
result and native control modules cover all 180 executable statements and
36 branches. All 77 critical modules cover 9,562 statements and 3,104
branches. The 211 Node tests cover every measured line, branch and function.
All 251 installable files matched the staged source bytes.

## Private PDF increment

In official version 3.9.0, module 75519 queries
`xSGetRemoteRevisionReport($numinst, $uploadDate) { data }` with the date of the
latest inspection. It maps `data` to the report action. Module 12577 passes it
to module 2172's `viewPdfBase64` bridge with a `.pdf` filename. The web bridge
renders the Base64 bytes as `application/pdf`. The branch uses the verified
Spanish route and the official strict three-calendar-month window. A future
date is also ineligible in HA.
[Official Verisure bundle](https://customers.verisure.es/3.9.0/static/js/main.92db4f09.js)

The installation card opens the same explicit download as the administrator
panel. The link stores no report receipt or provider identity. The browser
sends the locally issued receipt with an authenticated `POST`. HA takes the
date only from that receipt, requires the current device, active administrator,
owner grant and provider session, and rechecks them before and after the paced
request. A new date read replaces the receipt even for the same date. The
download uses one provider request, returns an at-most-8-MiB PDF attachment with
`Cache-Control: no-store`, and gives no document data to entities, service
responses, catalog, diagnostics or logs. A provider challenge directs the panel
to the official app. The report action sends no SMS, retries or mutations.
[HA frontend authentication](https://contributors.home-assistant.io/frontend/reference/hass-object/)

The HA harness tested the native link and byte-for-byte result of the actual
authenticated HTTP endpoint. It covered current administrator, exact receipt,
date boundaries, scope and identity changes, expiry, concurrency, missing or
invalid documents, verification challenges and provider pauses. The Node tests
covered the authenticated request, bounded result and discard after navigation
or expiry. The browser loaded the compiled panel through the native-style link
and dispatched one synthetic date read. Browser control was interrupted before
the download event could be independently verified. Bundle SHA-256
`94719bc1dccc117af9a5e7d5f1be1d67e9d6f7670f8a69fc28b8d02ffeded721`.

The pinned HA Core 2026.11.2 run passed 4,890 Python tests. All 78 critical
modules cover 9,683 executable statements and 3,128 branches. The 214 Node
tests cover every measured line, branch and function. No real report content
or account information was used in the test.

## Household acceptance

An authenticated installation with eligible service grants and a known
inspection and report is still needed. Compare the same reads in official
System Status and HA before claiming provider equivalence or elapsed timing.
No household remote inspection request or deployment occurred in this checkpoint.
