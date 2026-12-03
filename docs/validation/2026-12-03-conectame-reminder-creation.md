# Conéctame reminder creation

## Public official web source

The Verisure Web App 3.9.0 legacy form asks for confirmation before submitting
`AddReminder`. Its GraphQL operation `xSAddProtectMe` uses the ordinary reminder
condition, name, local minute, first and optional last dates, and a Monday-first
weekday mask. The mutation fixes weekly repetition and disables the pre-alert.
It returns `res` and `msg`. The request does not select an activation state or
the new reminder's identity. The total and partial conditions are offered for
legacy reminders. Perimeter depends on service 33. The creation form requires
the first date to fall on a chosen weekday and to be today or later. These
checks use civil dates. HA uses its configured zone for the date boundary.
The public asset SHA-256 is
`08415ec41c6341df5a713a181153dadbf0cda380d3ba50e23f00a30722063b23`.
[Official web bundle](https://customers.verisure.es/3.9.0/static/js/main.92db4f09.js)

## Source candidate acceptance

- An eligible FAST/FSW owner with service 62 and accepted consent can review a
  complete roster, including an explicit empty list. The roster digest binds
  the installation and known identities. Duplicate or missing identities do
  not authorize creation. The bounded roster leaves room for the new row.
- The service requires the current local five-minute observation and rechecks
  the roster and consent before writing. A changed membership, expired
  observation or lost service scope ends the operation. Previous row edits do
  not change the membership proof used for adding a separate record.
- One fresh read must show exactly one added identity and retain previous
  identities. The new row must match the complete requested definition and
  ordinary flags, and report a Boolean activation state. The verified response
  contains an installation-scoped reference and definition digest. A verified
  creation uses one preflight, one create request and one readback.
- An ambiguous write requires a roster read before another attempt. The service
  never automatically repeats a creation. Concurrent external writes cannot
  be made atomic by the provider operation. Challenge handling keeps a known
  acceptance marker if the challenge arrived during readback. Automations use
  a separate opt-in and stop at intervention.
- The installation-device link and panel use one conditional, explicitly
  confirmed editor. In both surfaces the selected mode is a reminder condition.
- The compiled Spanish panel opened from a synthetic installation-device link.
  An unconfirmed form and a start date outside the chosen weekdays both issued
  zero write requests. After correction, one creation request showed the verified
  definition and its disabled state. A fresh roster showed the new reminder.

## Household status

Initial activation in the household, live write acknowledgement, verification
behavior, household installation and equivalent elapsed-time measurements remain open.
The provider's execution zone and DST policy remain unverified.
