# Historical stills in Verisure Activity

## Public official contract

The Spanish web client 3.9.0 exposes Activity under timeline service 506.
A timeline record with a positive image indicator and a device opens a
historical thumbnail for the selected installation, panel, device and exact
signal. The timeline GraphQL branch calls `mkGetThumbnail` and leaves
`zoneId` absent. The operation returns signal identity, device information
and image data. The client's VR branch uses Media Platform identifiers.
Detection overlays use a separate metadata read with its own service gate.
[Official timeline](https://customers.verisure.es/3.9.0/static/js/2656.dc21f5a7.chunk.js)
· [Timeline helpers](https://customers.verisure.es/3.9.0/static/js/7251.b8a6743f.chunk.js)
· [Official GraphQL operations](https://customers.verisure.es/3.9.0/static/js/main.92db4f09.js)

| Asset | SHA-256 |
| --- | --- |
| `2656.dc21f5a7.chunk.js` | `257ff7dc63c9aee5baf87a474a88c904ae9d8cf3b694b04158dfc4f4f889d221` |
| `7251.b8a6743f.chunk.js` | `99421b8f9bc2752327db806065a665b64867ac8c77bf8678397fbdb063861037` |
| `main.92db4f09.js` | `08415ec41c6341df5a713a181153dadbf0cda380d3ba50e23f00a30722063b23` |

## HA contract and synthetic evidence

The installation device links to the same private Activity view as the
panel, with zero provider requests on navigation. A confirmed eligible row
offers **Open event photo**. The first page time governs the lifetime of
each photo reference, even through pagination. The reference binds to the
current History instance, Activity receipt and reported event. Unrecognized
identities and repeated provider signal IDs lose photo access. The controls
require an active HA administrator session and current Verisure owner scope
for the selected installation.

An eligible selection makes one paced historical thumbnail request with a
3 MiB transport cap. The adapter verifies signal and device identity before
projecting one static JPEG or PNG with a 2 MiB decoded input limit and a
four-million-pixel ceiling. Image metadata is stripped. The authenticated
response is uncacheable and the browser clears it on hide, navigation, a
different page receipt, loss of grant or expiry. Provider identities,
image payloads and private labels stay out of query logs and diagnostics.

The compiled Spanish panel opened with no thumbnail read and showed the
photo control on one of two synthetic events. One explicit read displayed
a 16-by-16 PNG inside that event. Hide removed it. A synthetic verification
challenge showed an intervention message. Revoking the administrator grant
while the image was open removed both the image and its control.

The pinned Core 2026.11.2 suite passed 6,091 cases, followed by one targeted
regression proving that an already projected page cannot authorize a photo.
The photo policy, HTTP route and updated private history gates reached
complete measured executable line and branch coverage.

Core 2026.11.3 passed 29 selected HA cases. The Node suite passed 325
tests at complete measured line, branch and function coverage. The
candidate ZIP matched the 320 staged runtime files. Isolated Core
2026.11.3 served the exact candidate and rollback frontends with zero
setup errors. The candidate photo route returned 401 without a session,
and the same route returned 404 after restoring the previous package.

## Household status

The household panel asset still matches the previously validated
`d0a9d00` deployment. An authorized timeline page containing eligible
historical media and equivalent app/HA timing are pending. Media Platform,
detection overlays and connected-camera playback have separate acceptance
gates.
