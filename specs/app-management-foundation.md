# Shared foundation for installation management

- Status: Draft
- Date: 2026-11-24
- Catalog capability ID: app-management-foundation
- Delivery: Partially implemented on the management branch
- Last verified: 2026-12-02, corrected household UI deployment at 8ddd3f0, paired program reads and management restoration; earlier reversible SMS alias validation
- Owners: My Verisure maintainers
- Scope: Discovery, authorization, operation ordering, privacy and lifecycle for app capabilities
- Required review gates: behavior, architecture, testing, documentation, security/operations
- Open decisions blocking readiness: Permission matrix across panels and roles, measured operation budgets and confirmation contracts for new writes

## 1. Executive summary

Aim for near-complete official app coverage inside HA. Deliver each capability once its provider contract, entitlement and recovery are verified. Read on demand, use typed commands and publish confirmed results.

## 2. Problem, current behavior and evidence

The management branch registers physical devices using the regular installation snapshot. The entry option `management_enabled` defaults to false. Management actions require an identified HA administrator and a Verisure `OWNER` session. The branch includes private reconfiguration flows for WPA2 and SMS-protected key aliases. The household deployment at `64ec4f3` preserved 22 devices and 28 entities and verified the protected alias flow introduced by `8e7ad5f`. One active FAST key completed a temporary alias and restoration with two SMS challenges and independent readbacks. Management returned to disabled. [Management guide](../docs/user-guide/installation-management.md) · [Earlier deployment evidence](../docs/validation/2026-12-01-installation-management-ha.md) · [HA SMS cycle](../docs/validation/2026-12-02-protected-key-alias-ha.md)

The [app audit](../docs/technical/2026-11-24-app-capability-audit.md) distinguishes Spanish web 3.8.0, native WebView 10.192.1 and later management captures. The [operation inventory](../docs/validation/2026-11-24-app-capabilities.json) contains 263 GraphQL operation names (278 variants) and 152 native bridge commands. Bridge commands identify native SDK capabilities. Each Linux adapter needs its own confirmed transport.

## 3. Actors, surfaces and terminology

A Verisure account may own multiple installations and personal services. Each HA entry owns a session, device identity, composition root and tasks. HA administrators, provider owners, restricted provider users and trusted devices have distinct permissions. Availability, entitlement, permission, adapter support and verification are independent.

An operation progresses through intent, admission, acknowledgement, authoritative confirmation and local publication. An HTTP 200, `WAIT` or `referenceId` is an acknowledgement.

## 4. Goals, non-goals and fixed invariants

- APP-1. Discover panel, service and role capabilities. Preserve unknown values and require positive permission to write.
- APP-2. Gate management per entry. Reuse existing discovery and avoid new startup traffic. Additional family controls remain a design option.
- APP-3. Expose semantic ports and actions. Validate target references and inputs at their owning boundaries.
- APP-4. Share provider admission and cooldown. Order mutations and resource generations per installation while isolating accounts.
- APP-5. Publish only verified outcomes. Reconcile ambiguous results before offering another attempt.
- APP-6. Bind protected authorization to the action and resource. Regular sign-in, trusted-device authorization and protected challenges each have their own scope.
- APP-7. Keep credentials, private identifiers and unrestricted provider payloads out of entity attributes, Recorder, traces and diagnostics. Project only allowed fields.
- APP-8. Own, cancel and drain tasks and persistence per entry. Preserve established entity identities and polling fallback.
- APP-9. Provide an installation-scoped My Verisure panel and relevant controls on each device page. Both surfaces use the same permission, action and confirmation contracts.
- APP-10. Support automation for reads, notices and individually enabled changes that require no SMS. If Verisure requires verification, leave the change for an interactive administrator.

Purchases, emergencies, contractual consent and irreversible actions follow their official user journeys. Interior-total arming remains outside agent-operated household validation.

## 5. Current versus intended journey

```mermaid
flowchart LR
    A[Entry option] --> B[Capability and permission]
    B --> C[Typed intent]
    C --> D[Admission and current session]
    D --> E[Acknowledgement]
    E --> F[Provider confirmation and readback]
    F --> G[HA result]
    E --> H[Ambiguous outcome]
    H --> I[Reconcile current resource]
```

