# Review and update installation-wide reader quick locking

**Goal** — Give the owner the same closing-without-authentication setting in the My Verisure panel and the linked installation and VK device cards.

**Architecture** — Read the existing filtered roster once. Make the whole-roster update available after an exact, complete observation and explicit confirmation. Bind the review to the HA browser refresh token, provider session, installation, reader identities and values. Recheck the roster before saving, check the operation status and independently read back all readers.

- [x] Record the official install-wide packet, zone formatting and status contract.
- [x] Implement the request constructor, single-use lease, guarded transport and independent readback.
- [x] Verify the private panel and native-device access, including recovery and permission loss.
- [x] Update the English SDD and catalog and verify the draft package.
