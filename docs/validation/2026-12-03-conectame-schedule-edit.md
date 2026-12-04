# Conéctame reminder schedule edits

## Public official web source

The Verisure Web App 3.9.0 edit form preloads schedule validity independently
from activation. It sends `DD-MM-YYYY` calendar dates, a local `HH:MM` clock
and a seven-digit weekday mask in Monday-to-Sunday order through
`xSUpdateProtectMe`. It omits `endDate` for indefinite validity. The form
requires at least one weekday and a finite end later than the start. Its
additional check on the start weekday and past start date applies to creation.
The main asset SHA-256 is
`08415ec41c6341df5a713a181153dadbf0cda380d3ba50e23f00a30722063b23`.
[Official web bundle](https://customers.verisure.es/3.9.0/static/js/main.92db4f09.js)

## Source candidate acceptance

- `set_reminder_schedule` requires an authorized FAST/FSW owner, service 62,
  accepted legal status and the reviewed digest of one ordinary reminder. It
  preserves name, activation, condition, repeat and pre-alert eligibility.
- The action takes ISO calendar dates and an explicit end date or `null`.
  It validates the wall-clock minute and weekday mask. The wire update uses
  the official date and clock formats. The adapter verifies the full resulting
  definition, allowing equivalent minute readback with zero seconds.
- A changed target uses one preflight read, one update and one confirming read.
  A no-op needs only the preflight. A stale digest or lost eligibility stops an
  update. A mismatch or challenge stops the attempt and never repeats the
  mutation. A challenged readback after an accepted update retains that marker.
- Access through the installation-device link and the panel uses the same
  confirmed source observation and editor. Automation requires a schedule-only
  opt-in. The tests exercise request shapes, finite and indefinite validity,
  stale and unmatched definitions, distinct scope, expiry and intervention.
- The compiled Spanish panel opened from a synthetic installation-device link.
  Submitting without confirmation issued no change. Confirming the edited date,
  minute and weekday selection sent one service request. The verified receipt
  displayed the date, time, indefinite validity and weekdays. A fresh explicit
  read preserved the reminder's disabled state and partial-mode condition.

## Household status

Household application, live protected behavior and elapsed-time comparison
remain open. The provider's effective time zone and DST rules are unverified.
