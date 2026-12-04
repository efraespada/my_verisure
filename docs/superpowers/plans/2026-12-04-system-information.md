# Verisure system information implementation plan

**Goal** — Show the officially reported panel type, version and installation date in the My Verisure panel and installation card.

**Architecture** — Check the service-94 installation grant through the existing private management scope. Send one paced query for the three display fields. Keep the provider's civil date and panel labels as bounded text and distinguish unknown fields.

**Verification** — Check the exact packet, shared native and panel permission rules, malformed and partial data, contention, verification, expiry and scope changes in the pinned Home Assistant and frontend test suites.

- [x] Add a projection and a fixed `xSGetSystemInformation` query without the provider's personal fields.
- [x] Add a private on-demand response and an installation-card link to the same panel view. Opening either entry point issues no provider call.
- [x] Verify runtime packaging and update the English catalog and specification with public-source, synthetic and household evidence identified separately.
