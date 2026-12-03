# Verisure installation alias implementation plan

**Goal** Read and change the Verisure alias of the selected installation through the panel and from the installation device.

**Architecture** A typed application review binds the active service-90 owner installation, session, HA actor, current alias and a five-minute deadline. The paced provider adapter reads the alias independently before and after the write. The device link opens the same authenticated private panel interaction without renaming any HA registry objects.

1. Establish the official service, profile read, mutation fields and text limit. Deliver the shortest read that also checks installation identity.
2. Implement the review, one mutation at most, no-op detection, conflict and expiry handling and independent readback. Test the fixed wire, ambiguous and challenged outcomes, Unicode input and literal safe rendering.
3. Verify both entry points, no local-name changes and the compiled panel. Document the provider source, synthetic evidence and household gates, verify the package and publish toward `develop`.
