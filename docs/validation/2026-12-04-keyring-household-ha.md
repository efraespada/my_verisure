# FAST Keyring in household Home Assistant

Verified on 2026-12-04 with HA Core 2026.11.3 and My Verisure source
`1a59d42f3f0695818e1efb8c0b83a9cb8dc3f323`. The owner approved this deployment,
one Core restart and temporary management access for the read-only Keyring check.

## Deployment and restoration

- The 334 active runtime files matched the staged revision after Core passed its
  configuration check and restarted. The backup matched all 188 files of the
  previous `d0a9d00` deployment. The live panel bundle SHA256 was
  `b206ab8faf51242f3704152d6bc76e65b0a90ed1e63a4fd212016a8abd08411c`.
- The existing device and entity registry fingerprints matched immediately after
  restart, before enabling management for the Keyring check.
- Management returned to disabled. The stored options checked before and after
  matched. Automatic management grants remained empty, push remained enabled and
  the backup poll interval remained ten minutes. The panel confirmed that
  management was disabled after the option was restored.
- Of the last 2,000 Core log lines, 101 matched My Verisure. The sample contained
  zero My Verisure errors or critical entries and zero provider pause signals.
  The evidence is limited to sanitized HA observations. This run used no proxy capture.

## Live Keyring observations

- An explicit roster read showed six distinct keys or remotes with six HA
  child-device links. Two entries offered **Name in Verisure**. The first roster
  appeared in approximately 1.1 seconds in Chrome. This is one end-to-end HA
  observation. Equivalent timing from the official app remains pending.
- The native card for an editable key linked back to its **Keyring** parent.
  Pressing **Name in Verisure** created a local HA notification. Following its
  link focused the shared panel on the source card. The explicit form open read
  the current roster again and displayed the requested key with an empty new-name
  field and an unchecked confirmation. The form was cancelled and closed.
- Seventy seconds elapsed between the manual roster and editor reads. No
  provider data was changed and no SMS was requested. The earlier
  [household alias cycle](2026-12-02-protected-key-alias-ha.md) supplies the live
  evidence for two acknowledged SMS sends, a temporary alias and verified restoration.
- The FAST roster offered zero activation or deactivation actions. Earlier
  [authenticated FAST evidence](2026-12-03-legacy-key-activation-followup.md#household-acceptance)
  established that its slots lacked the physical identifiers required for a
  recoverable activation target.

## Native card follow-up

Review of the deployed adapter found that it could register a native name button
for a row the panel did not consider editable. The follow-up shares the roster's
per-key eligibility with native buttons and focused editor admission. A fresh
read still confirms the exact key before the editor opens. Both regression
checks reproduced the problem on `1a59d42`. The corrected adapter passed local
HA WebSocket and REST checks for stale eligibility, invalid or changed targets
and the single-key SMS form. The full Python suite, supplemental Keyring checks
and frontend suite passed. The project coverage gates confirmed complete line
and branch coverage for the Keyring adapter and management WebSocket. The
correction awaits a household deployment.
