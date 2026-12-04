# Separate SMS verification for legacy key activation tracking

## Official web evidence

The versioned Verisure key editor declares the primary `xSUpdateKey` and
secondary `xSUpdateKeyTrackingStatus` mutations. With the effective legacy
`update_keys_rollout` selector enabled, its post-activation path addresses the
same slot and carries the control delta and channel values. The public asset
is version 3.9.0, 8,638 bytes, with SHA-256
`f2f67d0ae0f5db3cf72bbafde216231873a9bba11da075d2cdb3d4da76c5f600`.
The bundled selector does not establish the effective value of an authenticated
FAST or FSW installation.
[Official editor](https://customers.verisure.es/3.9.0/static/js/3809.48487030.chunk.js)
· [Rollout and tracking source evidence](2026-12-03-protected-key-tracking.md)

The earlier household capture recorded a secondary tracking mutation after a
native alias change. It does not show a challenged secondary mutation or a
reversible activation on a slot-only key.
[Household capture](2026-12-01-installation-management-ha.md#guardado-manual-de-una-llave-con-verificación-sms)

## Implemented and verified with invented data

- The activation request owns a single current proof, scoped to the primary
  mutation or the tracking phase. The code only reaches that mutation. Old
  proofs cannot be used after the request receives a new challenge.
- A challenged follow-up releases the operation lock for the human decision.
  HA requires another explicitly selected masked phone and acknowledged send.
  Each phase has a separate empty password field. The review and proof keep
  their original five-minute bound.
- Before sending the follow-up with proof, the paced adapter reads the roster
  again. It requires the same hardware, the requested activation and unchanged
  preserved settings. The slot-addressed replay uses the same packet as the
  challenge. Another read verifies the final result. Activation is sent once
  per accepted change, following at most one explicitly verified retry if
  its initial request returned an SMS challenge.
- An unconfirmed follow-up keeps the earlier confirmation of activation
  distinct from the final outcome. A failed send, changed hardware, expired
  lease or revoked rollout cannot trigger an activation retry.

The HA harness exercised the actual registry, authenticated WebSocket, private
REST and paced transport using an invented FAST roster with full hardware
identity and an injected effective rollout. It exercised the unobserved
rollout, both SMS phases, changed scope and changed target. The remaining
partitioned activate/deactivate routes ran under the same test suite.

The compiled Chrome preview followed a synthetic device link and deactivated
one synthetic key. The number of password fields was 0 before review, 0 at the
first phone, 1 after the first acknowledged send, 0 at the second phone,
1 after the second acknowledged send, and 0 after confirmation. The second
field was empty. Two synthetic SMS, zero ordinary service calls and zero
console errors were observed. Bundle SHA-256
`9330e1e3422ec6747074b812df78d76d2dae109ba7bb409ba56a93e8a79e950d`.

The final pinned HA Core 2026.11.2 run passed 4,818 Python tests. The
activation policy, transport and form covered all 511 executable statements
and 106 branches. The 74 critical modules covered 9,376 statements and 3,064
branches in full. All 208 Node tests, the frozen bundle, dependency,
architecture, documentation, critical lint and mypy checks passed. The
248-member runtime package matched the staged source bytes.

## Household acceptance

Production legacy admission still requires a positively resolved tracking
route and a recoverable hardware identity across both directions. The last
household FAST roster returned null CU and serial fields. The synthetic grant
does not authorize activation of those slots. No household installation,
physical access change, SMS or deployment was used in this checkpoint.
Equivalent app and HA timings remain open.

The versioned web Keyring requests `keysList.ident` in addition to the slot,
CU and serial fields. The first attempt required sign-in. The native app
returned no accessible window and the authorized-domain Proxyman export
provided no inventory for analysis.
[Official Keyring source](https://customers.verisure.es/3.9.0/static/js/7139.d23812a7.chunk.js)

After the owner signed in, the official web journey **More → Settings and
maintenance → Smartkeys and remotes** returned one successful `xSKeys` read
from the authorized provider origin. Keyring payload inspection was limited to
this response. The inspection retains only aggregate field presence and
distinct-value counts.

| Field | Observation across six slots |
|---|---|
| Activation | Two marked active and four marked inactive |
| `ident`, `lixCu`, `serialNumber` | Each absent as a usable value on all six slots |
| `lix` | Six present and distinct values |
| `workOrder` | Present on all six slots with the same value |

The distinct `lix` values identify slots. Activation admission remains closed
for this roster because the read supplies no physical binding across both
directions. The effective follow-up rollout and comparable provider and HA
timings remain pending. The authenticated run sent no key changes or SMS and
made no HA configuration or deployment changes. No raw response was retained.
