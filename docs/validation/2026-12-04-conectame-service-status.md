# Conéctame installation service status

## Public official web evidence

Verisure presents Conéctame as a location-dependent reminder. Its setup asks
the user to choose a location and notification time windows. The public web
client separately reads the installation service and mobile participation.
`UNPROTECT` is service 82. The official query declares `numinst: String!` and
`uuid: String`. The view takes the UUID from the native bridge when present
and calls the query without a device prerequisite. The provider distinguishes
`status` from `deviceStatus`, `smartDisarm`, legal consent, geofence data,
schedules and participating devices. Its three state values are `ENABLED`,
`PENDING` and `DISABLED`. [Official setup guide](https://www.verisure.es/cliente/configuracion-sistema) · [Conéctame view](https://customers.verisure.es/3.9.0/static/js/3322.4337abcc.chunk.js) · [Configuration editor](https://customers.verisure.es/3.9.0/static/js/6696.d8a0aac5.chunk.js) · [Official main](https://customers.verisure.es/3.9.0/static/js/main.92db4f09.js)

| Public asset | SHA-256 |
| --- | --- |
| `main.92db4f09.js` | `08415ec41c6341df5a713a181153dadbf0cda380d3ba50e23f00a30722063b23` |
| `3322.4337abcc.chunk.js` | `661b2f591086ee204b0204d1eacb85331247ab5d35c9034a7c5bb9b9823a8e76` |
| `6696.d8a0aac5.chunk.js` | `5f1c19416d01824ce31b2b951c46f59f6cb7b86d4fc73b3350806130800e91c1` |

## Scope and implementation

The administrator explicitly selects **Read Conéctame status** in the panel.
The native installation button links to that same view before any provider
interaction. The owner-scoped adapter sends one `xSGetUnprotectedHomeConf`
request for the selected installation with the sole selection `status`.
Unknown, missing or unmapped status stays unknown. The private response
includes the normalized status and the local HA receipt time. The result
expires after five minutes. The catalog contains the opaque scope only.

The service-status view concerns the installation. Phone participation,
location permission, legal acceptance, location data and schedule details
remain in the official flow. Home Assistant performs no activation, geofence
configuration, location request, permission change or native bridge call.
Verisure continues to handle the separate mobile consent. A provider challenge
returns an official-app continuation without requesting SMS or retrying.

## Synthetic verification

Home Assistant Core 2026.11.2 passed all 5,709 Python tests and the frontend
passed 283 Node tests. The new status policy, native button and private view
covered all 60 executable statements and four branches. The frontend module
covered all measured lines, branches and functions. Project and notification
coverage gates, critical lint and type checking passed.

The compiled Spanish panel opened at the native-style link with zero status
requests. One explicit read showed the synthetic pending status and HA
receipt time. Hiding cleared the result with the request count still at one.
A second direct read simulated a provider challenge and showed the official
app continuation. Revoking the synthetic administrator removed the view
without another provider request.

All 290 runtime files in the package matched the Git index. Isolated HA Core
served the exact candidate and `d0a9d00` rollback bundles. The new status route
returned 401 without authentication on the candidate and 404 after restoring
the documented household rollback. The candidate panel bundle SHA-256 is
`3d273844e5603a9e78ec17c5a51a1fc06fed763789067bfcb83b0df295cbd8b5`.

## Household acceptance

The FAST installation's effective service-82 grant and the authenticated
result of the no-UUID query remain to be verified. An eligible live comparison
needs one explicit read on each surface with measured elapsed times. No phone
enrolment, location grant or service change is required for that comparison.
