# Private installation action plan overview

## Public official web source

The 3.9.0 Action plans screen gates the installation route on `PLAN` (service
45) and calls `mkActionPlans` with the selected installation. The same workspace
selector can resolve a distinct service number outside the installation
workspace. The main bundle defines a separate `xSPersonalProtectionPlan` query
with an optional device UUID. HA uses the installation `xSPlans` root and binds
it to the current owner installation throughout the request.
[Official main bundle](https://customers.verisure.es/3.9.0/static/js/main.92db4f09.js)
· [Official Action plans screen](https://customers.verisure.es/3.9.0/static/js/5755.310819c6.chunk.js)

The respective SHA-256 values are
`08415ec41c6341df5a713a181153dadbf0cda380d3ba50e23f00a30722063b23` and
`aa532829f8d5c2a6ebe86a8e6be7a0de87a11bd81b56846420696ae67429d74e`.
The official transform identifies 0 as general and 15 as vacation, with an
emergency collection for IDs above 20. The published `plans` selection does
not establish a per-plan contacts filter. The HA query omits names, contacts
and phone data at transport. The projection discards IDs and ignores plan types
outside the general and vacation scope. The recorded `activated` flag is tracked
separately from effective activation, which the official view derives from date,
time, country and premium behavior.

## Synthetic implementation acceptance

- The installation-device button and the panel open the same view. An explicit
  read admits an active HA administrator, current Verisure owner scope, a fresh
  service-45 entitlement, matching session and enabled management. Role, service,
  session and user revocation discard an in-flight result. Unsupported responses,
  provider pacing and verification requests have distinct safe outcomes.
- The real adapter test asserted the exact GraphQL field selection, one request
  and no workspace override, contact projection or automatic repeat. Malformed
  and duplicate records do not become false absence. The catalog, device state
  and link contain no plan details. The private response uses `no-store` and the
  panel keeps it for at most five minutes.
- The compiled Spanish panel opened from a synthetic installation link with zero
  reads. The first click showed the general and vacation plans, the recorded
  disabled setting, the civil start including seconds, and a date-only end.
  Hiding cleared the rows. A second read showed absence and a third returned
  verification required with no stale plan data. The fixture counted one
  request per explicit read.
- The pinned HA Core 2026.11.2 suite passed 5,507 cases, including all 47 cases in
  the focused plan and prior schedule test run. The new application, HTTP and
  native-link modules passed complete executable line and branch coverage. Both
  project coverage gates passed. The frontend passed 259 cases with complete
  measured line, branch and function coverage. Type checking, architecture,
  lint and bundle consistency passed.
- The 270-file package matched the source candidate. An isolated replacement and
  rollback restored all 188 previous runtime files and preserved the synthetic
  HA configuration. The candidate ZIP SHA-256 was
  `8487915eec2370e805e918b1ac395e3b40e05d1a813d4dd3ce862b4bb9f8b998`.

## Household and contract gates

Household service entitlement, authenticated response shape and comparable
provider timing remain pending. The private overview does not infer a current
vacation state from these fields and does not change any plan. Contact access
and `mkUpdatePlan` need their own workspace, consent and preservation evidence.
The different service-505 absence schedule remains a separate read.
