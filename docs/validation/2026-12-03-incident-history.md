# Private Verisure incident history

## Public official web source

The Verisure Web App 3.9.0 [incident-list module](https://customers.verisure.es/3.9.0/static/js/4710.a5ed3018.chunk.js)
issues one network-only `xSSmartNotificationsIncidenceList` query on the
selected installation with `numinst: String!`. It selects the date,
incident number and open flag. The SMARTNOT route skips personal protection
workspaces. It reverses the returned array for display and formats incident
dates from Unix seconds in UTC. Navigation to an incident uses a separate route.
The SHA-256 of the public asset is
`cb2321eb7fbf1038bd51e3ffbaacde7f2ad99c4b8ae83f571e3ae4ed11d9393b`.

The [detail module](https://customers.verisure.es/3.9.0/static/js/2389.502571a2.chunk.js)
queries one selected incident using its number and installation. It includes
location, actor, contact, comment and media fields. Report generation and
feedback have distinct mutations. The [selected-detail validation](2026-12-03-incident-detail.md)
records the subsequent event timeline and its opaque roster selections.

## Source candidate validation

- The loaded owner installation requires optional Management, an enabled
  installation device and positive active and visible Smart Notifications
  service 520. The caller must be an active Home Assistant administrator.
- The native installation button sends a static link to the same panel section.
  Opening the section makes zero provider calls. An explicit read makes one
  fixed query through the shared request gate. The transport fixture exercises
  that request budget, revoked permissions and competing clicks.
- The response contains only date, reported open state and a count of rows
  omitted for missing or invalid references. Provider numbers are used in
  memory to reconcile duplicates. Conflicting rows fail the read. The reader
  rejects responses above 256 records and preserves unknown dates and
  flags. The result uses authenticated HTTP with `no-store` and volatile browser
  state. Catalog responses and installation entity state contain no rows.
- A provider verification challenge or pause produces an explicit terminal
  result. Neither causes replay or an SMS request. The live notification path
  retains its existing open-incident reconciliation and polling.
- A browser with the compiled panel and a Spanish synthetic fixture observed
  zero requests on entry, one on the first click, open and closed rows in UTC,
  explicit unknowns and an omitted-record indication. Hiding cleared the rows.
  The second click received an intervention response without replay. An
  installation without the grant rendered no incident-history section.

## Household status

This delivery has no authenticated household incident-history read or
deployment. Provider response compatibility and equivalent HA/app wall-clock
timings remain open. The one-call budget is a synthetic transport result.
