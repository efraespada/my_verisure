# Historical Activity detection overlays

**Goal** — Give an administrator an explicit Activity option for viewing the reported detections on an eligible historical still.

**Architecture** — Extend the existing Activity thumbnail selection and private REST response. Service 529 authorizes one optional metadata query after image verification. The application policy verifies signal and zone, uses the first image result, and projects bounded image-relative rectangles.

- [x] Record the official request sequence, status and first-image selection.
- [x] Implement service-scoped metadata, distinct fallback outcomes and exact-route tests. Keep the text and default picture routes compatible.
- [x] Add an explicit panel control, bounded overlay rendering and permission-loss cleanup. Reuse the native installation link.
- [x] Verify covered policy, compiled behavior, package and rollback, and document household limits.

The draft's hosted checks are tracked in [PR #12](https://github.com/efraespada/my_verisure/pull/12).
