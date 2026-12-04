# Installation action plan overview implementation plan

**Goal** Add an on-demand private overview of the installation's general and vacation action plans in the panel and from the installation device.

**Architecture** The application scopes a fixed private read to service 45 and projects only installation plan metadata. The provider adapter uses the existing paced management session. The HA HTTP view and device link reuse private installation admission, and the panel reuses its short-lived in-memory read controller.

1. Confirm the installation workspace selector and IDs in the pinned app assets. Keep personal protection and contact data outside the provider selection.
2. Add the typed scope and projection, the exact GraphQL query and entry-owned coordinator admission. Test explicit absence, invalid and duplicate records, one request, a paused provider, changed authority, and challenge intervention.
3. Add the shared panel and installation-device entry points. Test the compiled panel with an invented plan, absent dates and a permission failure. Keep the roster uncacheable and omit identifiers from the view.
4. Record public-source and synthetic evidence separately from household acceptance. Run coverage gates, artifact installation and rollback checks, and publish the reviewed source candidate toward `develop`.
