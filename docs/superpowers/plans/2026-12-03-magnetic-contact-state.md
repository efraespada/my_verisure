# Magnetic contact states in Home Assistant

**Goal** — One explicit Home Status read updates the reported open, closed and
unknown states for identifiable MG/MR contacts in the device cards and panel.

**Architecture** — The application projects the current physical inventory to
unambiguous official zone addresses. A fixed management query reads the contact
projection in one paced request. The entry owns a volatile scoped snapshot
consumed by the panel and native entities.

**Tools** — Home Assistant Core 2026.11.2, Python, pytest, Node and ha-ui.

## Contract and scope

- [x] Record the public Home Status service, MG/MR types, zone construction,
  open/closed enum and the timestamp source. Keep arm state, battery, RF and
  unrelated DSR fields out of this contract.
- [x] Verify ASCII contact-code normalization, existing HA references, collision
  handling and omitted, duplicate, malformed and unknown observations in the
  pure policy. Preserve the reported timestamp without interpreting it as the
  read time.
- [x] Add the fixed installation-scoped query to the paced management adapter.
  Bind successful publication to the same entry, inventory, entitlement and
  session. Reject temporary provider challenges through existing intervention
  handling. Reuse the current inventory to avoid a list or category request.

## Surfaces and verification

- [x] Add one on-demand read and a scoped timestamped result to the installation
  catalog. Add compatible native contact sensors and read control. Clear
  transient observations on expiry, failure, unload or scope change.
- [x] Display the same observations in the private panel and on contact device
  cards. Add synthetic WebSocket/service, registry, expiry and frontend
  verification and verify the installable distribution.
- [x] Record public evidence, synthetic behavior and the remaining authenticated
  service, hardware and timing acceptance in the English SDD and catalog.
