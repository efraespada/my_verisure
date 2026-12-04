# Key activation in Home Assistant implementation plan

**Goal**

Admit the prepared protected activation transport from the device card and
the Keyring using one targeted HA administrator form.

**Architecture**

The provider inventory projects an eligible direction with the same packet
used for the private Keyring. The entry owns one live activation review.
Its shared provider lock and per-packet guard check the current session,
owner entitlement, lifetime and original native device. HA REST carries review,
masked phone, acknowledged SMS and verified outcome.

- [x] Reuse the activation settings validation in `core/api/access_keys.py`
  for partitioned inventory. Test that an ambiguous, lost, slot-only or
  inactive unassigned credential cannot advertise a change.
- [x] Bind `KeyActivationRepository` in `core/dependency_injection/module.py`.
  Add the entry-owned lease and the shared provider lock in `coordinator.py`.
  Review, apply, send and verify take the same target guard. Test contention,
  scope loss and an acknowledged write whose readback is unavailable.
- [x] Add targeted entry in `management_websocket.py` and the private review
  in `key_activation_config_flow.py`. Require a current HA administrator and
  an eligible native child ID. Retrieve the one current key, show its alias
  and explicit direction, then reuse the existing private HA selector types.
  Test against actual Home Assistant WebSocket and HTTP REST with a synthetic
  provider. Verify schema, permission, scope cleanup and one-use SMS.
- [x] Use the same admission in `keyring.py` and the frontend. A device-card
  button opens the same targeted form as the Keyring action. Render readback
  and uncertain outcomes distinctly. Use the existing panel buttons and
  components, a simulated two-installation browser run and the frozen bundle.
- [ ] Verify HA, Node, complete coverage gates, compatibility, distribution
  and the draft PR. Household or legacy tracking rollout is independently
  recorded when a compatible target and current provider evidence exist.
