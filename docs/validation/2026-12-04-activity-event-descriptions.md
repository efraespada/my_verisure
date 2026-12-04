# Verisure activity event descriptions

## Public official web evidence

The official timeline resolves the `type` value against its event definitions.
It uses `signalType` separately for context such as certain scheduler
presentations. Its English and Spanish catalogs clarify that the early open
and close codes describe alarm state changes. The implementation uses original
HA wording based on those meanings. [Official timeline](https://customers.verisure.es/3.9.0/static/js/2656.dc21f5a7.chunk.js) · [Timeline helpers](https://customers.verisure.es/3.9.0/static/js/7251.b8a6743f.chunk.js) · [Event definitions](https://customers.verisure.es/3.9.0/static/js/main.92db4f09.js) · [Spanish catalog](https://customers.verisure.es/3.9.0/static/js/3542.96afba98.chunk.js) · [English catalog](https://customers.verisure.es/3.9.0/static/js/9373.f894b2b2.chunk.js)

| Asset | SHA-256 |
| --- | --- |
| `2656.dc21f5a7.chunk.js` | `257ff7dc63c9aee5baf87a474a88c904ae9d8cf3b694b04158dfc4f4f889d221` |
| `7251.b8a6743f.chunk.js` | `99421b8f9bc2752327db806065a665b64867ac8c77bf8678397fbdb063861037` |
| `main.92db4f09.js` | `08415ec41c6341df5a713a181153dadbf0cda380d3ba50e23f00a30722063b23` |
| `3542.96afba98.chunk.js` | `c47fd9587ad1bb79948247b2ba74f9d02baead4d99512f025b1bf6df07ff6d67` |
| `9373.f894b2b2.chunk.js` | `440c7e450651b6285ef4519251bd885d54428bed4035b72e191b72870eb3550d` |

Descriptions cover 129 codes, including 111 of the 112 codes in the current
filters. Code 509 identifies both a failed lock routine and a failed
activity enquiry in the official definitions, so the timeline retains its
raw value. For codes 25 and 26 the end/start symbols and localized directions
conflict. Both display a power event alongside the distinct provider code.
Unrecognized textual and numeric values stay visible literally. The formatter
uses canonical decimal strings and integers without considering `signalType`
as equivalent to `type`.

## Scope and rollout

The native installation link opens the same explicit activity view as the
panel and makes no provider request. The existing native read button still
uses the original activity service. Focused key history keeps its existing
source and attribution requirements. Both panel views translate already
projected events and preserve the original values and timestamps. No field,
additional provider request, live event or mutation is introduced. Routine,
device and credential-specific explanatory fields need further acceptance.

## Synthetic verification

Home Assistant Core 2026.11.2 passed all 5,710 Python tests and the frontend
passed 287 Node tests. The native history entity module covered all 114 lines
and 32 branches. The event formatter covered all measured lines, branches
and functions. Project and notification coverage, lint and type checking
passed. The generated panel and third-party notices matched locked sources.

In the compiled Spanish panel, both native-style links opened with zero
provider requests. One general activity read described code 31, displayed
code 509 literally and preserved the synthetic actor, device and timestamp.
One focused key read displayed code 41 with its description and retained the
attributed event's timestamp. The HA native link test verified current grant
and administrator admission, local link creation and zero provider calls.

All 290 runtime files in the package matched the Git index. Isolated Core
2026.11.3 served the exact candidate and `d0a9d00` rollback bundles. The
existing Conéctame route still required authentication in the candidate and
was absent after rollback. The candidate panel bundle SHA-256 is
`33ab9d2c0d01b870b0740bc95f16a38e7dee995cc35b1c89707e7fa287a86a91`.

## Household acceptance

The descriptions have public source and synthetic transport evidence. The
candidate's presentation has not been compared against an authenticated
household activity page or timed against its equivalent in the official app.
