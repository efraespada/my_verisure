# Reported Verisure sensor suspensions

## Public official contract

The Spanish web client 3.9.0 uses `xSGetDeviceScheduler` from its status
overview. The service-98 gate sends `device: "ALL"` with the selected
installation and panel. The result contains schedule rows and the same
operation can read a single detector. The module defines both read and
write operations separately. [Official main](https://customers.verisure.es/3.9.0/static/js/main.92db4f09.js)
· [Official status view](https://customers.verisure.es/3.9.0/static/js/7706.94b435fd.chunk.js)

The Spanish detector card sends the exact zone from the device family and
numeric device code. Codes under 10 use two digits. It shows a suspension only
when the selected-device result contains a schedule and reports an inactive
flag. The published detector family allowlist is SR, QR, QP, MG, MC, YR, XR,
YS, YP, XP, MP and MR. The card performs separate country, eligibility,
device-count and user-interaction checks for changing protection. Those
write decisions are outside the read contract.
[Official detector card](https://customers.verisure.es/3.9.0/static/js/8906.0742652a.chunk.js)
· [Official suspension screen](https://customers.verisure.es/3.9.0/static/js/467.57aada84.chunk.js)

| Asset | SHA-256 |
| --- | --- |
| `main.92db4f09.js` | `08415ec41c6341df5a713a181153dadbf0cda380d3ba50e23f00a30722063b23` |
| `7706.94b435fd.chunk.js` | `b84072ad396251e4dffd6ed5731206cb2211969340add1ca164e1940d3689c03` |
| `8906.0742652a.chunk.js` | `f5395938395319e8bafff645b6b29d5382681bccb7b8ed2da33c3e31b8f25faf` |
| `467.57aada84.chunk.js` | `65c613bb2b7a521e9533b7545c329b7575030eaafbde9368befe02d1b42479b8` |

## HA contract and synthetic evidence

The native installation and eligible detector cards link to the same private
view as the panel with zero provider requests. Each explicit read sends one
paced request. The transport selects only the result, device, date, time and
active fields. Raw zone codes and schedule identifiers stay outside the HA
response. An unregistered zone can appear as an anonymous aggregate entry
with its reported date and time. A per-device reply for another zone fails.
An aggregate active flag cannot become a per-device state. Invalid dates
and times stay unknown and malformed rows make the list incomplete.

The read requires a loaded opted-in entry, service 98, current Verisure owner
scope and an active HA administrator session. Unique reported zones are
mapped to enabled HA devices. Provider inactivity alone does not remove a
detector's read control. The view clears on a selection or scope change,
navigation, logout, expiration or an unsuccessful read. The published
observation carries the timestamp when HA received it. No durable HA entity
or automation result stores a suspension.

The compiled Spanish panel opened through the native-style link with the
requested synthetic detector selected and no provider request. Three explicit
reads checked the selected status and unchanged civil time, the aggregate
view with an anonymous row and an incomplete list, and a verification
challenge. Switching selection cleared the prior reading. Revoking the
administrator grant removed the section.

The pinned suite passed 6,050 HA/Python tests. Core 2026.11.3 passed 53
selected cases. The new application policy, native link and HTTP view
achieved complete measured Python line and branch coverage. The Node suite
passed 322 tests at complete measured line, branch and function coverage.
The package matched 318 runtime files in the staged source. Isolated
Core 2026.11.3 served the exact candidate and rollback panels with zero
setup errors. The new route required authentication in the candidate and
returned 404 after restoring the previous package.

## Household status

The official source and synthetic transport establish admissible reads. The
live household service-98 grant, result semantics and equivalent operation
timings remain pending. A real suspension or restoration has separate owner
authorization, contract and protection-effect gates.
