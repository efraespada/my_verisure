# Physical device inventory and HA device registry

- Status: Draft
- Date: 2026-11-24
- Catalog capability ID: physical-device-inventory
- Delivery: Physical device registration implemented on the management branch and verified in the household
- Last verified: 2026-12-02, 22 devices and 28 entities preserved after the protected-alias build deployment
- Owners: My Verisure maintainers
- Scope: Physical device families, identity, names, HA registry, diagnostics and migration
- Required review gates: behavior, architecture, testing, documentation, security/operations
- Open decisions blocking readiness: Authoritative identity for additional families, replacement/removal evidence and preserving device automation targets when moving entities

## 1. Executive summary

Create an HA device for every unambiguously identified physical resource. Preserve existing hub and entity targets and show only independently supported controls and observations.

## 2. Problem, current behavior and evidence

`v1.1.0` associates alarm and camera entities with the installation hub. The development branch uses the existing detailed list to add physical devices under that hub. The household deployment changed the registry from one hub to 22 devices and preserved 28 entities. Existing camera entities continue to use their prior association. [Household deployment](../docs/validation/2026-12-01-installation-management-ha.md)

The native review covered panel, reader, siren, contact and perimeter devices. The web review and owner screenshots covered photo detectors. Some devices shared aliases. The [screen audit](../docs/technical/2026-11-24-configuration-screen-audit.md) records the observed controls per family.

## 3. Actors, surfaces and terminology

Installation, logical hub, physical panel, physical device, entity, capability and observation are distinct. A Verisure alias is the provider's label. The HA user name, area, labels and entity names are local preferences.

## 4. Goals, non-goals and fixed invariants

- INV-1. Register all unambiguous physical devices, including inactive devices and devices without `remoteUse` or entities.
- INV-2. Resolve a stable, opaque identity within the installation and family. Keep hierarchy consistent and isolate entries with repeated aliases or codes.
- INV-3. Preserve verified type, model and status. Represent unknown families generically.
- INV-4. Associate photos, settings and diagnostics with the right device. Require data sources for live opening, motion, battery level, audio and connectivity.
- INV-5. Treat remote rename as a confirmed action. Preserve local naming, areas and labels through refresh.
- INV-6. Reconcile idempotently and retain known devices on partial lists and provider errors. Require authoritative evidence and a reviewed policy for removal.
- INV-7. Preserve the hub, `entity_id`, `unique_id`, history and existing device targets. Verify device automation compatibility before reassociation.
- INV-8. Keep raw identifiers, serials, location and media paths out of public entity data. Check entry and target for private reads and writes.

Physical pairing, remote removal and purchases follow their own journeys. Keys and members of personal services use separate contracts.

## 5. Current versus intended journey

```mermaid
flowchart LR
    A[Installation inventory] --> B[Validate identity and coverage]
    B --> C[Reconcile device records]
    C --> D[Attach verified capabilities]
    B --> E[Retain known records on partial data]
```

The adapter creates or updates stable device records from the existing snapshot. Future controls and entity reassociation depend on field-level evidence and migration rules.

## 6. Functional behavior and state model

| Family | Device presentation | Capability conditions |
|---|---|---|
| Panel | Installation hub or physical child as identified | Panel-specific delays, network and diagnostics |
| Photo detector | Physical record and existing camera entity | Explicit photo and supported day/night participation |
| ShockSensor/contact | Physical record with available metadata | Supported day/night and chime. Live contact telemetry requires its own data source |
| Perimeter | Physical record and photo capability where present | Maintain the fixed exterior participation when reported |
| Reader | Physical record and alias | Specific model and verification are required for PIN or flags |
| Siren | Physical record and alias | An actuable entity requires its own proven contract |
| Unknown family | Generic record when identity is valid | Add controls only as supported |

The `xSDeviceList` documents vary in type, alias, identity and configuration fields. Use the existing authoritative detailed snapshot for inventory. Track known, stale, unknown, missing from a partial list and confirmed removed as distinct outcomes. Require replacement evidence when a hardware code reappears for a different device.

## 7. User-facing configuration

Find records under **Settings → Devices & services → My Verisure → Devices**. Inventory registration uses normal discovery. Administrative writes require opt-in and permission. Remote naming is currently an action. The intended My Verisure panel links to the device page, where verified device-specific settings are available through the same action and permission policies.

