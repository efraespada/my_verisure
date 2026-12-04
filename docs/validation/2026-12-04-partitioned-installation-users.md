# Private users and permissions on partitioned panels

## Official contract

Verisure's Spanish web client 3.9.0 uses `mkUsers` over `xSUsers(numinst, panel)`.
The retained main bundle confirms that `alias`, `role`, `appAccess`,
`hasPin` and `armModesPermissions` are returned separately. Mode permissions
use a partition ID, a mode ID and independent `enterState` and `leaveState`
flags. The client treats entry as arming and leaving as disarming. The direct
roster has no names for the partitions or modes. PIN presence is a Boolean
observation. [Official web bundle](https://customers.verisure.es/3.9.0/static/js/main.92db4f09.js)

The retained bundle matches SHA-256
`08415ec41c6341df5a713a181153dadbf0cda380d3ba50e23f00a30722063b23`.
The separate user PIN and duress contracts and legacy secondary account
membership evidence retain their own acceptance gates.
[User PIN contracts](2026-12-03-user-pin-contracts.md)
· [Secondary accounts](2026-12-03-legacy-installation-users.md)

## Home Assistant behavior

The installation-device button links to the same administrator view as the
My Verisure panel. Opening it makes zero provider requests. The explicit
read checks enabled management, an enabled installation device, the
supported partitioned panel, Verisure owner access and the active HA
administrator and refresh token. Scope is validated before and after the
provider admission queue and before publication.

The private HTTP view issues one bounded `xSUsers` request for the five
presentation fields. The HA catalog carries only an opaque scope. The roster
lives in the panel for at most five minutes and clears on hide, navigation
or revoked access. The query and the projection exclude login, email, phone,
user identity, key assignments and PIN values.

The view keeps provider row order and duplicate display aliases. True,
false, unknown and explicitly empty retain separate representations. Missing
or ambiguous identifiers make the affected permission group unknown. Fresh
partition and mode names already present in the panel times observation are
reused only for exact, unambiguous ID matches. Otherwise the view displays
the reported IDs. Opening or reading the roster never fetches names separately.

Provider verification and pauses end the read without repetition. The
standard automation action and the existing secondary account and PIN
surfaces retain their separate behavior.

## Verification

The synthetic HA tests cover the native link and exact query, missing and
empty results, explicit false values, duplicate permissions, unknown role and
PIN information, access denial, multiple requests, queue revalidation,
revocation and provider errors. Frontend tests validate the private response
and known, expired, missing and ambiguous labels. No private provider fields
are used as labels or issued in a notification.

The compiled Spanish panel in Chrome at 390 × 844 opened on the native anchor
without sending a request. One explicit read displayed the alias as literal
text, reused a locally known name, and distinguished granted, denied and
unknown permissions. The same browser check hid the roster, displayed a
reported empty list, handled verification and removed the section upon
permission loss. It found no page errors or horizontal overflow. Core
2026.11.3 passed 605 focused cases across management, both user surfaces and
panel compatibility.

## Household gate

The recorded household FAST roster supplies no partitioned Verisure target.
The new view has official source and synthetic HA evidence. Authenticated
roster contents, firmware behavior and matched app/HA timing still need an
eligible Verisure installation. No household request, access change or SMS
was used for this slice. [Household hardware readiness](2026-12-02-connected-hardware-readiness.md)
