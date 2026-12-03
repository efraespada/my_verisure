# Legacy key activation follow-up implementation plan

**Goal** — Resume a separately challenged legacy key tracking follow-up without
replaying the accepted activation or losing its observed result.

**Architecture** — The existing activation request owns the proof and its stage.
The paced client reconfirms the hardware and preserved settings before replaying
the slot-addressed follow-up. The HA form and panel share the activation lease.

**Tools** — Python, pinned Home Assistant 2026.11.2 harness, pytest, Node.

- [x] In `test_protected_key_activation.py`, use an invented full-hardware FAST
  record to verify distinct primary and follow-up packets, two acknowledged
  sends, scoped proof, and a fresh confirmation of the original direction.
  Exercise changed hardware, a changed baseline, denied proof and single use.
- [x] In `protected_key_activation.py` and
  `protected_key_activation_client.py`, associate each proof with its phase.
  Preserve the earlier activation result on follow-up failure. Re-read the same
  hardware before follow-up proof dispatch and after an acknowledged replay.
- [x] In `key_activation_config_flow.py` and `frontend/key-activation-flow.js`,
  display a fresh masked-phone selection and a fresh password field for the
  follow-up. Treat a confirmed activation with pending tracking as partial.
- [x] Verify the actual HA flow, frontend transitions, coverage and package.
  Document official-source and synthetic evidence separately from the household
  rollout and slot identity evidence that still governs activation admission.
