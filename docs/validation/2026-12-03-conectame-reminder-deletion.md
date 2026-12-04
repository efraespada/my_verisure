# Conéctame reminder deletion

## Public official web source

The Verisure Web App 3.9.0 reminder form opens a confirmation before calling
`DelReminder`. The `xSDeleteProtectMe` operation sends the selected installation
and schedule identity and returns `res` and `msg`. The legacy `ProtectMe`
roster supplies the schedule fields and the `onFly`, `cancel`, `postpone` and
`postponeTime` values used for a complete deletion review. The public asset
SHA-256 is `08415ec41c6341df5a713a181153dadbf0cda380d3ba50e23f00a30722063b23`.
[Official web bundle](https://customers.verisure.es/3.9.0/static/js/main.92db4f09.js)

## Source candidate acceptance

- An eligible FAST/FSW owner with service 62 and accepted consent can review a
  reminder in a fresh, uniquely identified roster. HA binds its definition,
  activation and explicit override values to an installation-scoped deletion
  digest. The form supports reported overrides when the entire definition is
  available for review. Incomplete or ambiguous targets lack a deletion offer.
- The service checks the local review, reads the current roster, verifies the
  selected definition again, and sends one deletion with the verified identity.
  It confirms the result only when a later consented roster shows the selected
  identity absent and all other prior identities present. An unrelated addition
  does not prevent this confirmation. An unrelated disappearance or unverified
  earlier acknowledgement requires a fresh read before another attempt.
- The panel and installation-device link share the target, consent and
  confirmation form. A verification challenge stops the attempt. A challenged
  readback retains a known acceptance marker. Automated deletion requires the
  exact opt-in and a current reviewed target. Neither surface replays a write.
- The official deletion has no observed compare-and-delete argument. A remote
  change between the preflight read and the deletion remains possible.
- The compiled Spanish panel opened from a synthetic installation-device link
  and showed the selected reminder's postponement. Submitting without explicit
  confirmation issued zero writes. Confirming issued one deletion and showed a
  named verified receipt. A fresh roster showed the other reminder still present.

## Household status

The deletion has not been exercised on a household reminder. Deployment, live
protected behavior and equivalent elapsed-time measurements remain open.
