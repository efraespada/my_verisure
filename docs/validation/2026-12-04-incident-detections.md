# Historical Smart Notifications detection overlays

## Public official contract

The Spanish Verisure web client's Smart Notifications detail uses service
529 for GraphQL detection metadata on supported image events. The card
passes the event's `mediaId` to both `xSSmartNotificationsThumbnail(mediaId)`
and `xSSmartNotifThumbnailMetadata(eventId)`. Its gallery associates
metadata with a thumbnail by their position in the returned arrays.
The metadata result carries `eventId`, status, and frame results
with classification, confidence level and rectangle geometry.
The display helper discards `LOW_SCORING` results and treats status
`204` as missing metadata. The Media Platform branch has its own request.
[Official incident detail](https://customers.verisure.es/3.9.0/static/js/2389.502571a2.chunk.js)
· [Service and display helpers](https://customers.verisure.es/3.9.0/static/js/main.92db4f09.js)

The incident asset SHA-256 is
`f18ba92ecc5188c92a73a319ae37a430732c25ff2aab2df37099b1fc95d865f3`.
The shared main asset SHA-256 is
`08415ec41c6341df5a713a181153dadbf0cda380d3ba50e23f00a30722063b23`.

## HA contract

**View photos with detections** is available for a reviewed GraphQL
image in the current incident when the selected installation grants
services 520 and 529. The installation-card link opens the same private
view as the panel. The ordinary gallery sends one thumbnail request.
The annotated choice sends one additional paced metadata request after
the image validation. The adapter verifies the echoed media identity
and equal frame counts before assigning detections by position.
It bounds the metadata response at 64 KiB and reuses the historical
photo geometry policy to project image-relative rectangles.

The gallery returns an explicit empty, verification, paused or unavailable
metadata result independently of validated thumbnails. An empty gallery
requires only the thumbnail query. Losing the HA administrator grant,
Verisure owner scope, service 529 or the selected incident lease discards
the annotated result. The authenticated response is uncacheable.
Frame identifiers, provider media identities, detection scores and
timestamps stay outside the HA response.

## Synthetic validation

- 6,205 Python tests passed. The project and notification coverage
  gates passed. The incident detection policy covered 20 of 20 lines
  and 10 of 10 branches. The shared Activity detection policy covered
  56 of 56 lines and 26 of 26 branches.
- 334 frontend tests passed with 100% measured line and branch
  coverage. The rebuilt frontend matched its locked sources.
- On Home Assistant Core 2026.11.3, the focused HA harness passed all
  58 incident and Activity photo tests.
- The bundled panel opened the roster and selected detail without any
  photo request. The ordinary gallery displayed two stills. The
  annotated gallery placed the person and animal rectangles at their
  exact relative coordinates on a landscape and a portrait still,
  respectively. A paused metadata reply left both stills displayed.
  Revoking the metadata service cleared the annotated gallery and
  kept the ordinary photo control available.
- The candidate ZIP matched all 326 staged runtime files. Isolated
  Core 2026.11.3 served the exact panel bytes for the candidate and
  the household rollback, without startup errors. An unauthenticated
  request to the incident media route returned HTTP 401 on the
  candidate and HTTP 404 on the rollback.

[Draft review into develop](https://github.com/efraespada/my_verisure/pull/12)

## Household status

An eligible historical incident, the provider's metadata echo, gallery
ordering and equivalent app/HA elapsed time require authenticated
validation. Media Platform and generated reports have separate contracts.
The household panel continued serving the verified `d0a9d00` bundle.
