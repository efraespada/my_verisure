# FAST and FSW weekly program definition edits

## Public official web source

The 3.9.0 program editor selects `EditProgram`, initializes its name and
timing from the current row, and passes its existing activation and identifier
together with the edited values. The shared form has a separate confirmation
step. It allows historical start dates when editing, requires at least one
weekday, rejects a finite end on or before the start and accepts a local
`HH:MM` value. The serializer sends `DD-MM-YYYY` dates, omits the end date
for an indefinite program and serializes weekdays in Monday-to-Sunday order.
The program editor calls the scheduler configuration status hook when the
provider supplies a reference. [Official web bundle](https://customers.verisure.es/3.9.0/static/js/main.92db4f09.js)

The main asset SHA-256 is
`08415ec41c6341df5a713a181153dadbf0cda380d3ba50e23f00a30722063b23`.

## Synthetic source and surface acceptance

- `edit_program` takes the name, start date, end date or explicit null,
  local minute and weekday mask of one reviewed weekly partial or perimeter
  program. It uses the same service 60, owner, administrator, consent and
  eligibility policy as activation. The operation retains the provider action,
  activation, recurrence and pre-alert. The owner can change only the name or
  only the timing by retaining the other fields in that same review.
- The candidate binds the edit to a unique, current definition and checks
  that definition again before sending any mutation. It verifies all changed
  and preserved fields in a post-write roster. A provider minute with zero
  seconds matches the entered minute. A changed definition uses one
  preflight, one update and one confirming read, plus status polling only
  when indicated. A same-value save uses one read and retains the current
  digest. The official editor submits its edited values and handles the
  provider acknowledgement through the scheduler status hook.
- The program editor opens under Panel routines from either the panel or the
  installation-device link. The compiled Spanish panel showed a prefilled
  finite schedule. The fixture changed its name, dates, time and weekdays,
  verified indefinite validity with the program still active, restored the
  original definition and verified a same-value save. The total-arm row
  remained read-only. Missing confirmation dispatched no request.
- Synthetic tests cover valid and invalid calendars, minute normalization,
  definition conflicts, consent, confirmation mismatch, expiry, concurrent
  requests and recovery. Automation requires an edit-specific grant. A
  challenge requires intervention. A challenged confirming read retains the
  previous acknowledgement and never repeats the mutation.
- The pinned HA Core 2026.11.2 suite passed 5,370 cases. The legacy program
  policy, management query builder and client, routine state and native
  controls covered every executable line and branch. All 247 frontend tests
  passed at complete coverage in the measured modules. The 262-file candidate
  archive matched the staged runtime byte for byte. An isolated replacement and
  rollback restored all 188 previous runtime files and preserved the synthetic
  HA configuration.

## Household status

The transport and surfaces have public-source and synthetic evidence. The
window between preflight and write has no verified atomic provider precondition.
Effective time zone and DST rules, an authorized live edit and restoration,
elapsed-time comparison, and household adoption remain open. The editor sends
the owner's wall-clock values without calculating the next execution or
converting them to an HA time zone.
