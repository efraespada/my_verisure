# Embedded key-alias frontend rollout

Date: 2026-12-02. Source: `d0a9d0065830a05ae2942035402a31c39ba383a7`.
HA Core: `2026.11.3`. This is deployment and disabled-gate evidence, not a new
alias change, SMS cycle or private-list acceptance.

## Verified update

The exact source archive SHA256 was
`1375d16bc755bca9b580d41b483788ab41735080088986fed4472f512e32fbbb`.
The staged 188 runtime files differed from the active `8ddd3f0` installation
only in `frontend/panel.js` and `frontend/version.json`; the other 186 matched.
The previous frontend was backed up in a private HA stage. Each incoming file
was renamed into place, with rollback on failed verification. All 188 active
runtime checksums then matched `d0a9d00`. No Core restart was needed; Python
runtime code and its loaded policies were identical.

The served bundle SHA256 is
`e8c6c205db877ebb6b7038c58140fd362a0481e0da9ff45938d820c1a546ff2a`.
HA's existing registered module URL can retain its prior version query until
the next normal Core registration; static files were updated and the panel was
opened in a fresh document. A later enabled-form observation is still required
to establish the private action path in the household browser.

## Final observations

- The panel loaded with one explicit installation choice. It displayed disabled
  management and offered no key-rename action.
- The native Configure button still opened options. The management checkbox was
  unchecked. Keyboard Enter opened that dialog when a pointer click had no effect.
- Persisted non-secret options matched the pre-update projection: management
  false, empty automation grants, push true and a ten-minute poll interval.
- The registry retained 22 devices and 41 entities. The update changed no registry
  metadata; the earlier [program-read rollout](2026-12-02-device-panel-ha.md)
  remains the hash-based identity/customization evidence.
- A final 2,000-line Core sample contained 97 My Verisure lines, zero My Verisure
  error/critical entries and zero provider pause signals. Only aggregate counts
  were retained; no private logs or screenshots were exported.

No manual provider query, alias save, SMS, alarm, camera or lock operation was
performed. Normal push and fallback polling remained enabled. The prior
`8ddd3f0` installable archive and the known-good household code rollback remain
available.

## Pending private acceptance

An explicit owner approval request is pending for temporary management enablement,
loading the embedded key list and cancelling without submitting an alias or SMS,
then disabling management again. The option remains false while awaiting that
answer. The earlier [native private alias cycle](2026-12-02-protected-key-alias-ha.md)
remains the real acknowledged-SMS/write/readback evidence. Do not present this
rollout as another successful alias cycle or close broader APP-9.
