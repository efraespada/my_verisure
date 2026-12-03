# Installation contact verification status implementation plan

**Goal** Show the provider's recorded verification status for each installation contact channel in the same private view as the contact language.

**Architecture** The existing owner-scoped and paced communication query adds two status fields. The application projects only observed status codes and retains the language review independently. The panel and the native installation link share the private view and lifetime. No direct or pending destination value is needed to show the status.

1. Establish which status codes the official installation contact form interprets. Verify how its linked challenge and contact-write paths differ from the language operation.
2. Extend the minimized query, typed projection, private response and shared panel. Distinguish the two channels and preserve unknown values. Keep an invalid language catalogue from concealing valid statuses, and keep status changes out of a reviewed language baseline.
3. Test exact transport, privacy, no extra requests, expiry, failure and compiled usability. Check the package and isolated rollback before publishing through the existing PR.
