# Protected key alias validation in household Home Assistant

Status: completed for the selected active legacy key and the installed build.

## Authorization and limits

On 2026-12-02 the owner authorized installing the protected-alias build, a Core
restart, and temporarily enabling installation management for a reversible key
alias test. Restore its original disabled state after the test. Provider work in
this phase is limited to necessary reads and the alias change and restoration.
Interior-total arming remains reserved to the owner throughout the persistent
goal. Separate manual provider operations by at least 30 seconds, honor longer
provider pauses, and preserve push and polling fallback. Request an SMS code only
after the integration confirms sending that SMS.

## Repository and initial household state

- Working branch: `feature/app-capability-implementation`; clean at `64ec4f3`.
- Product decisions: `64ec4f3`. Protected key alias implementation: `8e7ad5f`.
- Chrome opened the household HA in a dedicated My Verisure tab group.
- HA Core: `2026.11.3`. Integration manifest: `1.1.0`.
- The installed config flow and management client hashes matched `e541a11`.
  The installed config flow did not contain the protected key alias steps.
- The integration showed 22 devices and 28 entities.
- Initial options: management disabled, push enabled, polling every 10 minutes.

## Synthetic verification

The existing isolated environment uses Python 3.14 and the pinned HA Core
2026.11.2 harness. It never calls the household provider.

| Check | Result |
|---|---|
| `TMPDIR=/private/tmp HA_PYTHON=<isolated-python> make test-ha-2026-11` | 1,990 passed |
| `make type-check` | Passed, 339 source files |
| `make lint-critical` | Passed |
| `make git-check` | Passed, including architecture, local documentation and installed dependency checks |
| `make distribution-check` | Passed |
| `make coverage` | Exit 0; scoped gates passed |
| Management client executable coverage | 642 statements, 290 branches, zero misses or partial branches |
| Key challenge policy executable coverage | 40 statements, 6 branches, zero misses or partial branches |

The first suite run had one test failure comparing macOS temporary-path aliases
(`/var` and `/private/var`) as strings; 1,989 tests passed. The file manager
resolves paths to enforce storage boundaries. Selecting a canonical temporary
root made the unchanged suite pass. The reused environment initially lacked
`pip`; Python's bundled `ensurepip` restored the dependency-check command. No
production code was changed for either environment condition.

## Deployment

The production-only archive was built from `64ec4f3` with 167 runtime files,
excluding tests and generated caches. It includes a per-file SHA-256 manifest.
Archive SHA-256:
`65a22b8dc8517538a836427322ae931a009572cfe8b6fef26ee95de2f835bdd1`.

The archive and all 167 extracted files were verified in HA before installation.
The previous `e541a11` source was retained in a private deployment directory.
`ha core check` passed with the replacement source and the Core restart completed.
All 167 active files matched the manifest after restart and the previous source
remained available. The integration loaded with 22 devices and 28 entities. The
post-startup Core log sample contained 14 My Verisure entries, zero errors and zero
provider request pauses.

## Live alias acceptance

Installation management was temporarily enabled through the HA options form.
The private reconfiguration menu offered the protected alias flow after entry
reload. It listed two active editable keys. An unambiguous alias was selected and
the original was saved and re-read in local recovery storage with mode `0600`,
outside the repository, before the first write.

The intended temporary alias is the synthetic value `HA TEST SMS`. The first
provider submission occurred more than 30 seconds after the manual inventory
read. Verisure required verification and the private flow offered masked
destinations. The owner selected one. The SMS send was requested more than 30
seconds after the alias submission. HA advanced to the private code form, which
this build displays only after the send acknowledgement has been validated. The
code was requested from the owner only after that acknowledgement.

The first code was submitted once, more than 30 seconds after the SMS send. HA
reported that Verisure confirmed the alias. A separately reopened inventory read,
more than 30 seconds after that submission, listed the temporary alias exactly
once and no longer listed the original. It still offered two editable keys.

Restoration used the original alias and the newly listed temporary key target.
It was submitted more than 30 seconds after that independent read. Verisure
required a new SMS for this separate intent; the same owner-selected masked
destination is being used.

The second SMS send was acknowledged before the second code was requested. Its
code was submitted once, more than 30 seconds after delivery was requested. HA
confirmed the restored alias. Another separately reopened inventory read, more
than 30 seconds after that submission, listed the original alias exactly once,
no temporary alias and two editable keys.

| Final check | Observed result |
|---|---|
| Temporary alias | Confirmed by the adapter and by an independent inventory read |
| Original alias | Restored and confirmed by the adapter and an independent inventory read |
| SMS | Two separately acknowledged sends and two single-use confirmations |
| Installation management | Restored to disabled; persisted option checked |
| Push / polling | Enabled / 10 minutes, preserved |
| Core log sample | 41 My Verisure entries, zero errors, zero provider request pauses |
| Code rollback | Previous source still available |

The live writes were limited to the temporary alias and its restoration. No
alarm, lock, camera capture, tracking, activation or assignment action was sent.
The adapter verifies the preserved key mutation inputs and flags before it
reports either save as confirmed. Private recovery data is excluded from Git.

## Timing limits and next acceptance

The recorded browser observations establish UI completion and operation spacing.
They do not provide comparable provider-phase timings or request counts for HA
and the official app. The earlier native capture proves the official SMS
sequence, but its human-interaction interval is not a comparable latency sample.
A measured comparison remains open; no performance improvement is claimed.

Next validate the owner-reported partitioned panel, Comfort device, connected
video camera and smart lock in read-only mode, identifying the installation,
model, entitlement and supported transport independently. This successful FAST
alias test does not establish support for those hardware families or for other
protected account operations. Source behavior, synthetic verification,
official-client evidence and household observations remain distinct.
See the [earlier household and official SMS evidence](2026-12-01-installation-management-ha.md)
and the [access SDD](../../specs/access-control-and-users.md).
