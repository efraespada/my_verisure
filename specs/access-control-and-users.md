# Keys, remotes, users and access permissions

- Status: Draft
- Date: 2026-11-24
- Catalog capability ID: access-control-and-users
- Delivery: Key inventory, aliases, FAST/FSW secondary account reads and partitioned user reads implemented. Partitioned activation and first assignment or transfer to a free compatible slot have staged native and panel flows. Tracking and notification channels have a private adapter verified with synthetic data. Production PIN changes remain gated.
- Last verified: 2026-12-03, public access contracts and synthetic transport and HA acceptance. Household evidence covers FAST inventory and the reversible alias cycle.
- Owners: My Verisure maintainers
- Scope: Physical access credentials, installation users, access modes and tracking
- Required review gates: behavior, architecture, testing, documentation, security/operations
- Open decisions blocking readiness: Additional panel and role differences, tracking flags, reassignment with displacement, digital access and effects of user changes

## 1. Executive summary

Inspect and explicitly manage access resources for one installation. Treat a physical key, its assignment, digital access and each notification setting as independent resources. Follow the [shared management foundation](app-management-foundation.md).

## 2. Problem, current behavior and evidence

`list_keys` exposes alias, type, activation and tracking. `e541a11` listed six slots and two editable active references in the household FAST panel. A web edit returned GraphQL `Unauthorized` and left the alias unchanged. The native app subsequently completed two manual edits with SMS and confirmed them by listing the key again. [Household validation](../docs/validation/2026-12-01-installation-management-ha.md) · [Native SMS receipt](../docs/validation/2026-12-01-installation-management-ha.md#guardado-manual-de-una-llave-con-verificación-sms)

`8e7ad5f` adds **Reconfigure → Rename a key or remote**. It requests an SMS for an explicit challenge and verifies the alias and preserved settings after submission. The household build at `64ec4f3` completed a temporary alias and restoration on one active FAST key. Both saves required a separate SMS and were confirmed by the adapter and independent fresh inventories. Management was restored to disabled. [HA SMS validation](../docs/validation/2026-12-02-protected-key-alias-ha.md)

`list_installation_users` uses `xSUsers` on supported partitioned panels and returns alias, role, app access, PIN presence and mode permissions when available. That read has synthetic coverage. The household follow-up still returned the legacy delay contract; a compatible partitioned Verisure target has not been identified. [Management guide](../docs/user-guide/installation-management.md) · [Hardware readiness](../docs/validation/2026-12-02-connected-hardware-readiness.md)

The installation device and My Verisure panel now share a private,
administrator-only partitioned user view. The catalog supplies its scope
without reading the roster. A single explicit `xSUsers` request returns the
reported roles, app access, PIN presence and individual arming and disarming
permissions. Fresh local panel names can label exact IDs without an
additional provider request. Unknown and empty permissions stay distinct.
The standard service and the legacy secondary account view remain available
under their existing contracts. [Private partitioned user validation](../docs/validation/2026-12-04-partitioned-installation-users.md)

The branch panel embeds the existing private key-alias reconfiguration flow through HA REST. Synthetic acceptance covers explicit installation/key/alias confirmation, masked-phone selection, acknowledged SMS before the private code field, cancellation, expiry, concurrency and no automatic replay. The HA REST harness verifies serialized forms, send failure, flow deletion and non-administrator denial. Household `1a59d42` verified opening and cancelling the embedded form for a single key. The household SMS and save evidence comes from the earlier native reconfiguration cycle. [Inline flow evidence](../docs/validation/2026-12-02-inline-key-alias.md) · [Household Keyring](../docs/validation/2026-12-04-keyring-household-ha.md)

## 3. Actors, surfaces and terminology

Distinguish physical slot, hardware identity, installation user, digital user, owner, restricted role, arm-mode permission and tracking. HA administrators must hold the required Verisure entitlement. Local references are opaque.

## 4. Goals, non-goals and fixed invariants

- ACCESS-1. List resources of the selected installation. Keep durable HA identities stable across ordering and aliases. Preserve unknown activation, tracking and notification values.
- ACCESS-2. Require an unambiguous target and positive authorization for activation, deactivation and reassignment.
- ACCESS-3. Build patches from fresh data. Preserve unrelated fields and translate native tri-state flags at the provider boundary. Confirm by reading the resource.
- ACCESS-4. Model tracking, email and push independently. Preserve nulls and account for a conditional second mutation.
- ACCESS-5. Enforce provider role and mode permissions. Preview the impact of additions, removals and reassignment, with specific safeguards for the owner.
- ACCESS-6. Give digital access and credential changes specific protected flows. Bind each authorization to one intent.
- ACCESS-7. Keep contact details, serials, roster and provider identifiers within authorized private responses.
- ACCESS-8. Serialize per installation and resource. Reconcile timeouts and restarts before any new access change.

Physical credential purchases take place in the official flow. Household validation excludes interior-total arming.

## 5. Current versus intended journey

```mermaid
flowchart LR
    A[Authorized inventory] --> B[Select a resource and explicit change]
    B --> C[Read current settings]
    C --> D[Submit or request verification]
    D --> E[Confirm with current inventory]
```

The alias and activation flows read the target before submission and after the
provider confirms. Each physical assignment and permission change has a distinct
intent, authorization and readback contract.

The prepared activation transport binds an explicit direction to a five-minute
owner scope, a complete physical identity and a reviewed settings fingerprint.
It uses the same fixed initial update and status documents as the alias
transport, with activation-specific values and proof. It checks the original
state just before writing and independently verifies the same hardware and
preserved settings after acknowledgement. A legacy tracking follow-up requires
a second slot-to-hardware check and retains separate acknowledgement and
readback outcomes. The transport is tested with invented hardware. The panel
and native button open the same targeted HA review when a supported partitioned
installation has an entitled owner and the current roster identifies an eligible
key. See the [activation transport evidence](../docs/validation/2026-12-03-protected-key-activation.md)
and [HA activation flow validation](../docs/validation/2026-12-03-key-activation-ha.md).

The partitioned assignment transport compares `xSKeys` and `xSUsers`
for the selected physical key. It supports initial assignment and transfer to an
eligible user with a free compatible slot. The request names the reviewed current
owner and destination, preserves activation and tracking and requires an
explicit confirmation. The independent read verifies the assignment on both
rosters and preserves the affected users' other slots, role, mode permissions,
app access and PIN presence. The key card and panel open the same targeted flow
and share one review lease with activation. The form only presents positively
identified users and shows the previous and proposed holder before confirmation.
Occupied destinations require separate displacement and recovery evidence.
[Assignment transport validation](../docs/validation/2026-12-03-protected-key-assignment.md)
· [HA assignment validation](../docs/validation/2026-12-03-key-assignment-ha.md)

The private tracking adapter keeps tracking, email and push as independent
observations and derives untouched values from the reviewed key only. It supports
the explicit legacy tracking direction and compatible partitioned channel
changes, with no tracking direction change on partitioned panels. The two-stage
legacy contract distinguishes the original acknowledgement from verification of
the follow-up and a fresh final observation. A valid challenge uses proof tied
to the challenged stage. The simulated HA workflow covers both stages.
Installation-specific legacy rollout and live acceptance remain open.
[Tracking transport validation](../docs/validation/2026-12-03-protected-key-tracking.md)

### Owner-selected key device journey (2026-12-03)

The first explicit administrator **Read keys and remotes** request creates a
logical **Keyring / Llavero** and a child card for each unambiguously identified
observation. Supported legacy and partitioned panels require current owner
authority and active, visible service 40 for this read. The partitioned Keyring
exposes inventory, activation observations and eligible activation changes.
Alias controls require the verified FAST/FSW edit admission. Both the supported minimum Core 2026.11.2 and household Core
2026.11.3 support native child devices. Ambiguous observations remain readable
in the private panel. The keyring identifies legacy records as slots using the
installation, type, position and work order. This identity survives alias and
ordering changes. A different work order or full hardware binding represents a
different observation.
See the [official child-device API change](https://contributors.home-assistant.io/blog/2026/08/19/device-registry-websocket-api-changes/).

The owner selected **Name in Verisure / Nombre en Verisure** on each key card.
The child-device button creates a local notification linking to the selected
key. Child records lack a configuration URL. An explicit open in the panel
checks current HA administrator and Verisure owner access. The panel rows,
native control and focused editor admission share per-key eligibility from the
last explicit Keyring read. Eligibility expires after five minutes or on a
session change. Opening the form still checks the child against a fresh roster
and offers one exact key to the shared alias/SMS form. The explicit roster
read uses uncacheable HA HTTP with current administrator, HA session and
Verisure access checks. The panel and device registry share the same result.
The local HA rename persists a local user label independently. Raw identifiers,
serials and assignments stay out of device names and notifications. Provider
alias and activation observations are available in the private panel.

**Key activity in Verisure** opens the same private read from the native card
and panel for eligible active tracked FAST/FSW keys with services 40 and 506.
One page is shown at a time. Records must match the key and its signal group
before their details are displayed. Both private reads keep alias and event
data outside HA's WebSocket debug messages. [Focused activity validation](../docs/validation/2026-12-03-focused-key-activity.md) · [Private HTTP validation](../docs/validation/2026-12-04-keyring-private-http.md)

**Key tracking and notifications** uses the same private review from the native
card and panel. The Keyring lists tracking, email and push independently as on,
off or unknown. On supported partitioned installations, the review edits email
and push for an active, assigned and already tracked key with complete hardware
identity and observed settings. FAST/FSW channel and tracking edits require
installation-specific rollout evidence. The review takes a fresh baseline.
Every SMS is sent to a selected masked destination and verified in a private
field for that stage before a new inventory confirms the saved settings.
[Tracking HA validation](../docs/validation/2026-12-03-key-tracking-ha.md)

Activation and deactivation mean changing the key in Verisure, independently of
disabling an entity or device locally in HA. The native button opens the panel
link and the explicit review names the current direction. One live review per
entry uses the shared provider lock for each network operation. Scope or device
loss stops submission. FAST/FSW activation requires current rollout evidence
and a recoverable physical target. An authenticated household FAST Keyring read
found unique slots and absent physical identifiers on every row, so activation
remains unavailable on that roster. Unknown states remain unknown. Key cards
keep contact, serial, assignment and provider identity fields private.
[Authenticated FAST read](../docs/validation/2026-12-03-legacy-key-activation-followup.md#household-acceptance)

Native registry, actual HA WebSocket/REST and a compiled synthetic panel cover
the implemented Keyring and per-key alias route. Partitioned inventory has
separate synthetic verification and official-client source evidence. Partitioned
activation has synthetic two-surface acceptance. Household `1a59d42` verified
six native child links and the targeted private alias editor. Live activation and
household rollout of native per-key alias eligibility remain open. See the
[household Keyring validation](../docs/validation/2026-12-04-keyring-household-ha.md)
and [partitioned inventory validation](../docs/validation/2026-12-03-partitioned-keyring.md).

### Legacy secondary accounts

An HA administrator can open **Verisure secondary accounts** from the panel or
the native installation card. Opening the link is local. The explicit read
uses the owner-only FAST/FSW `xSSecondUsers` request for the selected
installation. Each displayed secondary login must have a confirmed
installation membership. The view separates omitted unknown memberships from
an empty eligible roster. Login labels are private and can themselves be
identifying. The read omits contact fields and exposes no PIN, role or mode
permissions. The authenticated response disables caching. The roster expires
from the panel after five minutes. A verification challenge requires
intervention in the official app. User administration and membership changes
need their own contracts and live acceptance.
[Legacy account validation](../docs/validation/2026-12-03-legacy-installation-users.md)

## 6. Functional behavior and state model

| Function | Contract and constraints |
|---|---|
| Inventory | Official `mkGetKeysRemotesList` reads `xSKeys.keysList` with separate slot, type, activation and tracking fields |
| Alias | `UpdateKey` maps to `xSUpdateKey`. `GetKeyUpdStatus` maps to `xSKeyupdStatus` when there is a reference. An immediate `OK` requires fresh inventory confirmation |
| Activation | The official editor uses a directional write value of `1` for activation and `2` for deactivation. Its status request uses a fixed selector of `1`. Active partitioned keys also require a selected user. A resolved legacy tracking rollout can introduce a distinct request after the key edit. Its challenge owns a separate masked phone and SMS proof |
| SMS | The denial includes the challenge and destinations. `xSSendOtp` requests delivery. The original alias, activation or assignment mutation includes the code in its `Security` header once |
| Tracking | A tracking or channel change uses `xSUpdateKey` with the original key type and requested channel booleans. A resolved legacy rollout can require `xSUpdateKeyTrackingStatus` with the original delta and exact slot. Alias-only edits preserve the reviewed flags |
| Legacy users | `mkSecondUsers` reads `xSSecondUsers` for the selected alarm-owner workspace. The private HA projection retains account labels with proven membership. The 3.9.0 FAST add/link editor selects `xSCreateOrLinkUser` with `fast_create_or_link_user_rollout` or `xSAddSecondUser` on the fallback. `xSDeleteSecondUser` is a separate operation. Resolve the effective route, verification and readback independently before exposing account or role changes |
| Partitioned users | `mkUsers` maps to `xSUsers`. PIN presence is readable; the secret value is not. Modern `xSUpdateUserDevices` and default `xSEditUser` use different rollout-selected input/status contracts; protected presentation, safe legacy schema and real acceptance remain pending |
| Assignment | For the partitioned editor, `xSUpdateKey` includes the original `oldUserId` and selected `newUserId`. Assignment-only requests preserve activation and tracking with zero delta selectors. The eligible destination must have a free remote or tag-family slot |

FAST can return null `lixCu` and `serialNumber` and a shared `workOrder`. A unique active legacy slot then uses installation, `lix`, key type, work order and current alias in its opaque edit reference. Rename invalidates that edit reference. A full hardware identity supports a stable reference. Preserve nulls in the patch. Ambiguous or inactive slots without hardware identity remain readable.

After a confirmed legacy activation, a challenged tracking phase reconciles
the current hardware and preserved values before replaying its own mutation.
The primary activation never replays to repair tracking. The shared private
form keeps confirmed activation and unconfirmed tracking distinct. A
synthetic FAST lease covers both steps. Household rollout evidence and a
recoverable hardware binding remain required for production FAST/FSW admission.
[Legacy activation follow-up evidence](../docs/validation/2026-12-03-legacy-key-activation-followup.md)

Bind the SMS challenge to installation, panel, session, resource, desired alias and current settings. Mask destinations. Allow one send and one confirmation within a five-minute local window. Re-read before confirmation and stop on a conflicting change. A generic denial supplies insufficient information for the SMS flow.

### Private PIN operation workflow

The [contract report](../docs/validation/2026-12-03-user-pin-contracts.md)
records separate modern/default protocols, four-digit validation and derived
duress, owner/target predicates, reference status and unreadable saved PIN values.
The default full-input builder preserves the fixed requested baseline and selects
only PIN/duress; contradictory conventional/NGS tags are readable but not editable.
Independent official-expression comparisons cover all 10,000 PIN candidates and
1,008 default-normalizer combinations, including 252 unsafe baselines rejected.

The private typed port, shared exact-request OTP policy, entry/session/protocol
leases and HA chain admission are implemented. The dialogue performs fresh
preflight, one write, at most 24 actual status queries including SMS replays,
65 seconds of active polling and independent preservation readback. Human waits
remain bounded by the original five-minute scope. Uninterrupted work shares one
operation lock/login; SMS releases that lock. An accepted write never replays.
Complete executable line/branch coverage is required for these critical modules.

Operation completion and presence/preservation remain distinct from comparing
the unreadable saved secret. Native Reconfigure and the panel now expose the
same private read/select view. Their prepared password/review/SMS/status/readback
change path is tested with invented enabled fixtures; production change admission
remains closed until the pending owner confirmation-level decision. No ordinary
PIN service is exposed. [Native/REST and compiled evidence](../docs/validation/2026-12-03-private-user-pin-forms.md)
records current scope cleanup, private state and input/error checks. The pending
owner choice, enabling change presentation, authenticated default schema and actual rollout acceptance,
household eligible hardware and equivalent provider timings remain open in the
[implementation plan](../docs/superpowers/plans/2026-12-03-protected-user-pin.md).

## 7. User-facing configuration

Enable entry management to use administrator actions. Use `list_keys` for opaque references and provider-supported alias length. `rename_key` supports eligible changes without SMS. Use private reconfiguration when Verisure requires SMS. The Keyring opens a targeted review for eligible activation, deactivation, assignment and notification settings. The tracking and notifications review is interactive. Role changes still need target-specific HA controls and confirmation.

## 8. Clean Architecture design

`management.py` owns eligibility and actions. `key_rename.py` owns the scoped single-use authorization policy. `access_keys.py` maps identity and patch inputs. `management_client.py` owns transport and readback. HA renders actions and the SMS dialogue. Introduce separate access/user ports when broader use cases require them.

## 9. UI/UX and content contract

Identify the physical target clearly when aliases repeat. Show “Verification required”, “Code expired”, “Alias verified” or “Check the current alias before retrying”. Preview the user, mode and consequences of access changes. Present a separately confirmed tracking change as a separate outcome.

## 10. Failure, recovery and cleanup

Discard the challenge after cancellation, expiry, failure or completion. Re-read after lost confirmation and retain confirmed stages if a separate tracking stage fails. Avoid compensating an access change automatically. Reject edits from outdated or ambiguous slots.

## 11. Security, permissions and privacy

Resolve role and entitlement with the active provider session. Keep the masked destination selection and OTP in the private administrator flow. Codes and challenge material stay out of service data, persistence, Recorder, events and logs. Apply [protected administration](protected-account-administration.md) to broader access changes.

## 12. Observability and operations

Read under demand using shared admission. Record sanitized duration, challenge progress and confirmation outcome. Avoid per-key polling or automatic repeated sends.

Optional transport timing distinguishes gate admission, HTTP headers and
buffered body receipt for the fixed key and OTP packets. The record carries
no private provider or HA identity. A confirmation that expires during local
pacing or shared provider admission sends no further provider request. Matched
household and official client samples remain pending. [Key transport timing](../docs/validation/2026-12-04-key-packet-timing.md)

## 13. Compatibility, migration, rollout and rollback

Support the FAST/FSW alias and partitioned-user contracts independently. Keep entity identities and local preferences. Validate each additional role and panel in stages. Code rollback does not change remote keys or permissions.

## 14. Testing strategy and numeric budget

Current tests cover legacy slot identity, full hardware identity, preserved settings, immediate and deferred responses, SMS scope, expiry, replay, provider denial and readback. Complete the planned 32-case coverage across activation, assignment, roles, tracking, concurrency, partial confirmation, privacy and recovery. Use synthetic responses in CI.

## 15. Documentation and discoverability

Document supported panels, masked SMS confirmation and how to obtain a new legacy reference after renaming. [Management guide](../docs/user-guide/installation-management.md) · [Capability catalog](CATALOG.md)

## 16. Acceptance scenarios

| Requirement | Given / When / Then |
|---|---|
| ACCESS-1 | Reordered keys and updated aliases preserve durable identity while stale legacy edit references expire |
| ACCESS-2 | Discovering an inactive slot sends zero activation requests |
| ACCESS-3 | Alias readback verifies the requested change and preserved activation, user and tracking settings |
| ACCESS-4 | A failed tracking stage leaves the earlier confirmed access change visible |
| ACCESS-5 | An unauthorized role change fails before transport |
| ACCESS-6 | A specific SMS challenge applies once to the same intent and expires locally |
| ACCESS-7 | Public data and diagnostics omit personal and credential fields |
| ACCESS-8 | A timed-out or restarted edit reconciles without replay |

## 17. Requirements traceability

| Requirements | Ownership and evidence |
|---|---|
| ACCESS-1, ACCESS-3, ACCESS-6–8 | `access_keys.py`, `key_rename.py`, `management_client.py` and HA reconfiguration. See `test_management_client.py` and `test_management_services.py` |
| ACCESS-2, ACCESS-4–5 | `protected_key_activation.py`, `protected_key_activation_client.py`, `access_keys.py` and `key_activation_config_flow.py` verify direction, assignments, targets, HA admission and legacy partial outcomes with invented hardware. Secondary proof and readback are verified independently. Validate live roles against §16 |
| ACCESS-2–3, ACCESS-5–8 | `key_assignment.py`, `access_keys.py`, `protected_key_activation_client.py`, `key_assignment_config_flow.py` and their tests cover first assignment, free-slot transfer, scope, expired or changed reviews, SMS, authorization on both HA surfaces and preservation on both rosters |
| ACCESS-2–4, ACCESS-6–8 | `key_tracking.py`, `access_keys.py`, `protected_key_activation_client.py` and `test_key_tracking.py` cover independent flags, packet preservation, physical identity, stage-bound SMS, expiry and incomplete outcomes |

## 18. Implementation or maintenance sequence

Preserve the verified protected FAST alias cycle. Confirm the partitioned roster in read-only mode. Then verify activation, tracking and reassignment one at a time, followed by capabilities that grant or change digital access.

## 19. Definition of Done

- [x] Alias and the verification flow pass a household readback for the selected active FAST key, including restoration.
- [ ] Supported panel and role variants have documented evidence.
- [ ] Activation, tracking and reassignment handle concurrent and partial outcomes safely.
- [ ] Privacy, rollback and acceptance tests have been reviewed.

## 20. References and decisions

[Household and native evidence](../docs/validation/2026-12-01-installation-management-ha.md) · [Official partitioned user contract](https://customers.verisure.es/3.9.0/static/js/1921.dc56c213.chunk.js) · [Official account data help](https://www.verisure.es/cliente/datos?panel=fast) · [Official lock users and permissions](https://www.verisure.es/smart-lock/usuarios-permisos) · [App audit](../docs/technical/2026-11-24-app-capability-audit.md)
