# SVK keypad sound edit implementation plan

**Goal** Add an interactive volume editor to the existing private keypad view and verify every confirmed setting against a fresh provider response.

**Architecture** Keep the three official presets, target identity and single-use review in the application policy. The provider adapter owns the exact mutation, status query and fresh readback. The existing private HTTP and panel paths share that policy from the installation and keypad buttons.

- [x] Extend `core/application/svk_sound.py` and its unit tests with complete preset validation, the reported serial and a review bound to the admin, session, target and expiry. Reject unknown levels and conflicting baselines ahead of the mutation.
- [x] Add the public-source mutation and status query to `core/api/management_queries.py`. Reuse the paced completion loop with a current review guard on every status packet, and independently compare all settings and serial after completion.
- [x] Add a strictly shaped private PUT to `svk_sound_view.py` and keep one single-use review per entry in `coordinator.py`. Exercise the installed HTTP implementation with altered input, no-op, conflict, repeated or competing requests, scope loss, timeout, provider backoff and challenges at each phase.
- [x] Add an accessible three-select form to `frontend/panel.js` and bind it to the active read and review in `frontend/svk-sound.js`. Check confirmed and unconfirmed outcomes, read-only incomplete levels and stale drafts with the Node suite and bundled browser fixture.
- [x] Run the Python and frontend suites, project coverage and documentation checks. Build and verify the package in isolated Home Assistant and record official observation, synthetic acceptance and the household hardware gate in the English SDD and catalog.
