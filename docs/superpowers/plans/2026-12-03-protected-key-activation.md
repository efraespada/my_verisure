# Protected key activation implementation plan

**Goal**

Prepare reviewed activation and deactivation of a positively identified key in
one installation. Verify the official payload, SMS replay, preserved settings
and independent readback with invented hardware before exposing activation in HA.

**Architecture**

The application owns the review lease, exact requested transition and single-use
proof. The provider adapter projects a stable hardware identity, constructs the
fixed change and reuses the authenticated paced wire. HA will admit the same
prepared operation from the Keyring and a device card when the supported provider
grant and legacy tracking rollout have been validated.

## Tasks

- [x] Add failing tests in `core/tests/unit/test_protected_key_activation.py`.
  Assert false-to-true sends `1`, true-to-false sends `2`, status uses `1`, and
  a separate tracking stage preserves booleans. Reject slot-only and duplicate
  targets, malformed fields, unconfirmed state changes and partitioned activation
  without an assignment. A changed baseline must send no mutation.
- [x] In `core/application/protected_key_activation.py`, add `KeyActivationScope`,
  `KeyActivationBaseline`, `KeyActivationRequest`, `KeyActivationSms` and
  `KeyActivationResult`. Bind scope to installation, panel, capabilities and
  session for five minutes. Bind the proof to the exact reviewed request and
  consume initial and confirmation attempts before I/O.
- [x] In `core/api/access_keys.py`, resolve the existing full hardware Keyring
  reference against fresh rows and construct an activation-only payload with
  all unrelated settings preserved. Return a full fingerprint of the preserved
  settings and a strict observed state for readback. Add fixed documents in
  `core/api/management_queries.py` and drive them through
  `core/api/protected_key_activation_client.py` and `ManagementClient`.
- [ ] Gate the new policy and provider modules for full executable line and
  branch coverage. Exercise immediate, deferred, accepted-unverified, partial
  tracking, send acknowledgement, duplicate submits, expiry, revoked local
  authority, fresh session binding and readback. Run the pinned HA suite, type
  checking, docs and distribution before posting the transport checkpoint to
  the develop draft PR. Keep the household state and alias path intact.
- [ ] Validate admission and rollout sourcing for each supported provider panel.
  Connect one HA-owned private dialogue to both surfaces, following the same
  action restrictions and explicit review. Check matching hardware, permission
  loss, cleanup, exact code scope, readback and app/HA timing. Check independent
  restoration using eligible spare hardware and separate permission for a real
  access change. Legacy slot-only identities require restoration evidence.

## Verification commands

Run the access unit tests with the pinned Python and official HA test harness.
Run the existing notification and project coverage gates against a complete
contextual JSON report. Reproduce the official client comparison with the hashes
and panel/flag combinations in the [contract report](../../../docs/validation/2026-12-03-partitioned-keyring.md).
