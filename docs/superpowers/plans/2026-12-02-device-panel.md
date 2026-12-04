# Device panel and native controls implementation plan

**Goal:** Deliver the four confirmed physical-device operations in a real administrator panel and HA device pages, using the existing catalog, services and shared observations. Continue broader APP-9 work separately; this slice does not implement new provider contracts or protected secret forms.

**Architecture:** HA adapters discover controls from the pure capability projection and route every execution through the existing authenticated services with the original HA context. Native text, switches and a read button share the coordinator result model. An entry-independent administrator panel serves a bundled, pinned `@vypdev/ha-ui` consumer, selects entries explicitly and performs catalog-only refreshes. The panel never sends credentials, SMS or Wi-Fi secrets through WebSocket.

**Execution:** Inline on the authorized feature branch; Python 3.14 / HA 2026.11.2, Node 24, pnpm 10.34.0. No subagents or household writes. Retain the last household rollback.

## Native adapters

- [x] Add failing HA tests for dynamic discovery, exact action/field parity, unknown/false/stale states, permission revocation, original context, automation denial, disabled/foreign registry targets and unload.
- [x] Add `management_entities.py` for shared discovery, current capability checks, observation projection and service forwarding. Add `text.py`, `switch.py` and the physical read button to `button.py`. Stable identities attach to existing opaque physical devices. Preserve existing entities, names and areas.
- [x] Discover from positive provider permission independently of the global management option; keep controls unavailable while disabled. Never perform discovery queries. Do not optimistically publish values.

## Rendered panel

- [x] Add an administrator-only `panel_custom` registration with HA-owned static paths, correct dependency declaration, idempotent component setup and no per-entry listeners/provider traffic.
- [x] Add reproducible `frontend/` sources, lockfile, build/check scripts and third-party notices. Use caller-owned tags extending ha-ui card/button classes; preserve other applications' registrations.
- [x] Render explicit installation selection, capability reasons, physical device cards, remote alias form, partial-mode controls, chime and on-demand mode read. Show current certainty/source/time separately from historical confirmation. Link to HA's existing protected reconfiguration surface without claiming inline secret-flow completion.
- [x] Prevent duplicate submission, target switching while a command is pending, stale selection responses and automatic mutation retries. Local catalog refresh does not query Verisure. Disconnect clears timers and ignores late replies. Keep fixed safe errors without raw response text.
- [x] Test controller behavior with Node's native runner; visually verify the compiled product consumer on desktop/mobile and keyboard using synthetic HA transport. No private captures.

## Verification and delivery

- [x] Add frontend reproducibility/tests to CI and required bundle/notices/native adapters to distribution validation. Run focused red/green, full HA suite, type/lint/architecture/docs/dependencies/distribution and contextual coverage. Preserve complete coverage for existing critical policies.
- [x] Update English catalog/SDDs/user guide and a dated report separating synthetic product UI evidence, published source and household deployment. Screenshot evidence from the owner identifies an outdoor weather card, not interior telemetry; retain no locality or private screenshot.
- [ ] Commit and push a reviewable PR toward `develop`, verify CI on its exact head. Prepare the deployment and rollback concretely before any new installation approval. Do not close APP-9, the delivery or the persistent goal before outstanding protected flows and household acceptance are met.

Household checkpoint: corrected source `8ddd3f0` has seven successful exact-head checks, verified 188-file deployment, restored native options, two separated program reads and final management/grant restoration. See the [household report](../../validation/2026-12-02-device-panel-ha.md). The last checklist item remains open for broader APP-9/private forms and unverified live-write/open-tab cases; this checkpoint does not close that delivery or the persistent goal.
