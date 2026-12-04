# Reported status of a Smart Notifications incident

## Public official contract

The Spanish Verisure detail classifies the transformed event sequence.
The shared query hook applies the detail's `outputTransform` before
calling its completion handler. That transform filters known timeline
templates, adds display events, and reverses the sequence. The status
handler takes the first decisive template in this display order. None
of its decisive templates are synthesized by the transform.
[Official detail module](https://customers.verisure.es/3.9.0/static/js/2389.502571a2.chunk.js)
· [Official shared query hook](https://customers.verisure.es/3.9.0/static/js/main.92db4f09.js)

| Observed templates | Official presentation meaning |
|---|---|
| `F1-Cancel-Confia`, `F1-Contingencia`, `F1-CEXITO`, `F2-Close-Incident` | Closed |
| `F2-Cancelacion`, `F2-Cancel-FLS`, `F3-Cancelacion` | Closed, with a specific no-contact presentation when the sequence contains `F2-No-locali` |
| `F3-Guardian`, `F3-Police` | Verification involving a responder |
| `F2-No-locali-FB1`, `F2-No-locali-FB2`, `F2-No-locali-FB3` | Verification after reported authorized presence, an animal, or an opening |
| `F3-Cancelacion-Real` | Confirmed intrusion |

The reviewed detail asset SHA-256 is
`f18ba92ecc5188c92a73a319ae37a430732c25ff2aab2df37099b1fc95d865f3`.
The main asset SHA-256 is
`08415ec41c6341df5a713a181153dadbf0cda380d3ba50e23f00a30722063b23`.

## HA projection

The authenticated details include a stage derived from the exact selected
incident. HA uses the same first-decisive-template rule over reverse
provider order. The selected event shape and dates pass existing validation
first. The roster independently displays the `open` value from its own
receipt. With no decisive template, the detail shows that the result is
unreported. A confirmed-intrusion template stays visible in the summary
after a later closure. The no-contact stages can show the latest supported
feedback category in the same display order.

The summary uses bounded classifications only and shares the existing
five-minute browser and provider lease. It arrives in the single explicit
detail response. The private bilingual panel and installation-device link
use the same view. The summary describes the historical incident as
reported by Verisure. Live alarm state retains its independent source.

## Synthetic validation

- All 6,295 Python tests and 341 frontend tests passed, including 86
  focused Python cases. The project and notification coverage gates passed.
  The state policy covered 28 of 28 executable lines and 14 of 14 branches.
  The incident policy covered 188 of 188 lines and 64 of 64 branches.
  The measured frontend summary and detail controller reached complete line
  and branch coverage.
- Core 2026.11.3 passed all 66 selected HA incident and Activity photo
  cases. The private detail delivered state, event context and the report
  selection using the same fixed transport and authenticated browser scope.
- The compiled Spanish panel started with zero reads. A roster row stayed
  open while its separately read detail showed closure, confirmed intrusion
  and a reported opening. The second row showed an unreported detail stage.
  Each detail used one request. Selecting the second row replaced the first
  summary, and loss of scope cleared the private section.
- The candidate ZIP matched all 329 staged runtime files. Isolated Core
  2026.11.3 served the exact panel binaries for the candidate and household
  rollback without startup errors. The incident detail returned HTTP 401
  without authentication on the candidate and HTTP 404 on the rollback.

[Draft review into develop](https://github.com/efraespada/my_verisure/pull/12)

## Household status

Authenticating a compatible incident and comparing the app and HA review
times remain pending. The household panel continued serving the verified
`d0a9d00` bundle.
