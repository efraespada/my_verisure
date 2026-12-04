# Legacy alarm secondary accounts in Home Assistant

## Official web evidence

Verisure documents separate principal and secondary app users and presents
alarm user management under the installation menu. The public 3.9.0 web
router selects the legacy `/users` component for FAST/FSW, with a different
component for partitioned panels. The legacy component calls main module
40858's `mkSecondUsers` document with the selected `numinst`. It mounts that
query only when the current selected installation role is `OWNER`, checked by
main module 47378. The current credential is shown separately. The secondary
collection omits the current login. The personal-service `/manage-users`
component reads service licences and invitations through its own workspace.
[Official alarm help](https://www.verisure.es/cliente/datos?panel=fast) · [Legacy route](https://customers.verisure.es/3.9.0/static/js/1382.b42a4b64.chunk.js) · [Personal-service route](https://customers.verisure.es/3.9.0/static/js/1780.844b2964.chunk.js)

The legacy source is 4,492 bytes, SHA-256
`6e2057d86ea05de744bbad5ca0ca6c55e78246b1c0178330a2aa156442e570e5`.
The separate personal-service list is 5,670 bytes, SHA-256
`7d6601ed1f4ce86ce38b2e4c0c72689be33305ec3935781452be47ecee10ec93`.
The main web source remains pinned at SHA-256
`08415ec41c6341df5a713a181153dadbf0cda380d3ba50e23f00a30722063b23`.
[Official main](https://customers.verisure.es/3.9.0/static/js/main.92db4f09.js)

## HA scope and data

The authenticated explicit read uses one paced `xSSecondUsers` packet with
`res`, `users.login` and `users.installations.numinst`. The adapter requires
visible proof of selected-installation membership, excludes the current login
and reports the number of unclassifiable rows. Known nonmembers are filtered.
Repeated identical labels are deduplicated in provider order. Contact fields,
roles, physical access credentials, mutation inputs and permissions stay out of
the response. The actual login label can itself be personal information.

An active HA administrator with an enabled installation device and current
Verisure owner scope may request the roster. The same guard runs before the
paced packet and before returning it, under the shared installation lock.
The catalogue holds an opaque local scope only. The first native button press
creates an installation-specific link and does not issue the query. The
roster travels through authenticated HTTP with `Cache-Control: no-store`, so
Home Assistant's WebSocket debug output does not carry the account labels.
The panel clears the roster on close, navigation, scope loss or five-minute
expiry. A verification challenge stops the read and shows an explicit
official-app continuation. The HA operation is read-only and scoped to the
alarm installation.

## Synthetic verification

The pinned HA Core 2026.11.2 harness exercised the actual native entity and
authenticated HTTP response. It covered the exact packet, non-administrator
denial, invalid scope, wrong installation, cross-installation membership,
unknown and empty collections, user and provider-session revocation,
concurrency, timeout and verification intervention. The DEBUG-level test log
and local management catalog omitted the synthetic roster. The earlier remote
inspection PDF transport passed its existing native and authenticated HTTP
tests against the shared admission code.

The bundled panel opened at the native-style link with zero private requests.
One click showed the synthetic label containing literal angle brackets and an
omitted-membership count of one. Hiding cleared the labels at the same request
count. A second explicit read restored the view. Revoking the synthetic grant
removed the control and labels with the request count still at two. The
browser recorded zero console errors. Bundle SHA-256
`f9ccabc105752897967e8a73091c80faf1191c41bc7c98ad1d6eff9d1cfaa719`.

The complete pinned run passed 4,910 Python and 219 Node tests. All 82
critical modules cover 9,822 executable statements and 3,160 branches.
Frontend line, branch and function coverage is complete for the measured
modules.

## Household acceptance

The December 3 authenticated FAST browser check completed the official
sign-in challenge and opened `/owa-static/users`. The visible page contained
two account cards total, one secondary-account removal control and the add
control. The official component renders the secondary accounts and the add
control inside its selected-installation owner branch. This provides positive
UI evidence for one visible secondary account and the principal account. No
account labels, contacts, credentials, codes or screenshots were retained.

A single later reload served the same official route. The network inspection
ended before the specific GraphQL payload or its timing could be verified.
Provider membership values, delegated role variants, matched app/HA timings
and household deployment remain open. The browser check was limited to
authentication and read-only navigation.

## Official account-change paths

The public FAST `/users/add-user` component selects one of two transports
through `fast_create_or_link_user_rollout`. On the fallback, the form calls
`xSAddSecondUser` with `ADD` for a new account or `LINK` for an existing
account. The modern branch calls `xSCreateOrLinkUser`, which includes role and
the operation for each selected installation. Both display only eligible
installations and omit memberships already linked in the selection. The
legacy form derives alarm administration, restricted alarm use or billing
access from its settings. In the modern builder those map to `ADMIN`,
`RESTRICTED` and `MINIMUM` respectively. The form controls and server effects
need independent acceptance for each role and operation.
[FAST add/link component](https://customers.verisure.es/3.9.0/static/js/7677.3e960364.chunk.js) · [Official main](https://customers.verisure.es/3.9.0/static/js/main.92db4f09.js)

The modern mutation returns `res` and an optional `multiprocessId`. When a
reference exists the app polls `xSCreateOrLinkUserStatus` for per-installation
processes. Its poll policy treats 200 and 201 as successful and 202 as
pending. Mixed results can complete with a partial outcome in the official
client. HA must reconcile the selected installation's process and read the
roster after an acknowledgement, timeout or lost session. The source also
routes the mutation through a generic security challenge hook. It supplies no
household evidence of the effective rollout, challenge method or the
installation's actual mutation permissions.

The legacy roster's remove control addresses `xSDeleteSecondUser` with the
selected installation and target login. Its observed cache update concerns
that installation's list. Membership removal and account-wide deletion need
separate effect and recovery evidence before any HA control is exposed. The
anonymous add/link component is 9,917 bytes, SHA-256
`b1dc22aa90e764e9f59f06a3690df57ced840c5fd4bea749ce88471ab321add5`.
