# Protected physical key activation transport

## Official-client evidence

Public versioned web release 3.9.0 lists inactive records under service 40 and
opens the same editor from the activation button. The list passes the original
record to the editor. It does not establish that a row with null serial and CU
identifiers will retain a physical binding after deactivation. The editor uses
`activate=1` to enable and `activate=2` to disable. The referenced status request
always selects `activate=1`. The partitioned editor requires a selected user
when the desired state is active. The non-partitioned editor can make a separate
tracking request based on the `update_keys_rollout` remote configuration. The
bundled default is false. Installation-specific overrides can change it.
[List](https://customers.verisure.es/3.9.0/static/js/7139.d23812a7.chunk.js) ·
[Editor](https://customers.verisure.es/3.9.0/static/js/3809.48487030.chunk.js) ·
[Main bundle](https://customers.verisure.es/3.9.0/static/js/main.92db4f09.js)

An isolated comparison of the public expressions used 144 combinations of panel,
prior and requested state, assignment and rollout. Only the exact boolean delta
expression ran. The comparison also shows that the web display coerces some
non-boolean states to inactive. The integration admits only observed booleans
and supported, entitled panel contexts. No remote configuration endpoint or
installation was queried for this comparison.

## Synthetic transport

The private client prepares one direction with a full slot, CU identifier and
serial binding. It requires the hardware and all three address fields to be
unique in the current inventory, complete preservation fields and an explicit
clear lost-key state. Opaque references remain the same across alias and state
changes. A slot-only inventory result retains its read-only meaning. A
partitioned activation requires an existing assignment. Activation itself does
not assign or replace a user.

Review takes one paced `xSKeys` read. Immediately before a permitted mutation,
the client reads once more and compares the complete reviewed state. The write
changes only activation and carries the current alias, assignment and other
settings. Status polling, when required, is bounded to 12 requests under the
65-second provider operation limit. Independent readback requires the same
hardware and the requested state with unchanged preserved settings. Retries
after a timeout are new reviews. A used request never replays automatically.

An ordinary SMS challenge binds to the original five-minute installation,
session, target and direction. The client requests an SMS only after explicit
selection of a masked phone. Acknowledgement precedes the one allowed proof
submission. Confirmation rechecks current settings. The private code header
goes only to the exact mutation replay. Malformed or out-of-scope challenges
send no SMS. Scope revocation and send failure discard the issued proof.

With legacy tracking enabled, a confirmed activation read precedes the
slot-addressed follow-up. Another read verifies preserved settings. The result
keeps primary confirmation, tracking acknowledgement and final preservation
separate. If tracking or final readback is uncertain, the earlier evidence is
retained and the client never repeats the primary mutation. This path costs
one initial review, one preflight and one confirmation read without tracking.
An admitted tracking step adds its request and one fresh confirmation read.

Pinned Home Assistant Core and its official test harness 2026.11.2 under Python
3.14.6 passed 4,493 tests, including 94 new activation cases. The 62 gated
modules cover 7,417 executable statements and 2,574 branches in full. The new
policy, provider adapter, access key projection and shared management transport
are gated. Mypy checked 458 files. All 176 Node tests, the frozen frontend,
critical lint, architecture and documentation checks passed.
The first hosted CI run caught an uptime assumption in the expiry fixture.
The test now creates a valid lease on an injected monotonic clock and checks
the exact expiry boundary independently of host uptime.

## Release boundary

This checkpoint provides the private authenticated transport and policy for a
future admitted HA dialogue. Keyring controls still show activation as a read.
HA form admission and both surface routes, service and rollout validation,
separate verification after a tracking challenge, eligible household hardware,
slot-only restoration and equivalent app/HA elapsed timing remain open. The
household FAST keys previously read with null CU and serial fields remain outside
this activation transport. Household HA and Verisure were untouched.
[Household FAST roster](2026-12-01-installation-management-ha.md#diagnóstico-del-renombrado-en-fast)
