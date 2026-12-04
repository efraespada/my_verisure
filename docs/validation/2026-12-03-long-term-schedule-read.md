# Private long-term connection schedule read

## Public official web source

The version 3.9.0 Long-term connection route is listed under installation
service 505. Its landing query includes separate `xSLongTermSchedule` and
`xSLongTermPlan` roots. The published bundle also defines the schedule
root alone with the period ID, start/end dates and local hours, and
interior and perimeter modes. The official page uses the ID to distinguish
an existing period and displays provider clock values. Its creation wizard
reviews the provider's conditions before sending the new period. The source
does not establish an independent grant that HA can reuse to accept those
conditions. [Official main bundle](https://customers.verisure.es/3.9.0/static/js/main.92db4f09.js)
· [Official long-term screen](https://customers.verisure.es/3.9.0/static/js/2709.6394d6e8.chunk.js)

The respective SHA-256 values are
`08415ec41c6341df5a713a181153dadbf0cda380d3ba50e23f00a30722063b23` and
`9b812a7b6c20e0c3492f6f9238e6a1c7e5f60d573b36003074c6324a9b2dc0c3`.

## Synthetic source and surface acceptance

- One explicit private read requires an eligible installation, active visible
  service 505, enabled management, a current Verisure owner session and an
  active HA administrator. The scope binds the installation, panel,
  capabilities and session. The installation-device link and the panel use
  the same checks.
- HA queries only the schedule root, omits contacts, plan data and legal
  URLs from transport, and drops the period ID from the projection. A
  successful result shows dates and hours as civil values. Unrecognized
  modes remain unknown. An explicit empty result is distinct from malformed
  data, expired authority and provider errors.
- The catalog and device state expose no period data. An authenticated
  `no-store` response delivers it to the private panel. The panel retains
  the result in memory for up to five minutes and clears it on hide or
  scope loss. Authentication, verification and provider pauses do not
  trigger an automatic repeat.
- The compiled Spanish panel opened through the synthetic installation
  link without a provider request. A single explicit read displayed the
  synthetic period spanning the spring clock change with its original
  wall times. Hide, an empty reply and a verification challenge each
  removed the previously displayed period. The fake HTTP exchange
  confirmed exactly one request per explicit read.
- Tests check the exact requested GraphQL fields, role and service
  revocation, per-entry isolation, cancellation, provider pauses and
  transport session changes, redacted response fields, malformed dates
  and response lifetime.
- The pinned HA Core 2026.11.2 suite passed 5,477 cases. The new
  schedule scope and projection, query builder and client, HTTP and
  native link covered every executable line and branch. All 255
  frontend tests passed at complete coverage in the measured modules.
  The 267-file archive matched the staged runtime byte for byte.
  Isolated replacement and rollback restored the prior 188 runtime
  files and preserved the synthetic HA configuration.

## Household and write gates

The read has public-source and synthetic evidence. The household service
entitlement, live projection and elapsed-time comparison remain pending.
Schedule changes stay in the official app until consent, clock behavior
and the alarm effects of creating, editing and cancelling a period are
verified. Vacation contacts and calendar publication have separate consent
and scope requirements.
