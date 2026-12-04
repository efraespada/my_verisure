# Confirming a physical device alias in the Verisure inventory

## Public official contract

The Spanish web client 3.9.0 separates the camera naming paths. Its
photo-detector, VC4, Verisure and installation Arlo settings send
`xSUpdateDevice` with the installation, panel, device code, family and new
name. It checks completion through the returned `xSUpdateDeviceStatus`
reference. The list treats photo detectors as available for the settings
card and still checks their configuration flag. The published client uses
separate availability and account paths for connected cameras.
[Official camera list](https://customers.verisure.es/3.9.0/static/js/3794.890d9d61.chunk.js)
· [Official settings screen](https://customers.verisure.es/3.9.0/static/js/1157.95d141b9.chunk.js)

Samsung uses `xSUpdateCameraAlias` with a serial, old alias and new alias.
After acceptance, the official client also calls its native camera-name
bridge. HA requires independent evidence for the native confirmation,
availability and account boundaries before exposing that operation.
[Official operations and camera families](https://customers.verisure.es/3.9.0/static/js/main.92db4f09.js)

The three public assets match SHA-256
`4a14f82c03de3684f5b79c9bb0cf2385088265a2078f2c64f61e13115fa63522`,
`03fe94680bd9ba5d33d7be474c63153f9985c013463608a2bda03a5fd18c7cfe`
and `08415ec41c6341df5a713a181153dadbf0cda380d3ba50e23f00a30722063b23`,
respectively.

## HA contract

The existing FAST/FSW physical-device rename uses a bounded
`xSDeviceList` projection before dispatch and after successful status.
Both reads use the authorized installation and panel. The requested code
and the registered service, family and physical identity must resolve to
one row. If the requested name already matches, the change ends after
the first read. A conflict with the last observed Verisure name stops
the write. An older local snapshot without a name uses the verified
preflight row. The edit retains the existing legacy name limits.

A changed name uses one mutation and status calls scoped to its exact
reference. A fresh exact match confirms the result and updates the shared
inventory observation. Missing identity, duplicate code, wrong name and
interrupted confirmation leave the edit unconfirmed. Challenges after
provider admission report that phase so an automated caller can stop for
intervention and check the current name before another attempt. The
normal inventory poll supplies reconciliation. Provider status plus
readback does not establish an atomic provider version check.

The same action serves the My Verisure device editor, the native device
alias entity and previously opted-in automations. Local HA names, entity
IDs and areas are preserved. Sanitized failures and provider debug
redaction keep roster identifiers and unrelated aliases out of the result.
Neither camera snapshots nor media sessions are involved.

## Synthetic validation

The shared HA action changed an invented registered photo detector's name.
The native text entity restored it and read the confirmed name from the same
inventory observation. When the test provider returned successful status
with the old name, both the shared inventory and physical device identity
were preserved. Each changed-value execution made one preflight, one
mutation, one status read and one readback in that fixture.

The compiled Spanish panel showed **Guardado y verificado** and
**Origen: Inventario** after a synthetic verified response. A subsequent
unconfirmed response preserved the prior title and confirmation time.
The pinned Core 2026.11.2 suite passed 6,152 cases and Core 2026.11.3 passed
41 selected cases. The new alias application policy, management transport
and shared device observation passed complete measured line and branch
coverage. All 327 Node tests passed with complete measured line, branch
and function coverage. Isolated Core 2026.11.3 loaded the exact 322-file
candidate and the household rollback without setup errors.

## Household status

The household panel asset still matches `d0a9d00`. Household deployment,
confirmation on an eligible real registered photo
detector and app/HA elapsed time remain pending. The household Reolink
cameras belong to other integrations. The established reversible FAST
key alias test covers a separate operation.
