# Protected key tracking and channel settings

## Official-client evidence

The public Verisure web editor 3.9.0 renders the tracking switch for an active
key on non-partitioned panels. Its email and push switches require an active,
tracked key. The initial editor state replaces missing channel values with
false. That display behavior cannot establish the saved provider value.

A tracking-only `xSUpdateKey` preserves activation using a zero selector. The
`controlled` selector is `0` for no change, `1` for enabling and `2` for disabling.
Email and push travel as the requested booleans. When the initial edit returns a
reference, `xSKeyupdStatus` uses its fixed `activate=1` selector with the original
hardware fields. Upon completion, the non-partitioned client can send
`xSUpdateKeyTrackingStatus`, addressing the slot and sending the same requested
channel settings and original tracking delta. Its decision comes from the
`update_keys_rollout` value. The public bundle establishes which value is used.
Installation-specific rollout evidence is still required for HA admission.
[Key editor](https://customers.verisure.es/3.9.0/static/js/3809.48487030.chunk.js)
· [Main client](https://customers.verisure.es/3.9.0/static/js/main.92db4f09.js)

A synthetic truth-table comparison checked all 128 original/requested Boolean
combinations across both panel families. All 44 admitted input packets matched
the public delta and channel expressions. The other 84 choices were unchanged
or unavailable in the reviewed operation.

## Synthetic transport evidence

The private adapter reviews one active, unambiguously identified key with
`lostKey=false`. A legacy record can use a unique active slot
with an intact work-order and alias binding when both hardware fields are
explicitly null. Partitioned notification edits require an already tracked key,
full hardware identity and observed user assignment. An unknown tracking, email
or push value remains unknown and prevents construction of a write from that
baseline. A change to one setting preserves the other observed values.

The reviewed scope binds the resolved one- or two-request path, installation,
provider session and exact key. The primary packet carries the approved tracking
delta and channel booleans, preserving alias, activation, user and addressing.
Review and preflight each cost one paced key inventory read. The primary mutation
uses the existing bounded status poll if Verisure returns a reference. A fresh
read confirms the same key, preserved fields and requested flags. The two-stage
path adds one fresh read before the slot-addressed follow-up and one follow-up
mutation. The same final readback requirement applies to both paths. An
acknowledgement plus an earlier matching observation cannot confirm the save.

A well-shaped challenge in the synthetic tests has a separate authorization for
each mutation stage. The masked phone selection and acknowledged send precede
one same-packet proof submission. An additional preflight read checks current
settings before each authorized replay. A follow-up proof cannot replay the
already accepted primary packet. Timeout, a lost session, inconsistent rows or
a denied secondary mutation leaves the accepted stage available for
reconciliation. The adapter sends neither a compensating write nor an
automatic SMS.

## Rollout boundary

This checkpoint covers the typed policies, packet construction and private
adapter. HA card and panel settings, authenticated rollout and schema acceptance,
real second-stage verification and elapsed timings against the official app are
open. There was no private Verisure session, real SMS or household deployment in
this increment. The previously verified household alias and its restoration form
separate evidence. [Household alias validation](2026-12-02-protected-key-alias-ha.md)
The subsequent [HA configuration checkpoint](2026-12-03-key-tracking-ha.md)
records synthetic verification of the private forms and rollout admission.

## Release checks

Pinned Home Assistant Core and test harness 2026.11.2 under Python 3.14.6 passed
4,659 tests on the final source, including 54 new tracking cases. The 67 gated
modules cover all 8,423 executable statements and 2,818 branches. The final
coverage run repeated the full suite after strengthening the scope check for
the actual panel and installation. All 191 Node tests passed and the frozen
frontend matched the previous candidate. Mypy checked 470 files. Critical lint,
architecture, documentation and dependency checks passed.
