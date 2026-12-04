# Connected camera inventory implementation plan

**Goal** Add verifiable connected camera discovery through the panel and from the installation device without starting native playback or setting operations.

**Architecture** A service-91 owner scope binds the exact session, installation and camera-type filter. The paced provider adapter issues one fixed metadata query. The application preserves family and per-camera capability evidence while excluding credentials and identifiers from the private HA projection. The panel and device link share admission and lifetime.

1. Establish the official camera type filters, metadata projection and settings routes. Record the two rename transports and missing native online proof.
2. Implement the minimal roster, independent family availability and bounded literal metadata. Exercise positive entitlement, duplicated or invalid identity, missing flags and redaction.
3. Connect the shared private status view. Verify a compiled panel with multiple invented families, unavailable data and challenge behavior. Run full package, coverage and review gates.
