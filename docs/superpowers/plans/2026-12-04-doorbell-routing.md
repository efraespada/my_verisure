# Doorbell routing implementation plan

**Goal** Show the installation's reported doorbell destinations in the panel and from compatible reader devices.

**Architecture** Use the last accepted inventory to admit active VK readers and identify VV keypad destinations. Project the installation-wide provider reply to opaque local references. Reuse the private HTTP, installation lock, panel lifecycle and native link discovery.

- [x] Assert service, reader, session and keypad admission and exact parsing in the application policy tests.
- [x] Admit the minimized `xSGetDoorbellConfig` read under the existing entry lock and provider pacing. Test the actual HTTP and native entry points for stale context, failures, privacy and competing reads.
- [x] Show reported, unreported and unresolved destinations in the panel and validate expiry and scope loss. Verify one request on explicit action and zero on navigation.
- [x] Update SET-4, the catalog and the English validation evidence. Run the full tests, coverage and package checks and prepare the reviewed slice toward `develop`.
