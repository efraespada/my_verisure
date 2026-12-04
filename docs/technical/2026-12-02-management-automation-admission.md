# Entry-scoped management automation admission

Date: 2026-12-02. Implementation follows `1ae229f` on
`feature/app-capability-implementation`. Synthetic verification is complete.
Source `6ef06d0` is deployed in household HA with management disabled and no
automatic write grants. See the [household validation](../validation/2026-12-02-management-automation-ha.md).

## Behavior

`management_access.py` defines a pure admission policy. Management must be
explicitly enabled for the selected entry. Public reads need no write grant.
Automatic writes require their exact action in the entry's `automation_actions`
list, whose default is empty. The catalog explicitly includes the eleven current
public write actions. Future operations require deliberate catalog review.
Private WPA2 and SMS phases remain interactive.

HA's administrator-service wrapper still rejects an unknown or non-admin
supplied user. A missing or empty user ID, or any parent context, identifies an
automatic/script call at the HA adapter. Service data cannot choose its origin.
This treats scripts inheriting an administrator's user ID as automatic work.
Trusted HA system contexts can perform admitted reads; provider owner and
service/resource validation still occurs in the coordinator and repository.

Admission uses current entry options before authentication and again after local
awaits immediately before repository dispatch. Revoking the action or management
during authentication or generation advancement prevents dispatch. Existing
installation serialization, cooldown, operation ownership and unload cancellation
remain in effect. An already-submitted remote operation retains its confirmation
and reconciliation contract.

## SMS and privacy

A provider-required key challenge during automation becomes
`ManagementInterventionRequired`. It carries only the public action code. An
explicit response request returns `outcome: intervention_required`,
`reason: sms_verification_required` and the action. Without a response request,
the HA adapter raises a localized intervention error so the action stops.
Neither case sends SMS, verifies a code or continues the protected mutation.
The administrator starts a separate private reconfiguration intent.

The public result/error contains no challenge, phone, alias or resource value.
Existing private alias verification still binds its own installation, session,
resource, original settings, expiry and single-use stages. No provider request
or local secret storage was added to startup or polling.

## Configuration and compatibility

The options form exposes a translated multiple selector for the reviewed writes.
Selections are bounded, deduplicated and stored in sorted order. Reads, private
phases, unknown values and malformed stored lists grant no automatic writes.
Opening malformed stored options shows an empty selection without changing the
stored entry. Invalid submissions remain recoverable and do not persist.
Existing unrelated options survive edits. There is no entry data migration.

## Verification

- Pure policy: 80 synthetic cases, 46 executable statements and 16 branches,
  with zero missed lines or branches in the focused measurement.
- Focused application/HA/options/coverage-gate suite: 189 cases passed before
  full verification.
- Service cases cover system and inherited-user contexts, per-action and
  per-entry isolation, unknown/non-admin users, revocation after awaits, malformed
  grants, intervention with and without a response, busy installation and active
  cancellation/draining on unload.
- Options cases cover empty defaults, exact selectable catalog, EN/ES labels,
  persistence/reopening, revocation, invalid stored values and recoverable input.
- Existing private SMS flow cases still pass.

| Final check | Result |
|---|---|
| Full pinned HA suite with contextual coverage | 2,118 passed |
| Type checking | Passed, 341 source files |
| Critical lint, architecture, documentation and dependency checks | Passed |
| Distribution validation | Passed; the new admission module is required in the archive |
| Admission policy | 46 statements, 16 branches, zero misses |
| Key challenge policy | 40 statements, 6 branches, zero misses |
| Management client and mutation builders | 642 statements, 290 branches, zero misses |
| Notification and project coverage gates | Passed |

The complete coverage gate now enforces the new policy and the existing key
challenge policy and management client, in addition to prior critical modules.
A packaging regression rejects an archive that omits an admission policy present
on disk but absent from the tracked file list. Household deployment verified all
168 runtime files, the empty selector and the retained 22 devices / 28 entities.
These synthetic assertions do not authorize or claim a household automated write.

## Delivery limits

The My Verisure panel and device-page controls must reuse this policy and the
existing typed actions. They remain separate acceptance work, as do missing
hardware and provider contracts in the [readiness report](../validation/2026-12-02-connected-hardware-readiness.md).
Code rollback restores the previous behavior, which rejected no-user management
calls; it does not revert any provider setting. Clear the action selection or
disable management to revoke admission without changing code.
