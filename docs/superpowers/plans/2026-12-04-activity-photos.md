# Historical Activity photo implementation plan

**Goal** — Open a reported photo from its existing event in the private My Verisure Activity view.

**Architecture** — Keep the provider signal and detector with the confirmed, renewable page collection and its original deadline. Resolve a current selection through an authenticated HA endpoint and use the exact historical thumbnail operation.

- [x] Inspect and document the official thumbnail selection and the boundary with Media Platform and detection metadata.
- [x] Implement page-owned photo selections, duplicate handling, and a single bounded historical read for the original detector and signal. Sanitize each JPEG or PNG before delivery.
- [x] Share the Activity view with the native installation link. Require an explicit selection and clear image bytes on a new selection, expiry, failure, navigation or loss of grant.
- [x] Verify image identity, bounds, privacy and competing reads with synthetic data. Update the English SDDs and catalog and verify the package and rollback.

The draft's hosted checks are tracked in [PR #12](https://github.com/efraespada/my_verisure/pull/12).