The entry admits an explicit operation after validating permissions and intent. Once the provider responds, the adapter confirms and publishes the result. For ambiguous outcomes, reconcile current state before repeating an intent.

## 6. Functional behavior and state model

| State | Evidence | Handling |
|---|---|---|
| `unsupported` | Adapter or panel lacks the contract | Omit the executable control and describe the reason |
| `not_entitled` / `unauthorized` | Provider service or role is insufficient | Surface the permission result |
| `unknown` / `stale` | Missing or old data | Preserve the timestamp and show the actual certainty |
| `pending` | Operation admitted, outcome pending | Show progress and deadline |
| `confirmed` | Authoritative result validated | Publish once with generation and timestamp |
| `partial` | A subset of stages was confirmed | List confirmed changes and reconcile the rest |
| `ambiguous` | Submission may have reached the provider | Read back the resource before a new attempt |

Track each resource's generation, source, observation time and scope. Older observations cannot overwrite newer confirmed writes. A duplicate desired value can be treated as a no-op after reading the current resource. Cancellation ends local waiting. Remote cancellation depends on provider support.

## 7. User-facing configuration

Developed management is opt-in per entry using `management_enabled`. Most controls are administrator actions. Wi-Fi and protected key verification use private reconfiguration forms with transient secret fields.

For the intended panel and device controls, offer reads wherever the source and user permissions allow. The branch option `automation_actions` defaults to an empty list and grants reviewed automatic writes per entry and action. Management remains the global gate. Invalid stored selections grant nothing. Existing event and polling baselines remain useful without management.

## 8. Clean Architecture design

`core/application/management.py` owns management actions, the repository protocol and eligibility rules. `core/api/management_client.py` and `management_queries.py` own provider documents and confirmation. `coordinator.py` resolves the current session, serializes installation operations and passes typed requests through the composition root. `management_services.py` and `config_flow.py` adapt those requests to HA.

`core/application/management_access.py` owns origin, the explicit automation write catalog, fail-closed option parsing and the safe intervention result. The HA service adapter derives origin from server-created context: missing/empty user IDs and child contexts are automated. The existing HA wrapper validates supplied users as administrators. The coordinator checks current entry admission before authentication and again before repository dispatch; private configuration remains interactive. [Automation admission](../docs/technical/2026-12-02-management-automation-admission.md)

The branch presentation catalog uses `core/application/management_view.py` and an administrator-only `my_verisure/management/catalog` WebSocket adapter. It projects current local snapshot permissions and maps opaque references to the selected entry's available HA devices, without provider calls. Disabled, stale or uncertain contexts offer no executable actions. The branch includes the administrator panel and native controls for four physical-device operations, plus an embedded key-alias private REST flow with synthetic UI/HA transport acceptance. Remaining installation families and other protected forms remain APP-9 work. [Catalog implementation](../docs/technical/2026-12-02-management-panel-catalog.md) · [Inline key alias](../docs/validation/2026-12-02-inline-key-alias.md)

The branch shared device result model binds pending intents to resource, session, action and desired fields. Confirmed aliases publish under the installation publication lock and reconcile from later accepted inventory reads. Program/chime observations expire locally after five minutes, preserving unknown and false values. The catalog and native read button expose the same bounded observations. Timers perform no provider calls and are cleared on unload. [Shared results](../docs/technical/2026-12-02-shared-device-results.md)

The branch also provides legacy and partition delay controls in the panel and on the existing installation-device page. Their shared session-scoped observations, exact current-baseline edits, permission gates and fresh provider readback are covered by synthetic HA/native and compiled-UI acceptance. Household writes and compatible partition hardware remain open. [Delay controls](../docs/validation/2026-12-02-panel-delay-controls.md)

Private Wi-Fi reads/changes now share the native Reconfigure handlers through the panel's private REST adapter. The installation-device configuration link carries only an explicit local entry ID. Unknown links clear selection; a link received during public/private work waits until that work ends and never resubmits an operation. Scope, five-minute expiry, Wi-Fi resource revisions and exact readback admission are enforced by the backend. SSID/password fields never enter the public catalog or native entity state. Compiled UI, native registry and real HA REST acceptance are synthetic; household deployment/network writes remain open. [Private Wi-Fi surfaces](../docs/validation/2026-12-02-private-wifi-surfaces.md)

