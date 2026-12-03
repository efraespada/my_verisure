# Private Verisure incident detail

## Public official web source

The Verisure Web App 3.9.0 [selected incident module](https://customers.verisure.es/3.9.0/static/js/2389.502571a2.chunk.js)
parses the selected incident's number from the route and makes a network-only
`xSSmartNotificationsIncidence` query with `numinst: String!` and
`incidenceNumber: Int!`. Its completion handler reduces the direct array.
The view reverses its transformed events and formats the occurrence and
event times from Unix seconds in UTC. The public asset's SHA-256 is
`f18ba92ecc5188c92a73a319ae37a430732c25ff2aab2df37099b1fc95d865f3`.

The module contains a template-to-presentation mapping. The adapter recognizes
template families for a disarm, intrusion signal, camera detection, Wi-Fi
sensing, contact round, verification, closure, guard service, police and
incoming contact. Unknown templates remain generic events. HA presents
provider event rows in reverse order without the synthetic annotations
added by the official presentation. The official detail can also request
configuration and media; feedback and PDF generation are distinct mutations.

## Source candidate validation

- The roster enables detail for rows with canonical positive GraphQL integer
  incident numbers. Only a random reference leaves the adapter. One volatile
  roster per authenticated Home Assistant browser session binds references
  to the current Verisure installation, permissions and session. A new roster
  supersedes the earlier roster for that browser session.
- At most eight rosters per installation retain references, each for five
  minutes. A local timer releases expired entries even when the panel closes.
  Stale, foreign and expired references are rejected before dispatch.
- An explicit selected-record click makes one provider query, with
  `template incidenceNumber incidenceDate date` as its selection. The result
  validates every event against the selected incident and rejects inconsistent
  occurrence times. The detail response contains the occurrence time and
  bounded event times and categories. Installation state and WebSocket catalog
  data carry no timelines or selections.
- The Home Assistant HTTP fixture covers scope, a second browser session,
  expiry during delivery, JSON validation and the one-round-trip budget.
  Terminal challenge and paused responses initiate no replay or SMS.
- The compiled Spanish panel displayed one eligible detail control and made
  one detail request after one roster request. It showed known and unknown
  events, cleared the selected record when hidden, and displayed an
  intervention result on the next explicit detail request.

## Household status

The request contract comes from public official source inspection.
Transport and acceptance fixtures use invented data. An authenticated
household read, timeline compatibility and equivalent wall-clock timing
remain pending. The [historical photo delivery](2026-12-03-incident-photos.md)
records the subsequent GraphQL gallery and the distinct report contract.
