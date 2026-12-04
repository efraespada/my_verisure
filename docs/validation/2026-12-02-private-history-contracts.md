# Activity and inbox: public transport findings

Date: 2026-12-02. This report updates the older main-only audit with current
lazy-module evidence. It does not claim household/account acceptance or deployment.
The [implementation plan](../superpowers/plans/2026-12-02-private-history-and-inbox.md)
tracks the private read policies, adapters, shared observations, native controls
and administrator view separately.

## Source identity and method

The unauthenticated [login loader](https://customers.verisure.es/owa-static/login)
still references `/3.9.0/static/js/main.92db4f09.js`. Its main asset is 1,863,042
bytes, SHA256 `08415ec41c6341df5a713a181153dadbf0cda380d3ba50e23f00a30722063b23`,
matching the retained previous contract snapshot. The loader's chunk hash table
and main route/lazy imports identify the following public modules; no guessed
private endpoint, authenticated request, native app action or interception was used.

| Public source | Bytes | SHA256 |
|---|---:|---|
| [Timeline](https://customers.verisure.es/3.9.0/static/js/2656.dc21f5a7.chunk.js) | 13,576 | `257ff7dc63c9aee5baf87a474a88c904ae9d8cf3b694b04158dfc4f4f889d221` |
| [Timeline helpers](https://customers.verisure.es/3.9.0/static/js/7251.b8a6743f.chunk.js) | 17,195 | `99421b8f9bc2752327db806065a665b64867ac8c77bf8678397fbdb063861037` |
| [Mailbox](https://customers.verisure.es/3.9.0/static/js/6558.cbb92d5b.chunk.js) | 9,296 | `91bd7c3ca69f011f30a3f5ac1e2a22fd27daecba90bdb1feea77c1450fe3c966` |
| [Message detail](https://customers.verisure.es/3.9.0/static/js/1078.ac8ebec0.chunk.js) | 9,255 | `f0a4b3470d45ea937bd71633c8ae7d5645d372821d77f42a43f5b58a451cee8f` |

All downloaded content is public client source, not account traffic. The files
were inspected as text, without executing the downloaded JavaScript. The browser
text-fetch tool could read the login page but could not retrieve the main script;
direct unauthenticated downloads supplied the source bytes. No private captures,
credentials, messages, household labels or location were used or retained.

## Activity

`ActV2Timeline` reads `xSActV2` under service `TIMELINE = 506`. The route requests
30 records, starting at offset zero. Additional pages advance the offset by 30;
the CSV export's 300-row request is a separate action. The default time filter
is LASTMONTH. Explicit dates select BETWEENTIMESTAMPS. The query also declares
optional signal filters, device/alias/key fields and locksmith metadata. A general
unfiltered request uses signal filter `[0]`.

The selected records include signal identity, type, occurrence time, alias, actor,
source, device information, image and incident references. Those references do
not authorize a new capture, incident action or lock/alarm operation. HA must
project private text without passing these records to the live notification hub.
Unknown event codes or occurrence times must remain unknown.

The timeline passes its date-to value at 23:59:00, formatted with the main date
helper's `YYYY-MM-DD HH:mm:ss`. The shared CSV helper has a different compact
date format; it is not the timeline query's format. Effective installation time
zone, DST and whether the server treats the boundary inclusively are unverified.
HA should preserve provider wall-clock semantics and avoid claiming a converted
instant, measurement age or complete day beyond that boundary.

The earlier inventory categorized `xSGetSignals` as historical activity. Its main
client call sites resolve smart-lock state/operation responses using a reference
and counter. It is not the timeline query. The original November inventory is
retained as historical evidence; the current SDD records this correction.

## Inbox, counters and side effects

`Notifications` reads `xSGetNotificationsInbox` with `GetNotificationsInboxInput`
containing a category and zero-based page. It selects the response category,
page count and message identity, title, body, creation date, unread state, request
and extra attributes. The same official document also selects independent
`xSGetNotificationsNotifier` categories/counts. An HA page need not request
unrelated counters merely to decorate it. Missing data must not become an empty
list or zero count.

The official ALARM and EVENT tabs use GraphQL. NEWS still reads the native
notification bridge. Therefore the older claim that every inbox message lacks
an HA-capable transport is too broad. GraphQL availability does not establish a
NEWS transport or promise a complete mailbox/FCM history.

The main client maps `MAILBOX = 89`. A rollout named
`notifications_inbox_new_design` and generic service metadata `newDesignInbox`
select presentation paths. Positive active/visible service authorization and a
successful scoped server response are separate requirements; a flag alone does
not grant permission. Real installation-specific contract/rollout compatibility
still needs an authorized read acceptance.

Opening an ALARM/EVENT detail in the official client dispatches
`xSUpdateNotifications` with READ. Marking it unread uses UNREAD. Its inputs are
notification identities without an explicit installation argument, so any future
HA write must establish fresh installation/session/resource provenance. NEWS
detail/deletion uses native methods. HA read-only rendering must not copy those
effects, follow `request`/extra-attribute deep links, call a phone number or
interpret provider text as HTML.

The official mailbox renderer's page-count projection appears to read `pages`
from the notifier rather than the inbox root selected by its document. This is
a static client observation, not a verified server failure. The HA adapter must
validate the selected inbox root's own category/pages and reject impossible
navigation rather than copying that projection or inventing a page count.

## Current synthetic evidence and open acceptance

The new pure input/projection policy passed 78 synthetic cases with 100%
executable lines and branches (143 statements, 50 branches). Requests reject
unknown fields, noncanonical booleans/integers, invalid Gregorian dates, excessive
pages/rows and native/mutation inputs. Projections preserve literal bounded text,
unknown occurrence/read state and zero counts, remove raw IDs/links/actions, and
distinguish duplicate records from contradictory copies of one scoped identity.
An initial run failed because the policy module did not yet exist. Its first
green run passed all cases but used an invalid coverage source path and collected
no coverage; the corrected directory-source run supplied the measured result.

The initial adapter/policy regression run passed 93 cases. Adding the existing
provider/service tests passed 490. Each new read issues one fixed query, uses the
existing session/request gate and sends no mutation, SMS, bridge call or media
request. New action/permission regressions failed before those actions existed.
These are synthetic transport tests, not live service acceptance. Full shared
state, pagination, native/panel acceptance, whole-suite gates, CI and publication
remain tracked in the plan until executed.

Authenticated page shape, historical scope, body limits, read-state preservation
and equivalent official/HA latency remain unverified. Provider offset/page reads
do not establish an immutable snapshot, stable sorting or freedom from gaps while
new records arrive. Native NEWS, state changes and expanded incident/media flows
remain independent work. The last verified household remains `d0a9d00`, management
disabled; this campaign does not alter its pending key-list-only question.
