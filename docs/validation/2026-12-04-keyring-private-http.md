# Private Keyring and focused activity over Home Assistant HTTP

## Reproduced behavior

Home Assistant 2026.11.2 logs outgoing WebSocket messages when its WebSocket
HTTP logger runs at DEBUG. A local test issued one Keyring read against
`ae5b2da`. The invented alias appeared in both the authorized response and the
WebSocket debug log. The focused key activity response also carried an alias
and event details through that transport. The reproduction used synthetic
records and an in-process Home Assistant test installation.

## Corrected transport

- The panel requests each Keyring roster through authenticated HA HTTP, with
  `Cache-Control: no-store`. The read requires a current active administrator,
  HA session and Verisure installation grant. It checks HA admission again
  before registering child devices or returning their private roster.
- Focused activity uses a separate authenticated, uncacheable HTTP read. The
  route binds the selected entry, current observation scope and enabled child
  device. The bounded request body carries only the page position and opaque
  continuation. A provider challenge still requires intervention in Verisure.
- The retired internal WebSocket read commands return `unknown_command` before
  provider access. The remaining WebSocket commands open protected flows and
  return flow metadata. The alias forms still use HA's private REST flow API.
- The panel still issues one roster request per explicit read. Opening a native
  card remains local navigation. Device identities, provider field projection,
  existing management actions and the SMS mutation contracts keep their current
  semantics.

The synthetic acceptance exercises actual HA HTTP and WebSocket. It covers
private response delivery, absent WebSocket log data, missing and stale
authorization, malformed and mis-scoped requests, session revocation during
a read, native-card registration, focused paging and provider verification.
The frontend verifies the HTTP target, no-store request, cancellation, expiry
and discarded responses.

The pinned suite passed 6,359 Python and 356 Node tests. The supplemental
Keyring tests exercised malformed messages that still use the WebSocket flow
entry points. The project coverage gates verified complete executable line
and branch coverage for the private HTTP and Keyring adapters. A separate
Home Assistant Core 2026.11.3 run passed all 79 selected access tests.

In Chrome, the compiled panel showed the synthetic child cards, the first
and second activity pages, and removal of the activity section on close.
Closing made no further request. The fixture reported zero service commands
and Chrome reported zero console errors. The test server listened only on
loopback.

## Household and timing status

The household deployment and earlier SMS alias proof are recorded separately.
The household `1a59d42` roster appeared after approximately 1.1 seconds in Chrome.
That sample starts at the user action and ends at the visible list. A later
query of existing Proxyman captures for `customers.verisure.es` found twelve
requests and zero captured `xSKeys` inventory reads. Raw capture files were
discarded and only the counts were retained. This yields no matched provider
request duration or official UI sample. The authenticated timing comparison and
household validation of the HTTP transport remain open.
[Household Keyring validation](2026-12-04-keyring-household-ha.md)
