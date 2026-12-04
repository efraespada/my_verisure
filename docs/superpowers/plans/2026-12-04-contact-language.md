# Installation contact language implementation plan

**Goal** Read and change the installation's Verisure contact language through a shared panel and installation-device workflow.

**Architecture** The application validates a bounded provider language roster and consumes a single-use review bound to the current session, installation, HA administrator and five-minute deadline. The adapter uses the existing serialized, paced wire for preflight, one update and independent readback. The native button opens the same private panel as direct navigation.

1. Verify the official installation profile role, request fields, language-choice source, optional operator and acknowledgement behavior. Exclude phones, email and personal-service workspaces.
2. Implement the typed roster, review, fixed query and strictly scoped mutation. Re-read just before writing, skip a no-op, re-read after acknowledgement and terminate on challenge or uncertainty.
3. Connect the private panel and native entry point. Test permission revocation, altered choice rosters, lease expiry and use by a different administrator, concurrency, protected outcomes and recovery. Verify the compiled controls with invented choices.
4. Update English specifications and validation, run full contract and compatibility gates, and publish the candidate and rollback evidence toward `develop`.
