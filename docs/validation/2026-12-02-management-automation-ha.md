# Management automation defaults in household Home Assistant

Date: 2026-12-02, Europe/Madrid. Status: deployment and default configuration
verified. Automated provider writes remain synthetic acceptance only.

## Source and verification

The increment follows the [household alias cycle](2026-12-02-protected-key-alias-ha.md)
and the [hardware readiness review](2026-12-02-connected-hardware-readiness.md).
The owner requested incremental implementation, verification and household
deployment. This update changes the already-installed integration and enables no
new action grant. Interior-total arming remains reserved to the owner.

- Source: `6ef06d0e218a3de2d95eb21b3c4dd06034502360` on
  `feature/app-capability-implementation`.
- Production archive: 168 runtime files, excluding tests and generated caches.
- Archive SHA-256:
  `dd3d3cbdb215f33713eef55e418e9a49ae323ab798e54be06a504695e8c74fbd`.
- Pinned HA Core 2026.11.2 harness: 2,118 tests passed with contextual coverage.
- Type checking: 341 source files; critical lint, architecture, documentation,
  dependencies, distribution and scoped coverage gates passed.
- Critical admission policy, key challenge policy and management client:
  728 executable statements and 312 branches, zero misses or partial branches.
- All five GitHub checks passed on the source commit before deployment.

See the [implementation report](../technical/2026-12-02-management-automation-admission.md)
for the synthetic permission, revocation, challenge and lifecycle matrix.

## Household deployment

Chrome used a dedicated My Verisure tab group. HA Core was `2026.11.3`; the
integration manifest remains `1.1.0`. The initial config-flow hash matched
`64ec4f3`. The received archive checksum and all 168 staged file checksums passed.
The previous source was retained in a private deployment directory. Its
config-flow checksum was checked again after installation.

`ha core check` passed with the replacement source. The Core restart completed
successfully and HA reconnected. After startup, all 168 active runtime files
matched the archive manifest. The integration displayed 22 devices and 28
entities. A startup screen temporarily showed no entries while other
integrations were still initializing; acceptance waited for the loaded entry.

## Default configuration observation

| Check | Observed result |
|---|---|
| Installation management | Disabled before and after deployment |
| Automatic write selection | Empty before and after deployment |
| Push | Enabled |
| Polling fallback | 10 minutes |
| Selector | Eleven Spanish action labels, matching the reviewed public catalog |
| Private operations in selector | No Wi-Fi credentials or SMS delivery/verification phases |
| Options submission | Form and selection dialog closed without saving or granting actions |
| Provider setting changes in this increment | None |

The options form explains the independent management gate and SMS intervention
behavior. Opening the selector listed the reviewed actions without selecting
one. Synthetic tests establish persistence, revocation and automatic context
classification; this observation does not claim a live automated write or a new
SMS cycle. The earlier completed alias restoration remains the live protected
mutation evidence.

## Logs, privacy and limitations

A 2,000-line Core log sample contained 87 lines mentioning My Verisure, zero
error/critical entries and zero explicit provider-pause signals. An initial
broad filter also matched the digits `429` in one `homeassistant.bootstrap`
warning. A second projection found no cooldown, service-blocked, temporary-block
or HTTP/status-429 signal in that line. The final count excludes this numeric
substring match. The startup warning is recorded as a bootstrap observation;
its private diagnostic values were not retained.

The inspection retained source hashes, counts, levels and boolean classifications.
It retained no household labels, identifiers, credentials, codes, tokens, raw
logs or private screenshots. No alarm, camera, lock, appointment or other
provider write was used for this acceptance. Current source and the prior
`64ec4f3` rollback remain available. Disable management or clear the action list
to revoke admission; a code rollback restores the prior service behavior.

No comparable HA/official-client operation timing or request-count measurement
was obtained here. Panel/device presentation parity and the missing Verisure
hardware and protected-operation contracts remain open acceptance work.