## 8. Clean Architecture design

`core/application/device_inventory.py` owns normalized resource identity. The HA `device_inventory.py` reconciles registry records and links them to the hub. `integration.py` starts tracking and `device.py` owns the existing hub setup. Reuse the coordinator snapshot. Verify the HA registry's `via_device_id`, local `name_by_user` and device automation targets before changing associations. Keep registry types, HTTP, GraphQL and filesystem operations outside pure inventory policy.

## 9. UI/UX and content contract

Distinguish “Name in Verisure” from “Name in Home Assistant”. Show pending, confirmed or unconfirmed remote edits clearly. A device without a telemetry source can show “Registered. Live state unavailable.” Add descriptions, health and age only from supported fields.

## 10. Failure, recovery and cleanup

Retain previous records and show stale observations after a failed or partial read. Retry local registration idempotently. Pause configuration for ambiguous identities. Unload must remove listeners and stop registry writes. A discovery error has no remote effect.

## 11. Security, permissions and privacy

Use opaque device registry identifiers scoped to the entry and installation. Expose allowed aliases and metadata. Resolve administrator actions from the selected registry target and current provider capabilities. Keep private identifiers out of public attributes.

## 12. Observability and operations

Track valid, ambiguous, missing and newly registered records without logging raw identifiers. Avoid provider requests per device during registry reconciliation. Continue routine polling at the entry's interval.

## 13. Compatibility, migration, rollout and rollback

Preserve prior alarm and camera device associations until migration can verify existing device automations and `device_id` targets. Keep local area, names and labels across reload and rename. Validate multi-installation cases, late discovery, missing lists and rollback compatibility.

## 14. Testing strategy and numeric budget

Current inventory tests cover duplicate labels, initial and late discovery, entry isolation, ambiguous rows, partial snapshots and preservation of user customizations. The planned 32-case matrix covers eight risk groups including partial snapshots, ambiguous identity and replacement, unknown families, absent telemetry, separate names, removal and restart, target migration and privacy. Include inactive records and `remoteUse` false or null. Use synthetic inventory in CI.

## 15. Documentation and discoverability

Document supported families and the difference between registry presence, configurable functions and live telemetry. [Management guide](../docs/user-guide/installation-management.md) · [Capability catalog](CATALOG.md)

## 16. Acceptance scenarios

| Requirement | Given / When / Then |
|---|---|
| INV-1 | A valid inventory includes inactive and non-camera devices, and each gets a record |
| INV-2 | Reused aliases and device codes remain distinct across installations |
| INV-3 | A new family with missing model data gets a generic record |
| INV-4 | A contact with only participation settings exposes only those verified capabilities |
| INV-5 | Remote rename preserves local labels, names and area |
| INV-6 | A partial response retains known devices and an idempotent retry leaves a single record |
| INV-7 | Migration preserves existing camera and alarm entity and device automation targets |
| INV-8 | Public projections and errors omit raw provider identifiers |

## 17. Requirements traceability

| Requirements | Ownership and evidence |
|---|---|
| INV-1–3, INV-5–6, INV-8 | Inventory policy and HA registry adapter. See `test_physical_device_inventory.py` and the household receipt |
| INV-4, INV-7 | Existing camera/device adapters and registry migration. Further per-family telemetry and device target checks remain in scope |

## 18. Implementation or maintenance sequence

Keep the deployed inventory verified. Confirm a reversible remote alias and extend diagnostics from observed per-family fields. Design and test device-target migration before moving existing entities.

## 19. Definition of Done

- [ ] Each supported family has evidence for identity and supported controls.
- [ ] Partial inventory and ambiguous replacements have deterministic behavior.
- [ ] Entity history, local customization and device automations survive migration and rollback.
- [ ] Documentation states the source and uncertainty of each field.

## 20. References and decisions

[Installation and camera identity baseline](installation-cameras-and-entity-identity.md) · [Shared management foundation](app-management-foundation.md) · [Configuration screen audit](../docs/technical/2026-11-24-configuration-screen-audit.md) · [HA device registry](https://contributors.home-assistant.io/core/integrations/device-registry/) · [Pinned registry implementation](https://github.com/home-assistant/core/blob/2026.11.2/homeassistant/helpers/device_registry.py)
