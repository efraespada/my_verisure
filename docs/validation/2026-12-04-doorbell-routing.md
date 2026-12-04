# Verisure reader doorbell destinations

## Official observations

The public 3.9.0 device details component opens the doorbell form from a `VK`
reader's `config.flags.doorbellButton`. The form reuses `xSDeviceList` for
`VV` keypads and compares the returned `config.bindings[].action` values with
those keypad `zoneId` values. It reads `xSGetDoorbellConfig(numinst)`. The
query has no reader parameter and the form does not match the returned `id`
to the reader. Its initial main checkbox uses the inverse of `isActive`.
The save handler sends `trigger` for the selected reader with `devices` and
the form state to `xSEditDoorbellConfig`. The apparent use of `isActive`
and the absence of reader identity in the read require a live scoped readback
before offering edits. The `pinCode` reader flag uses another control.
[Official device details](https://customers.verisure.es/3.9.0/static/js/8906.0742652a.chunk.js) · [Verisure user manual, external keypad](https://www.verisure.es/sites/vs-es/files/flmngr/documentos/manuales_guias/Manualusuariodigital2026es.pdf#page=7)

The pinned device-details chunk SHA-256 is
`f5395938395319e8bafff645b6b29d5382681bccb7b8ed2da33c3e31b8f25faf`.
Verisure also documents a contact-triggered chime under installation settings.
[Official contact chime documentation](https://www.verisure.es/cliente/configuracion-sistema)

## Home Assistant scope

The current HA administrator and Verisure owner require management opt-in,
active visible service 508 and an enabled, active `VK` device with a Boolean
doorbell flag. Both Boolean values establish capability presence. The
installation snapshot supplies the eligible registered `VV` keypad identities.
The provider receives one explicit query for `res config { bindings { action } }`.
The result carries only matched opaque HA references, an unresolved count and
the HA receipt. The result distinguishes known empty from unreported bindings.
The private view binds authorization to the session, installation and relevant
registry before and after the provider request. It clears on expiry, hide,
navigation and revoked scope. Provider challenges surface the official-app
continuation and do not retry.

Native buttons on the installation and eligible reader point to the same
panel section. Navigation sends zero requests. The explicit read uses one
paced packet and the existing device inventory, omitting the official screen's
additional device-list lookup. Equivalent authenticated elapsed times remain
open with an eligible installation.

## Synthetic verification

The HA harness checked the exact packet, both native links, one known and one
unresolved destination, actor checks, competing reads, keypad changes, provider
session and service revocation, timeouts, pauses and verification challenges.
The new policy and two entry modules covered all 99 statements and 24 branches.
The complete HA Core 2026.11.2 run passed 5,783 Python tests. All 297 frontend
tests passed, with complete measured line, branch and function coverage.
The compiled Spanish panel started with zero requests at the linked section.
One read displayed only the matched keypad, the unresolved count and the HA
receipt. Hiding cleared the result. Three additional explicit reads showed
unreported, known empty and verification states. Revocation removed the
section at the same request count. The browser reported zero console errors.
Bundle SHA-256 `fa9bdec1d0b492b95013dbb21461cfeabbc7ec1e8ee53c298d7cd62dcb3848c5`.

All 296 members of the HA package matched the Git index. Core 2026.11.3
passed 39 selected doorbell and keypad sound HTTP tests. The isolated candidate
boot served its exact panel and required authentication on the read route.
The documented `d0a9d00` rollback served its exact panel with the route absent.

## Household acceptance

The documented FAST inventory supplies no positive identification of an
eligible `VK` reader with a doorbell flag or a `VV` keypad. Provider routing,
live timing, physical chime behavior, reader-trigger isolation and independent
edit readback remain acceptance gates. [Household inventory evidence](2026-12-02-connected-hardware-readiness.md)
