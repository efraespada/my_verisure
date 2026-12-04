# Personal protection and native device services

- Status: Draft
- Date: 2026-11-24
- Catalog capability ID: personal-protection-and-native-services
- Delivery: Conéctame reminder management and a private installation service-status read are available in the management branch. Personal services and native geofencing remain in research
- Last verified: 2026-12-04, official Conéctame source and isolated status-read acceptance
- Owners: My Verisure maintainers
- Scope: Conéctame, Guardian, accompaniment, family and wearable services, mobile preferences and dependencies
- Required review gates: behavior, architecture, testing, documentation, security/operations
- Open decisions blocking readiness: Authorized SDK or remote transport, service license, per-person consent, location freshness and native platform requirements

## 1. Executive summary

Expose authorized personal service data where a legitimate provider contract and meaningful HA presentation exist. Keep personal scope separate from the alarm installation. Keep emergency operation in the official service.

## 2. Problem, current behavior and evidence

Conéctame appeared in the native settings. The audit identified native bridges for unprotected-home services, Guardian, accompaniment, families, crash detection, local device permissions and biometrics. These describe client capabilities. Service entitlements and Linux transport remain to be verified. The management branch's `protect_me` reminder list and rename cover scheduling only. [App capability audit](../docs/technical/2026-11-24-app-capability-audit.md) · [Provider routines](provider-routines-and-schedules.md)

Verisure Web App service 82 has a separate installation status in
`xSGetUnprotectedHomeConf`. The private panel and installation card can request
that value without supplying a mobile UUID. They display Enabled, Pending,
Disabled or Unknown with the HA receipt time. The consent used to authorize
live location and enrol a phone belongs to the provider's mobile workflow.
[Conéctame status evidence](../docs/validation/2026-12-04-conectame-service-status.md)

## 3. Actors, surfaces and terminology

Distinguish installation, account, protected person, family circle and device. An unprotected-home reminder describes a condition rather than a command. An account or person event has its own scope, even if the integration also manages a household alarm.

## 4. Goals, non-goals and fixed invariants

- NATIVE-1. Read authorized Conéctame configuration and state when supported. Geofencing activation needs an explicit supported action and permissions.
- NATIVE-2. Make voluntary presence and location opt-in per person. Verify source and freshness.
- NATIVE-3. Keep SOS, countdown, accompaniment, panic and crash response in official emergency services.
- NATIVE-4. Require verified platform or hardware support for Bluetooth, Wi-Fi scanning, wearables, activity, biometrics and other mobile features.
- NATIVE-5. Use HA equivalents for local voice, confirmation and display when useful. Preserve phone preferences and consent.
- NATIVE-6. Scope service licenses, accounts and tokens independently from alarm authentication.
- NATIVE-7. Project only safe event metadata in its known scope. Preserve unassigned account or person events.
- NATIVE-8. Stop access and expire data when consent, freshness or service support is lost. Restoration never re-enables service privileges.

## 5. Current versus intended journey

```mermaid
flowchart LR
    A[Identify person or account service] --> B[Check entitlement and consent]
    B --> C[Obtain a supported read or safe event]
    C --> D[Show scoped state and freshness]
    B --> E[Use official service if mobile-dependent]
```

Start with service metadata and permitted observations. Design each personal workflow by its consent and platform requirements. Keep emergency hand-off and activation criteria specific to the official product.

## 6. Functional behavior and state model

| Area | Candidate contract and scope |
|---|---|
| Conéctame | `xSGetUnprotectedHomeConf(numinst)` projects the installation's service `status` only. Mobile enrolment, legal acceptance, device settings, geofence details and activation require the appropriate official transport and consent |
| Guardian and accompaniment | `mkGuardian`, `mkAccompanying`, `redButton` and `walkWithMe`. Evaluate consented observation only |
| Families and wearables | `Families*` operations and the family bridge. Scope members, devices, roles, invitations, places and entry/exit notices separately |
| Crash and activity | `CarCrash` and mobile permissions depend on real hardware data |
| Voice, appearance and confirmation | Native TTS, confirmation, BASIC and appearance preferences may have local HA equivalents |
| Session and biometrics | Use the existing HA authentication contract. Native biometric enrollment stays with the phone |
| Sharing and support | Prompt the user to use official chat, calls, telemedicine or sharing where required |

