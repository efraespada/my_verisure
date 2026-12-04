# Context in Smart Notifications incident events

## Public official contract

The Spanish Verisure detail uses the provider's `template` to choose each
event card and reads `userDeviceType`, `interfaceType`, `zone`, `modeDev`
and `eventId` for relevant events. Its disarm mapping distinguishes a
remote, PIN, tag, remote button, hands-free remote and control panel. It
has a separate My Verisure disarm template. Its contact card maps event
codes 20 through 25 to the six positions in the action plan. Its devices
helper maps a zone code to a family, and `E_retardado` gives an intrusion
event the delayed-component presentation. Two verification templates
distinguish a call to the panel from one to the installation's landline.
[Official detail module](https://customers.verisure.es/3.9.0/static/js/2389.502571a2.chunk.js)
· [Official shared bundle](https://customers.verisure.es/3.9.0/static/js/main.92db4f09.js)
· [Spanish locale](https://customers.verisure.es/3.9.0/static/js/3542.96afba98.chunk.js)

The reviewed detail asset SHA-256 is
`f18ba92ecc5188c92a73a319ae37a430732c25ff2aab2df37099b1fc95d865f3`.
The locale SHA-256 is
`c47fd9587ad1bb79948247b2ba74f9d02baead4d99512f025b1bf6df07ff6d67`.

## HA projection

The existing selected-detail query adds `eventId`, reusing the fields
already retrieved for occupancy reports. HA shows reported credential and
interface categories, detector family, positive entry delay, action-plan
position and verification method only when the matching template gives
them meaning. Device and interface codes share a mapping with the PDF
constructor. Recognized event templates now also distinguish reported
responders, contact outcomes, cancellation, occupancy, armed continuation
and confirmed intrusion. The timeline shows one row per reported event, in
reverse provider order, with generic labels for unknown templates.

The authenticated response carries allowlisted classifications and a
bounded contact position. Names, device and incident identifiers, zone
numbers, areas, telephone numbers and comments stay outside the result.
No additional provider calls are needed for the context. The existing
installation-device link opens the same bilingual panel under the same
permissions and selection lifetime.

## Synthetic validation

- All 6,273 Python tests and 339 frontend tests passed. The project and
  notification coverage gates passed. The focused run passed 124 cases
  and measured 38 of 38 executable lines and 22 of 22 branches for the
  context policy, and 187 of 187 lines and 64 of 64 branches for the incident
  lease and projection. The occupancy report tests preserved the same
  substitution inputs. The measured frontend policies met complete line and
  branch coverage.
- Core 2026.11.3 passed all 66 selected HA incident and Activity photo
  tests. The route returned the contextual detail with one provider call and
  kept raw zone, mode and private labels outside the response and logs.
- The bundled Spanish panel started with zero list and detail requests. It
  displayed the key-tag disarm, detector with entry delay, action-plan
  position and panel verification under one request for the selected detail.
  Unknown events retained their generic label. Loss of scope removed the
  entire incident section without issuing another read.
- The candidate ZIP matched all 328 staged runtime files. Isolated Core
  2026.11.3 served the exact panel binaries for the candidate and household
  rollback without startup errors. The incident detail returned HTTP 401
  without authentication on the candidate and HTTP 404 on the rollback.

[Draft review into develop](https://github.com/efraespada/my_verisure/pull/12)

## Household status

Live compatibility of the event values and equivalent official-app and HA
timings remain pending an authenticated eligible incident.
The household panel continued serving the verified `d0a9d00` bundle.
