# Historical incident photos and report contracts

## Public official web source

The Verisure Web App 3.9.0 [selected incident module](https://customers.verisure.es/3.9.0/static/js/2389.502571a2.chunk.js)
receives a `mediaId` and transport `type` on incident events. The gallery
reads `xSSmartNotificationsThumbnail(mediaId: String!) { image type }`
for events with templates `F1-Imagen-Fotodetector` or `F3-Imagen-Informe`.
The result is an array. The official component uses a different adapter
for `MEDIA_PLATFORM` and an independent metadata query for detection
annotations.

The same module offers the occupancy report on an incident with
`F2-Ocupacion` and the real-intrusion report on an incident with
`F3-Cancelacion-Real` when `f3_cancelacion_real_report_rollout` admits it.
The [public main bundle](https://customers.verisure.es/3.9.0/static/js/main.92db4f09.js)
names that rollout. The report action sends
`xSSmartNotificationsIncidenceReport` as a mutation with installation,
incident number, event type, deduplicated event descriptions and conditional
labels. It transforms visible events into template, title and body, with
optional interface types. The [Spanish catalog](https://customers.verisure.es/3.9.0/static/js/3542.96afba98.chunk.js)
contains the report labels and interpolation keys. The adapter will need to
preserve the official placeholder/coded-label mapping, including installation
specific zone and device values. The mutation returns base64 PDF data. Feedback
uses its own mutation.

## Implemented still-image read

- The selected incident detail contributes opaque photo references using
  the two observed GraphQL template types. The latest detail and authorized
  roster bind them to one Home Assistant browser session and Verisure
  installation/session. Publishing a new detail revokes the preceding photo
  references. They expire with the roster.
- A click makes one paced thumbnail query, with the reviewed media ID as
  the only GraphQL variable. The adapter still sends the scoped installation
  header. A second browser session, wrong selection or expired observation
  cannot dispatch a provider request.
- The private HTTP response carries at most eight static JPEG or PNG
  images, two MiB in total before base64 encoding, with four million pixels
  per frame. The adapter strips decoder-facing metadata and verifies
  pixels using the same sanitizing path as camera storage. No raw image
  identifiers survive into the response.
- Images are visible in the selected detail for the roster lifetime or
  until the user hides the photos or changes scope. The native installation
  link opens that same detail. The service has synthetic Home Assistant,
  transport and browser verification.
- The compiled Spanish panel made zero photo requests while opening the
  roster and detail, displayed the invented PNG after one click, removed
  it when hidden and showed an intervention result on the second click.

## Remaining acceptance

The historical gallery has no authenticated household compatibility or
latency comparison yet. Media Platform, URL-backed stills, detection
annotations and generated PDFs require their own authorized contracts and
validation. The annotated GraphQL gallery now has an independent synthetic
delivery. [Detection overlay evidence](2026-12-04-incident-detections.md)

PDF parity
requires an eligible incident and confirmation of the authenticated rollout
and report labels; the evidence here is from public client source.
The occupancy path now has a separate synthetic HA delivery.
[Occupancy report evidence](2026-12-04-incident-occupancy-report.md)
