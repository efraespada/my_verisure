# Capability catalog

[Catalog data](catalog.json) follows schema version 1. This page records delivery and evidence as of 2026-12-02. The five baselines describe released behavior. The eleven expansion SDDs remain **Draft** at capability level while individual slices progress from research through implementation and live verification.

## Released capabilities

`v1.1.0` is the latest tagged release in the recorded GitHub check. It includes the following baselines.

| ID | Specification | Verified | Remaining acceptance |
|---|---|---|---|
| `native-authentication` | [Native authentication and session lifecycle](native-authentication-and-session-lifecycle.md) | 2026-11-23 | Future provider profile compatibility and maintainer review |
| `alarm-commands-and-state` | [Alarm modes and provider confirmation](alarm-modes-and-confirmation.md) | 2026-11-23 | Wider compound recovery and owner-reserved interior-total testing |
| `installation-and-camera-data` | [Installation data, camera snapshots and stable HA identity](installation-cameras-and-entity-identity.md) | 2026-11-23 | Additional camera families and image freshness |
| `linux-push-photo-completion` | [Linux push reception and photo completion](linux-push-photo-completion.md) | 2026-11-23 | Additional camera and Android coverage and rejection causes |
| `notification-observability-and-automation` | [Notification observability and automation](notification-observability-and-automation.md) | 2026-11-23 | Actual non-photo delivery by category and entitlement |

Published live evidence includes exterior, night with perimeter, disarming and photo completion by FCM and fallback polling. The owner reserved the interior-total test. [Alarm evidence](../docs/validation/2026-11-22-live-verisure.md) · [Push evidence](../docs/validation/2026-11-23-notification-implementation.json)

## App capability expansion

The verified household runtime is `d0a9d00` on `feature/app-capability-implementation`, with 22 devices and 41 entities. The earlier 28 entity identities/customizations are preserved; 13 program-read buttons were added. The `8ddd3f0` panel/native reads remain verified. The later `d0a9d00` frontend-only update matches all 188 runtime files without a Core restart; disabled management and empty automatic grants are preserved. Private key-list/cancel acceptance awaits temporary-management approval. The earlier protected alias cycle at `64ec4f3` still supplies live SMS/write evidence from `8e7ad5f`: one active FAST key completed a temporary alias and restoration with independent fresh readbacks. The branch manifest remains `1.1.0`; use source checksums and commit identity to compare delivery. [Current frontend rollout](../docs/validation/2026-12-02-inline-key-alias-ha.md) · [Earlier panel/native reads](../docs/validation/2026-12-02-device-panel-ha.md) · [HA SMS validation](../docs/validation/2026-12-02-protected-key-alias-ha.md)

| Capability | Delivery and evidence | Remaining acceptance |
|---|---|---|
| [Shared management foundation](app-management-foundation.md) | Branch management gate, typed actions, shared admission, device registration and private reconfiguration. Panel catalog, shared observations, a compiled device panel and native controls have complete synthetic verification. Household corrected panel/native program reads and disabled management with empty grants are verified; household SMS alias cycle verified. Embedded key-alias REST forms have synthetic UI/HA acceptance | Remaining panel families and other protected forms, inline-key-form household acceptance, live device-write eligibility, open-tab latest-timestamp acceptance, live opted-in automation acceptance, coverage of further roles and writes |
| [Keys, remotes, users and access permissions](access-control-and-users.md) | Household key inventory and reversible FAST alias with two SMS challenges and independent readbacks. Partitioned user reads and embedded key-alias REST forms have synthetic coverage | Partitioned roster read, additional panels and roles, activation, tracking, assignment and user/permission management |
| [Physical device inventory and HA device registry](physical-device-inventory.md) | Registry and native program-read controls verified in the household with earlier entities preserved | Further diagnostics, live writable controls, additional hardware families and migration of camera/device targets |
| [Installation, panel, sensor and network settings](installation-and-device-settings.md) | Household FAST reads for contact modes, delays and SSID. Supported rename, chime, participation, delays and manual WPA2 writes implemented in the branch | Live writes, partitioned panel validation, more alias, sound, network and reader variants, supported suspension |
| [Provider routines, reminders and schedules](provider-routines-and-schedules.md) | Branch lists four sources and implements legacy notice preference and supported reminder rename. Household read and no-op verified | Changed-value readback, create/edit/disable/delete, calendars, vacation periods, hardware schedules and pet mode |
| [Activity, notification inbox and incidents](activity-inbox-and-incidents.md) | Published push and incident verification baseline. Historical activity, inbox and expanded reports in research | Bounded activity and counts, supported inbox transport, incident details and privacy |
| [Connected cameras, live video and media settings](connected-camera-media.md) | Published photo baseline. Reported cameras identified as Reolink devices under other HA integrations; Verisure connected media remains in research | Eligible Verisure/Arlo resource and entitlement, streaming lifecycle, codec, gallery, SD and settings |
| [Smart lock status, actions and settings](smart-lock-management.md) | Branch schedule listing. Reported lock identified as Nuki Smart Lock Ultra under Matter; Verisure lock support remains in research | Eligible Verisure resource and state read, then separately authorized confirmation of supported actions and configuration |
| [System health, Comfort, maintenance and battery replacement](system-health-and-maintenance.md) | Branch reads, thresholds, visit management and battery task/shipment reads. Matching household HA/native forecast-only reads; welcome-screen weather card verified. Branch panel indoor/weather cards have synthetic acceptance | Eligible indoor Comfort device, confirmed diagnostics, non-empty visit/shipment cases and interactive battery replacement |
| [Protected installation and account administration](protected-account-administration.md) | Household HA key alias and restoration with action-specific SMS; synthetic expiry, scope and recovery tests. Other protected operations in design | Validate action-specific verification for PIN, codewords, password and trusted devices, plus authorized plans, contact data and private documents |
| [Personal protection and native device services](personal-protection-and-native-services.md) | Branch Conéctame reminder list and rename. Native geofencing and personal services in research | Authorized transport, entitlements, consent and freshness for each service. Emergency workflows stay official |

## Owner decisions and validation sequence

- Deliver near-complete official app coverage where the provider contract is supported. Expose a My Verisure panel and relevant controls on device pages.
- Ask for SMS when Verisure requires it for that action. The interactive flow selects a masked phone, receives the code privately and verifies the exact change. Support sensitive account changes interactively after validating each official flow.
- Permit automations for reads, notices and explicitly enabled non-SMS changes. If a change requires SMS, leave it for the user to complete interactively.
- Preserve the completed household alias validation. The follow-up verified the legacy panel read and forecast-only Comfort responses. The owner confirmed the reported lock and cameras belong to other HA integrations. Eligible partitioned-panel, indoor Comfort, Verisure camera and Verisure lock targets remain acceptance gates. Continue independent panel, permission, automation and management work. [Hardware readiness](../docs/validation/2026-12-02-connected-hardware-readiness.md)
- Implement remaining access and schedule operations alongside private activity reads and validation of non-photo notices. Visit and battery end-to-end tests need an eligible case. Interior-total validation remains reserved for the owner. Space manual household operations by at least the 30 seconds used in prior tests, honor longer provider backoff and preserve polling fallback.

Review the [specification standard](README.md), [app audit](../docs/technical/2026-11-24-app-capability-audit.md), [screen coverage](../docs/technical/2026-11-24-configuration-screen-audit.md) and [implementation record](../docs/technical/2026-12-01-app-management-implementation.md) for traceable contracts and detailed limits.
