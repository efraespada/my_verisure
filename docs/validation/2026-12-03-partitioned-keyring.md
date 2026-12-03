# Partitioned Keyring inventory and activation evidence

## Official web client

Anonymous versioned Verisure web release 3.9.0 associates service 40 with keys
and reads a panel-specific `xSKeys` inventory. The partitioned-panel predicate
recognizes SDVECU, SDVECUW, SDVECUD, SDVECU-W, SDVECU-D and MODPRO.
[Main bundle](https://customers.verisure.es/3.9.0/static/js/main.92db4f09.js)
SHA256 `08415ec41c6341df5a713a181153dadbf0cda380d3ba50e23f00a30722063b23`.

The editor uses separate directional `activate` and `controlled` values. Value
0 preserves, 1 enables and 2 disables. The status request uses an activation
selector of 1 in both directions. An active partitioned key requires an
assigned user. Under `update_keys_rollout` the non-partitioned editor calls a
separate tracking operation after the key edit, even when the tracking delta
is zero. These observations identify the client contract. Direction-specific
authorization, SMS and legacy slot restoration need provider verification.
[Key editor bundle](https://customers.verisure.es/3.9.0/static/js/3809.48487030.chunk.js)
SHA256 `f2f67d0ae0f5db3cf72bbafde216231873a9bba11da075d2cdb3d4da76c5f600`.

## Synthetic transport and UI

Each explicit private inventory read makes one paced `xSKeys` request and
registers identifiable observations as children. The pinned HA registry and
WebSocket tests exercise an SDVECU owner with service 40, active and inactive
hardware records, two child IDs, denied direct alias entry and service
revocation. The native alias button and private panel use the shared legacy-only
alias admission. Management action observation is also checked with an exact
synthetic wire request for FAST and SDVECU.

Chrome ran the new frozen bundle with SHA256
`67853e15a6e9e5ffef7af676898d82cae8ddaee1f39ab87b9fa03e03965fdec4`.
Keyboard activation of the read control produced one synthetic read. The
partitioned card showed its verified fixture state and HA link. Switching to
the separate FAST fixture cleared the prior card, then showed the one eligible
alias control. Publishing a permission revocation removed the Keyring. Zero
console errors, mutation commands and synthetic SMS were observed. One initial
revocation wait expired before the UI reflected the update. A subsequent
observation verified the result. The temporary tab and server were closed.

Pinned Home Assistant Core and its official test harness 2026.11.2 under Python
3.14.6 passed 4,399 tests. The 60 gated modules cover all 7,140 executable
statements and 2,516 branches. Node passed 176 tests with complete line,
branch and function coverage in 15 measured modules. Mypy checked 455 files.
The frozen frontend, critical lint, architecture, documentation and distribution
checks passed.

## Household acceptance

The verified household panel is FAST. The compatible partitioned household
resource, provider activation permissions, safe restoration of a slot-only
credential and equivalent app/HA elapsed timings remain open. The acceptance
above used invented data. Household HA and Verisure were untouched.
[Earlier hardware readiness](2026-12-02-connected-hardware-readiness.md) ·
[Household protected alias](2026-12-02-protected-key-alias-ha.md)
