# Reported smart lock settings implementation plan

**Goal** — Read the door assistant and auto-lock settings for a selected Verisure lock from either Home Assistant surface.

**Architecture** — Reuse registered lock identities, the installation management guard and the paced private request adapter. Admit only the selected enabled HA device. Keep fields and receipts in an authenticated, uncacheable response.

## Application and provider boundary

- [x] Bind a settings scope to the current session, installation, service 519 and current registered lock roster in `core/application/smart_lock_settings.py`.
- [x] Define the selected-device Smartlock and Danalock settings queries in `core/api/management_queries.py`. Use the one-request partitioned read. For FAST/FSW, use one Danalock start query and poll its exact reference to completion under existing pacing and deadlines.
- [x] Match the response device to the authorized slot. Project the reported door assistant delay, auto-lock enablement and supported delay values. Allow the public installation-wide auto-lock fallback only for one unambiguous lock on an eligible partitioned panel.

## Home Assistant surfaces and verification

- [x] Expose the private endpoint with current HA admin session checks. The panel and the native installation and lock-device cards share the same workflow.
- [x] Exercise roster admission, state separation, identity mismatches, bounded polls, expiry, cancellation and authorization loss in Python and the panel model. Render the bundle on synthetic equipment.
- [x] Update the English SDD, catalog and public contract evidence. Verify the supported Core versions and build package. Track separately the authenticated household and hardware gates.
