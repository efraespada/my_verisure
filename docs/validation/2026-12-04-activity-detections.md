# Historical Activity detection overlays

## Public official contract

The Spanish web client 3.9.0 uses service 529 for Image Metadata. Its
Activity thumbnail path requests `mkGetDetectionMetadata` after a successful
GraphQL image. It passes the selected installation and signal, with
`zoneId` absent in Activity. The result can carry its signal, zone and an
array of image detection results. The client treats status `204` as missing
metadata, discards `LOW_SCORING` results and gives the Activity thumbnail
only the first frame. Its overlay interprets the reported coordinates as a
rectangle center in source-image pixels. [Official timeline](https://customers.verisure.es/3.9.0/static/js/2656.dc21f5a7.chunk.js)
· [Official GraphQL and overlay source](https://customers.verisure.es/3.9.0/static/js/main.92db4f09.js)

The source assets match SHA-256 `257ff7dc63c9aee5baf87a474a88c904ae9d8cf3b694b04158dfc4f4f889d221`
and `08415ec41c6341df5a713a181153dadbf0cda380d3ba50e23f00a30722063b23`,
respectively. The findings come from public source inspection.

## HA contract and synthetic evidence

The Activity view and native installation link share **Open photo with
detections** when the current Verisure owner scope grants services 506 and 529.
The ordinary photo button makes one provider read. The detections choice
makes one additional paced read after validating the exact historical image.
The metadata request selects only identity, status, classification, level and
geometry and limits the response to 64 KiB.

The verified signal and full zone bind the detection result to the sanitized
thumbnail. The first frame supplies at most 32 non-low-scoring detections.
The application clips valid rectangles to the original image bounds and sends
image-relative percentages and bounded classification labels. Provider
identifiers, confidence, timestamps and frame identifiers stay private.

The compiled Spanish panel issued zero reads on opening the Activity link.
The plain photo omitted overlays. The annotated option rendered a synthetic
centered rectangle on a 200-by-100 image at 25% from each edge with 50% width
and height. The accessible labels included the reported category. A simulated
pause preserved the photo and removed the overlay. Revoking only service 529
cleared the annotated result and kept the plain photo control.

The pinned Core 2026.11.2 suite passed 6,124 tests and Core 2026.11.3
passed 38 selected cases. The new detection policy, private HTTP route,
image adapter and management transport reached complete measured line and
branch coverage. All 327 Node tests passed with complete measured line,
branch and function coverage. The distribution matched all 321 staged
runtime files. Isolated Core 2026.11.3 served the exact candidate and
rollback frontends without setup errors and returned 401 and 404 for the
private route, respectively.

## Household status

The current household panel still matches `d0a9d00`. Service-529 access
on the household installation, a qualifying historical image, zone identity
and equivalent app/HA latency remain pending. The source and synthetic tests
establish the request count and privacy behavior.
Malformed or out-of-scope metadata, no content, pause and provider verification
remain distinguishable from a successful empty result. A metadata failure
keeps the already validated photo visible while permission and the original
Activity lease remain current. Revocation or replacement discards the response.

## Household status

Live service-529 entitlement, matching response shape, a real eligible photo
and equivalent app/HA timing are pending. Media Platform and connected-camera
playback retain separate acceptance gates. This delivery does not start a
capture or change any provider setting.
