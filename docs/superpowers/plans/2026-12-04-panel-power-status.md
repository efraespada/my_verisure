# Verisure panel power status implementation plan

**Goal** — Display reported panel power in the administrator dashboard and through the installation card using the alarm poll that already runs.

**Architecture** — Select `powerStatus` in the existing `xSStatus` request. Translate the official codes and timestamp the HTTP receipt. Publish the observation only after the existing installation generation and session checks. Keep the receipt out of the persisted snapshot and retain its original time through alarm commands.

**Verification** — Check native and fallback reads, the scope and expiry policy, command isolation, source and recovery paths, and synthetic HA and browser behavior.

- [x] Extend the existing status adapter and cover unknown, malformed and all four known codes without adding a provider request or changing alarm defaults.
- [x] Add the administrator display to the panel and native installation card. Bind it to service 97 and an active owner session. Derive expiry from one configured polling interval and a one-minute grace period.
- [x] Verify and document the new behavior in the English SDD and catalog with public, synthetic and household evidence identified separately.