Locations need identified person, source, permission, accuracy and age. Keep coordinates private. A request such as `xSSendFamiliesSilentPushesCircleLocations` causes device work and must not become routine location polling. Declined invitations and consent stay declined without an automatic retry.

## 7. User-facing configuration

Future personal services default to disabled. Allow voluntary presence or event views only after verifying consent and scope. Show explicit opt-out and stale behavior. Keep unrelated app settings and hardware permissions in their native controls.

## 8. Clean Architecture design

Propose separate personal service, consent and observation ports. Provider and platform adapters own transport and account scope. HA binds an eligible observation to an explicitly selected person or account. Keep SDK capabilities separate from the core alarm and notification models.

The Conéctame installation-status read uses one fixed provider query under the
shared request gate. It requires opt-in installation management, a current HA
administrator, Verisure owner scope and active visible service 82. The provider
session, installation and caller are rechecked before dispatch and after the
response. The native link opens the same explicit read as the panel. The result
travels over authenticated HTTP with `Cache-Control: no-store`; the panel
clears it on scope loss, navigation, hide or five-minute expiry.

## 9. UI/UX and content contract

Show “Permission required”, “Location unavailable”, “Last verified at”, “Mobile device required” and “Open official service” where applicable. Clearly distinguish a provider reminder from active protection and an account event from an installation event.

## 10. Failure, recovery and cleanup

When permission is revoked or the SDK becomes unavailable, stop reads and age out retained observations. Keep the provider's source time. Unload must not cancel a real trip, emergency, invitation or service. Clean up only local consumers and temporary state.

## 11. Security, permissions and privacy

Treat location, phones, invites and person tokens as private. Ownership of an installation does not confer rights to another person's services. Require authorization for presenting, exporting or sharing private data. Keep default presentation and diagnostics sanitized.

## 12. Observability and operations

Use bounded on-demand reads. Record safe availability and outcome codes. Preserve service-specific and origin-wide cooldowns. Simulate all emergencies and unavailable SDK cases in tests.

## 13. Compatibility, migration, rollout and rollback

Add capabilities by verified platform and service without affecting existing alarm, photos, FCM and entity identities. Removing a local projection leaves remote consent, registration and subscriptions unchanged.

## 14. Testing strategy and numeric budget

Plan at least 32 cases across eight risk groups. Include wrong person or service, stale location, unsupported SDK, revoked consent, unscoped events, declined invitations, restart and isolation from alarm commands.

## 15. Documentation and discoverability

Document which service or device is needed, the supported data and consent model, local equivalents and official hand-off. [Capability catalog](CATALOG.md)

## 16. Acceptance scenarios

| Requirement | Given / When / Then |
|---|---|
| NATIVE-1 | Discovering Conéctame sends no location permission or activation request |
| NATIVE-2 | An alarm mode change yields no presence inference |
| NATIVE-3 | Receiving an account notice sends no emergency action or call |
| NATIVE-4 | A mobile-only bridge is shown as requiring the mobile app |
| NATIVE-5 | Changing an HA presentation option preserves native preferences |
| NATIVE-6 | An alarm token grants no family or personal service access |
| NATIVE-7 | A person event without installation scope never updates a panel |
| NATIVE-8 | Withdrawing consent stops tracking and restart does not re-enroll |

## 17. Requirements traceability

| Requirements | Ownership and evidence |
|---|---|
| NATIVE-1 | Routine tests cover reminder access. Private status tests cover a minimal installation query, role and consent boundaries, provider errors, races and result expiry. Geofencing needs a separate contract and acceptance |
| NATIVE-2–8 | Proposed consent, personal event and platform policies with §14 and §16 validation |

## 18. Implementation or maintenance sequence

Validate the Conéctame status against a live eligible installation and compare its elapsed read time with the official view. Review per-person consent before exposing other service observations. Keep mobile-dependent and emergency actions in their established user journeys.

## 19. Definition of Done

- [ ] Every projected service has verified entitlement, scope and trustworthy freshness.
- [ ] Consent, expiry, revoke and unsupported platform cases are covered.
- [ ] Public state and diagnostics remain private by default.
- [ ] Official hand-offs, migrations and feature limits are documented.

## 20. References and decisions

[Official Guardian and family services](https://www.verisure.es/cliente/servicios) · [Official emergency protocol](https://www.verisure.es/cliente/protocolo-emergencia) · [Official system configuration](https://www.verisure.es/cliente/configuracion-sistema) · [Protected administration](protected-account-administration.md)
