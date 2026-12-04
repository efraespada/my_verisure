# Configured Smart Routine activation

## Public official web source

The 3.9.0 wizard maps Day and Open steps to a Day group and Night and Close
steps to a Night group. Its activation button sends the selected configured
`smartRoutineId` with the installation to `xSUpdateStateSmartRoutine`. The
button path uses the direct mutation hook and waits for a new `xSSmartRoutines`
read after an `OK` acknowledgement. The document returns `referenceId` but this
wizard does not use a status-poll hook for group activation. The adjacent
scheduler status document is used by other configuration flows. The individual
card toggle dispatches its type-specific program or reminder edit instead.
[Official main](https://customers.verisure.es/3.9.0/static/js/main.92db4f09.js)
· [Official routines chunk](https://customers.verisure.es/3.9.0/static/js/1243.845e08be.chunk.js)

The main asset SHA-256 is
`08415ec41c6341df5a713a181153dadbf0cda380d3ba50e23f00a30722063b23`.
The routines chunk SHA-256 is
`7d18123ea2282b3e54d95a89a79f15426ce2da9647f7f9f67335cb636be004f9`.

## Source candidate acceptance

- The current HA administrator and Verisure owner scope requires service 60
  and positive Smart Routine legal status. A review covers a configured
  Day/Night group with complete, uniquely identified members and at least one
  scheduler. It includes existing activation and schedule data. Provider group,
  schedule and user identifiers stay inside the adapter. Remote device zones
  and custom partition profiles need their own verified display contract.
- The app-proven request contains only installation and group identity. An
  already-active baseline returns a no-op after its preflight. An inactive
  baseline sends one activation and re-reads the group after acknowledgement.
  HA verifies the same definition and positive group activation. Member active
  flags are observed independently of the group state.
- Ambiguous results require a fresh roster before another attempt. Pending
  acknowledgements, mismatched definitions and recognized verification
  challenges never cause a repeat write. A challenged readback records that
  the preceding mutation was acknowledged. Automations require their own opt-in.
- The installation-device button links to the same review and admission checks
  as the panel. Synthetic tests exercise owner scope, both panel families,
  combined partition modes, concurrent change, consent, no-op and verification.
- The compiled Spanish panel opened from a synthetic installation link. The
  group review displayed one program with a combined partition action and one
  reminder. Explicit confirmation led to one activation request. A fresh read
  displayed the group's active state and made another activation unavailable.

## Household status

Activation and timing have synthetic and public-source evidence. Household
deployment, live mutation and protected behavior are pending. Individual card
control, door-lock scope and configured group lifecycle operations have their
own acceptance requirements.
