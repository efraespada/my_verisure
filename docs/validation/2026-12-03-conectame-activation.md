# Conéctame reminder activation

## Public official web source

The Verisure Web App 3.9.0 [routines card module](https://customers.verisure.es/3.9.0/static/js/1243.845e08be.chunk.js)
reads the active flag from the selected reminder and sends its opposite
through the reminder edit form's mutation. The [main bundle](https://customers.verisure.es/3.9.0/static/js/main.92db4f09.js)
maps `EDIT_REMINDER` to `EditReminder` and its GraphQL root
`xSUpdateProtectMe`. This operation takes a specific schedule ID and active
Boolean. It carries the existing condition, recurrence, validity, time, name
and weekday bitmap. After the mutation the app refetches routine data.
The routines card chunk SHA-256 is
`7d18123ea2282b3e54d95a89a79f15426ce2da9647f7f9f67335cb636be004f9`.

## Source candidate acceptance

- The new action `set_reminder_active` requires a positive Conéctame grant
  for an eligible FAST/FSW owner installation, an exact reminder reference and
  the reviewed definition digest. A fresh read must still show one complete
  ordinary reminder with accepted legal status. The reminder keeps its
  reviewed name, condition and all supported schedule fields.
- A changed target executes a preflight query, one update and one independent
  readback query. An already-achieved target makes one validating query.
  Stale or ambiguous targets stop before mutation. The verified response
  includes the observed Boolean and resulting definition digest. Another
  edit requires a current roster.
- The installation-device button links to the same administrator panel
  section. The user reviews the reminder, confirms activation or deactivation
  and submits once. Automation requires an explicit grant for this exact
  action and its own reviewed definition. Verification ends the attempt with
  an intervention result. A readback challenge after an accepted write
  preserves that acceptance marker.
- Synthetic cases cover both directions, no-op, persisted flags, loss of
  authority, stale or duplicate definitions, readback mismatch and no replay.
- From the native link target, the compiled Spanish panel showed an initially
  disabled synthetic reminder. Selecting confirmation caused no service
  call; submitting caused one update and displayed a verified enabled result.
  A fresh list enabled the reverse action, which showed a verified disabled
  result after one more update.

## Household status

The contract observation uses public official client source. Synthetic
fixtures verify request counts and behavior. Live service acceptance,
changed-value readback, verification behavior and equivalent HA/app timing
remain pending. Smart Routine toggles and editing a schedule's dates or
recurrence use their own acceptance gates.
