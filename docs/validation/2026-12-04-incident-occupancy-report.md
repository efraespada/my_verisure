# Historical Smart Notifications occupancy report

## Public official contract

The Spanish Verisure web detail enables its occupancy PDF for an incident
that contains `F2-Ocupacion`. It issues
`xSSmartNotificationsIncidenceReport` with the selected installation,
the integer incident number, `F2-Ocupacion`, deduplicated descriptions and
optional coded labels. The detail reverses the provider event order,
adds contextual events for verification, and filters report images using
`F3-Imagen-Validada` and the three most recent image events. Descriptions
use `%FIELD%` placeholders and include an interface-type list for specific
disarm variants. The official Spanish locale supplies the placeholder keys.
The mutation returns inline base64 PDF data. Feedback has its own action.
[Official detail module](https://customers.verisure.es/3.9.0/static/js/2389.502571a2.chunk.js)
· [Spanish locale](https://customers.verisure.es/3.9.0/static/js/3542.96afba98.chunk.js)

The source SHA-256 values are
`f18ba92ecc5188c92a73a319ae37a430732c25ff2aab2df37099b1fc95d865f3`
for the incident detail and
`c47fd9587ad1bb79948247b2ba74f9d02baead4d99512f025b1bf6df07ff6d67`
for the locale. The real-intrusion variant additionally checks
`f3_cancelacion_real_report_rollout` through the official client's remote
configuration. Its effective value for the household is unknown.
[Official shared bundle](https://customers.verisure.es/3.9.0/static/js/main.92db4f09.js)

## HA contract

The installation-device link and My Verisure panel lead to a single
authenticated history view. The occupancy download appears on a selected
detail with the occupancy marker. The adapter
builds the report from the same bounded detail request. It uses Spanish
event descriptions with the provider's placeholders and a closed mapping
for recognized codes. The source person's name is used only as a presence
flag for a default label. User and contact names, areas, comments, report
input and incident numbers stay outside the HA detail response.

The reference binds the exact report to the installation, provider
session, authenticated HA refresh token, and selected incident. Selecting
a fresh detail replaces the earlier report reference. A click makes one
paced generation request. The server validates current authorization and
the lease around dispatch and receipt, then validates the bounded PDF.
The browser starts an attachment download only while the original view is
current. The PDF uses a fixed local filename and an uncacheable response.
This operation is interactive. Challenges and provider limits produce
private intervention and pause feedback. A retry requires another click
within an eligible lease.

## Synthetic validation

- 6,229 Python tests and 337 frontend tests passed. The report constructor
  covered 101 of 101 executable lines and 44 of 44 branches. The lease
  policy covered 184 of 184 lines and 62 of 62 branches. The HTTP view
  covered 42 of 42 lines and both branches. The frontend coverage gate
  measured complete line and branch coverage of the incident controller.
- Core 2026.11.3 passed 65 incident and Activity photo harness cases.
  The native installation link made no provider request on navigation.
  The download tests exercised exact mutation variables, cross-browser
  denial, competing requests, scope loss, expiry and deliberate retry.
- The bundled panel showed the download only on the eligible detail.
  Opening either detail requested zero reports. A simulated provider pause
  left the detail accessible, and a second deliberate click initiated a
  download with the expected filename and exact synthetic PDF bytes.
- The candidate ZIP matched all 327 staged runtime files. Isolated Core
  2026.11.3 served the exact panel binaries for the candidate and household
  rollback without startup errors. The report route returned HTTP 401
  without authentication on the candidate and HTTP 404 on the rollback.

[Draft review into develop](https://github.com/efraespada/my_verisure/pull/12)

## Household status

An authenticated occupancy incident and a comparative app/HA timing are
still required. The provider-rendered document and substitution results
need a real report with supported coded labels. The real-intrusion PDF
requires positive rollout evidence before admitting that operation.
The household panel continued serving the verified `d0a9d00` bundle.
