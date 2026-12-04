# Verisure SVK keypad sound levels

## Public official web evidence

The public web app offers Sound and Volume in System Settings and the device
details for `VV` keypads. Installation admission uses `DEVICESCONF` (508), a
`VV` device and the app's `svk_sound_and_volume_rollout` display flag. The
official `xSDeviceList` includes `zoneId` and supplies the selected keypad's
zone to `xSGetSVKConfig(numinst, zoneId)`. The result includes its zone and
serial, plus `beepsEntryExitFeedbackDb`, `soundsDb` and `voiceDb`.
[System settings](https://customers.verisure.es/3.9.0/static/js/355.18bbf5c7.chunk.js) · [Device settings](https://customers.verisure.es/3.9.0/static/js/8906.0742652a.chunk.js) · [Sound and volume](https://customers.verisure.es/3.9.0/static/js/4147.beaf520e.chunk.js) · [Official main](https://customers.verisure.es/3.9.0/static/js/main.92db4f09.js)

| Public asset | SHA-256 |
| --- | --- |
| `main.92db4f09.js` | `08415ec41c6341df5a713a181153dadbf0cda380d3ba50e23f00a30722063b23` |
| `355.18bbf5c7.chunk.js` | `af3e35e49d2f7f85ac39e1a04a9ffe7f4d4dbde14f47462d22ea6087fde7d394` |
| `8906.0742652a.chunk.js` | `f5395938395319e8bafff645b6b29d5382681bccb7b8ed2da33c3e31b8f25faf` |
| `4147.beaf520e.chunk.js` | `67ed8ed99aefd9e456266655038a8f7c260098f5a2d258dd4f5a281a358e76e1` |
| `9852.041345d3.chunk.js` | `20eb1e41ff3f65733bd0bd899bb288467b7432281b069c86dba8cf885120afed` |

Entry/exit feedback and general sounds use Low, Medium, High and Very High
with values 62, 70, 77 and 85 dB. Voice uses the same four labels with values
67, 75, 82 and 90 dB. These are configuration values. The contact-chime
screen uses `UpdateChime` and a separate device-list query. The reader's
doorbell editor uses `xSGetDoorbellConfig` and operates on reader-to-keypad
bindings, with its own interpretation of `isActive`.
[Contact chime source](https://customers.verisure.es/3.9.0/static/js/9852.041345d3.chunk.js) · [Official chime guide](https://www.verisure.es/cliente/configuracion-sistema)

## Scope and implementation

The private view uses the installed keypad's existing opaque reference. It
requires opt-in installation management, a current HA administrator, owner
scope, active visible service 508 and an enabled HA keypad. A request requires
a unique active `VV` target in the ordinary cached inventory. The adapter
checks the exact returned zone and any previously known serial. It projects
only the three configured settings and a local receipt time. Missing or
unrecognized values remain unknown. The provider identifiers stay out of the
private response and management catalog.

The native installation and keypad buttons navigate to the same panel view.
Opening the view is local. An explicit selection sends one
request for that target, avoiding the official screen's initial sequence of
requests for every keypad on the installation. The result expires after five
minutes or clears on hide, navigation and scope loss. A verification challenge
stops the request and directs the user to the official app. This delivery
covers configured sound readings.

## Synthetic verification

Home Assistant Core 2026.11.2 passed all 5,731 Python tests and the frontend
passed 291 Node tests. The keypad policy, native controls and private view
covered all 155 statements and 36 branches. Project and notification coverage
gates, documentation checks, critical lint and type checking passed.

The compiled Spanish panel opened at the second keypad's native-style link
with zero reads. One explicit request displayed 62 dB for entry/exit, 90 dB
for voice and an unknown general level, with the HA receipt time. The next
explicit request showed the official verification message. Revoking the
synthetic administrator removed the view at the same request count.

All 293 runtime files in the package matched the Git index. Isolated Core
2026.11.3 passed 22 selected installation and device tests and served both the
exact candidate and `d0a9d00` rollback bundles. The candidate sound route
required authentication and was absent after rollback. The candidate panel
bundle SHA-256 is `2d256fd26944569bd6e655087ae67bd1a6d911589dd58591e56e9acd276e5cd1`.

## Household acceptance

The candidate requires a live eligible `VV` keypad and the effective service
grant for a provider comparison. Household device admission, rollout, returned
levels and comparable read timing remain pending. A sound update requires
separate effect and confirmation evidence on eligible hardware.
