# Report detections on historical Smart Notifications photos

**Goal** — Open a reviewed Smart Notifications gallery with optional detection overlays.

**Architecture** — Reuse the current browser-bound incident gallery. When service 529 is granted and detections are requested, query metadata with the existing media identity and verify its echo. Pair bounded frames by the verified official order and use the shared geometry policy.

- [x] Record the official identifier, entitlement and frame pairing.
- [x] Add independent metadata to the scoped gallery read and preserve plain images on a recoverable metadata failure.
- [x] Use the shared overlay renderer in the panel. Verify image alignment, attribution, revocation and fallback.
- [x] Update the English SDDs and catalog, and verify the package and rollback.

[Draft review into develop](https://github.com/efraespada/my_verisure/pull/12)