Compose dependencies through `core/dependency_injection/module.py`. Reuse `core/api/provider_request_gate.py`, existing HA polling and the entry-owned FCM receiver. Core policy stays independent of Home Assistant and the HTTP implementation. Verify with `scripts/architecture_guard.py` and multi-entry isolation tests.

## 9. UI/UX and content contract

Use plain messages such as “Reading settings”, “Waiting for panel confirmation”, “Verification required”, “Permission denied”, “Check the current setting before retrying” and “Saved and verified”. Identify the target and installation. Give secret fields and controls accessible labels and consistent mobile and desktop behavior.

The My Verisure panel is the primary entry point for installation status, devices, access, schedules, maintenance, activity, media and supported account settings. In multi-installation accounts, switching the selected installation changes only the presentation scope. Device pages surface the supported controls for their own device. Use HA-native fields and the relevant [vypdev/ha-ui components](https://github.com/vypdev/ha-ui) when building custom UI. Reuse action handlers and data models across the panel, device pages and existing HA actions.

## 10. Failure, recovery and cleanup

Preserve confirmed stages when a later stage fails. For a confirmed remote write and failed local persistence, report both outcomes and reconcile the current value. An automatic compensation could reactivate a key, move a lock or duplicate a routine. Keep remote compensation an explicit decision.

On unload, cancel queued work and pollers and drain owned writers before releasing lifecycle locks. On restart, recover necessary private metadata and reconcile current provider state before issuing further writes.

## 11. Security, permissions and privacy

Resolve provider permissions for the active session and installation. Require an authenticated and authorized HA administrator for interactive management. An automation write requires explicit enablement for its exact non-SMS action and installation and still checks provider permission. The branch implements this for the current public management catalog. A key-alias challenge during automation terminates as `intervention_required`; without an explicit response request the service raises a localized error. SMS delivery and verification belong to the separate interactive flow. Resolve resources through local opaque references and provider-scoped snapshots.

A protected challenge has an intent, resource, session, expiry and single-use rules. Treat passwords, PINs, keywords, OTPs, tokens, contact details, serials and location as private. Store any required durable secret with restrictive permissions. Discard codes and temporary authorization material when a flow ends.

## 12. Observability and operations

Measure admission, request count, duration, result, discard, cooldown, cancellation and reconciliation using local codes. Keep raw provider bodies out of telemetry. The current management adapter waits at least five seconds between its requests, allows up to twelve status polls and uses a 65-second operation deadline. Those are integration budgets. A five-minute metadata TTL remains a design proposal for other capabilities.

Keep HTTP admission free during local waits. Defer background work during security commands where the existing gate permits. An already-submitted panel operation may continue remotely and delay another operation.

For app parity, compare the same operation in HA and the official client when the account, device, session state and initial setting are comparable. Record provider acknowledgement, confirmed result, total user-visible time and request count separately. Investigate avoidable HA round trips while keeping the existing backoff and polling fallback. Report the measured samples and conditions.

## 13. Compatibility, migration, rollout and rollback

Roll out by panel and resource, beginning with reads, then explicit manual writes and any separately reviewed automation. Preserve UUIDs, FCM registration, credentials, existing entity targets and options. Disabling management ends in-scope polling or operation admission where appropriate. Code rollback does not revert previously committed provider changes.

## 14. Testing strategy and numeric budget

The first management slices have synthetic provider tests and HA adapter tests. The recorded `8e7ad5f` run passed 1,990 tests and reached 100% executable line and branch coverage in the management client and key-rename policy. The project still uses scoped coverage floors.

For the remaining shared behavior, plan at least 30 distinct cases across permissions and scope (8), ordering and generations (8), cancellation and restart (6), admission and cooldown (4), and privacy (4). Use deterministic clocks, simulated HTTP and two-entry fixtures. Keep CI offline and require complete line and branch coverage of new critical policies and mutation builders.

Add a presentation and automation matrix for panel/device action parity, installation selection, denied or unknown capabilities, and opt-in per-action behavior. Include a provider surprise challenge during automation and verify that no SMS is sent.

## 15. Documentation and discoverability

Keep the [catalog](CATALOG.md), the action guide and the dated implementation report aligned with the capability SDDs. Document defaults, required permissions and synthetic example values. Label implementation, published delivery and household validation separately.

## 16. Acceptance scenarios

| Requirement | Given / When / Then |
|---|---|
| APP-1 | Unknown or insufficient entitlement rejects a write before HTTP |
| APP-2 | Starting an entry with management disabled uses existing startup traffic only |
| APP-3 | An unknown action or foreign resource fails validation |
| APP-4 | Operations for the same installation serialize and share cooldown without crossing account boundaries |
| APP-5 | Restart after an ambiguous write reconciles without resending the operation |
| APP-6 | A valid sign-in still prompts for the action-specific verification when required |
| APP-7 | Public projections and diagnostics omit private fields from the response |
| APP-8 | Unload cancels pending operations and keeps writer ownership until cleanup finishes |
| APP-9 | The same supported device change from the panel and device page uses the same typed operation and result, with entry isolation |
| APP-10 | An eligible configured automation can write without SMS. An unlisted or challenged change terminates before SMS delivery or continuation |

## 17. Requirements traceability

| Requirements | Code or proposed ownership | Verification |
|---|---|---|
| APP-1–3, APP-7 | Management context, request validation and HA actions | `test_management_client.py` and `test_management_services.py` |
| APP-4–5 | Coordinator, provider request gate and management client | `test_provider_request_gate.py`, `test_notification_state_epochs.py` and management tests |
| APP-6 | Key-rename policy and private reconfiguration. Additional protected flows remain in design | `test_management_client.py` and `test_management_services.py` |
| APP-8 | Entry lifecycle and coordinator | `test_ha_lifecycle.py` and operation-specific cancellation or restart tests |
| APP-9 | Administrator panel, native device adapters, shared device results and embedded private key-alias REST forms | Synthetic HA/native/controller and desktop/mobile acceptance. Household read-only rollout and embedded key-form open and cancel verified. Household in-panel SMS and save, broader families, other protected forms, writable-target eligibility and open-tab latest-timestamp acceptance pending |
| APP-10 | `management_access.py`, coordinator, HA services and options form | `test_management_access.py`, `test_management_services.py`, `test_config_flow_options_reauth.py`; synthetic opt-in, scope, revocation, challenge, privacy and unload cases |

## 18. Implementation or maintenance sequence

Establish the contract for the panel and role. Model and test the policy with fakes, then add the fixed provider adapter and HA presentation. Validate reads first. Use a permitted reversible write to close each available live acceptance case. Review rollback before release.

## 19. Definition of Done

- [ ] Supported panel and role combinations have verified permissions and confirmation.
- [ ] Operational budgets, cooldown and command ordering have evidence.
- [ ] Tests cover accounting, isolation, architecture, privacy and lifecycle.
- [ ] Migration, rollback and user documentation have been reviewed.
- [ ] The catalog records published, branch and household evidence accurately.

## 20. References and decisions

[Dependency direction](../docs/adr/0001-core-and-adapter-dependencies.md) · [Specification standard](README.md) · [Initial management implementation](../docs/technical/2026-12-01-app-management-implementation.md)

Owner decisions on 2026-12-02 establish the My Verisure panel and relevant device controls, SMS when Verisure requires it for the action, automation limited to reads, notices and explicitly enabled non-SMS changes, and interactive sensitive account changes after validation of each official flow.

The [physical-device panel increment](../docs/technical/2026-12-02-device-panel.md) supplies a bundled, pinned ha-ui consumer and native text/switch/button adapters. Both route through the existing services and result model. Complete synthetic verification does not close broader APP-9 or household acceptance.

The [corrected household panel rollout](../docs/validation/2026-12-02-device-panel-ha.md) verifies native options, the scoped read-only panel, paired program reads and restored disabled management with empty automatic grants. Thirteen read buttons preserve the earlier 28 entity identities and bring the total to 41 entities on the same 22 devices. Live writable targets, inline-key-form household acceptance, other protected forms, remaining panel families and comparable official-app timing remain open. Latest-timestamp refresh between already-open tabs was not proven by this household sample.
