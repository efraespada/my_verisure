# Key tracking and notifications in Home Assistant

The Keyring publishes tracking, email and push independently from the existing
inventory read. Missing or invalid values stay unknown. Both the native key
device and the private panel open the same review after checking Home Assistant
administrator access, the provider owner role, visible service 40 and the
current device scope.

On supported partitioned panels, an active, assigned and tracked key with
complete identity and settings can change email and push. The provider tracking
direction stays unchanged. Production FAST/FSW editing depends on authenticated
evidence of the installation-specific rollout. The legacy one- and two-mutation
contracts are available to synthetic tests through a fixture-specific resolver.
The [previous transport checkpoint](2026-12-03-protected-key-tracking.md)
documents the observation of the public official-client implementation and its
link to the earlier household alias evidence.

## Synthetic HA and Chrome acceptance

- Pinned Home Assistant Core 2026.11.2 exercised the native device registry,
  administrator WebSocket opener and private reconfigure REST forms. Fixtures
  covered partitioned channel editing, both legacy variants, fresh readback,
  cancellation, concurrent review, revocation, expiry and partial acceptance.
- The compiled Spanish preview opened the legacy editing form from a targeted
  native device link. The review showed the three settings and a confirmation
  checkbox. The masked destination and confirmed send preceded each of two
  private password fields. The second form appeared after primary acceptance.
  The fixture displayed verified completion and accepted a separate Keyring
  read. Chrome observed two synthetic SMS, zero HA service commands and zero
  console errors.
- The production path keeps each proof in its private flow and binds it to the
  entry, live provider session, exact key, reviewed settings and stage. A
  follow-up failure reports partial acceptance. Final success needs a fresh
  matching observation. The operation has no automation action.

## Verification

4,676 tests passed with Python 3.14.6. All 8,612 executable statements and 2,866
branches across the 68 critical modules were covered. All 196 frontend tests
passed and the frontend coverage command reported full coverage for its measured
modules. The frozen bundle SHA-256 is
`805fe5ae95ee6cc35f3381184ff2b2504eed186a79f7e7ad9ce911e284e729c4`.
Mypy checked 472 source files.

Household deployment, authenticated legacy rollout, live channel and tracking
acceptance and equivalent provider timings remain pending. The simulated SMS
and browser results belong to a local fixture.
