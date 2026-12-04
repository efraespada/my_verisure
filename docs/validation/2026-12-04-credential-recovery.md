# Home Assistant credential recovery after a Verisure password change

## Official behavior and scope

The public Verisure installation-user password flow ends by reopening login
after a successful provider response. The personal-service flow has a
different workspace and request contract. Neither supplies a readable saved
password. HA credential recovery verifies fresh access after the owner has
set the new password in Verisure. [Verisure contract evidence](2026-12-03-password-and-trusted-terminal-contracts.md)

The admin-only panel action and native installation button open the same
existing Core reauthentication repair for the registered entry. An existing
repair is reused. A competing Reconfigure flow blocks the request. The panel
can open recovery for a registered, enabled entry while its runtime is offline.
Opening the repair uses no provider requests or secret input. Core owns Repairs
and the native form. [Home Assistant reauthentication](https://contributors.home-assistant.io/core/integrations/reauth-reconfigure/)

## Verification before saving

The native flow pins the configured login and installation when opened. The
password field has no default, and the password and SMS code use masked
selectors. An SMS request uses the existing masked phone selection and opens
code entry after the provider acknowledges sending. After a successful login
or SMS, one fresh installation list must show the configured installation
under the same valid session. The flow checks the same entry data and session
again before replacing the local password and reloading the entry. Account
identity, installation, options and entity identifiers remain stable.

An invalid scope, disconnected provider, changed token, changed entry data or
closed form cannot commit the candidate password. The established session
transaction restores the previous memory and disk snapshot for a precommit
failure, without writing or reloading the unchanged config entry. Once a local
commit has begun, its existing reload and rollback checks govern recovery.

## Synthetic verification

Actual HA WebSocket and native entity tests checked one shared Core flow,
administrator admission, duplicate and competing flow handling and rejection
of unexpected data without echoing it. Synthetic provider login exercises
fresh membership, cancellation during the installation read, issued session
and entry changes, network errors, masked input and transactional rollback.
The recovery entry module covers all 38 statements and six branches.
Core 2026.11.2 passed all 5,793 Python tests. All 297 frontend tests passed
with complete measured line, branch and function coverage. Project and
notification coverage and type, lint, architecture and documentation gates
also passed.

The compiled Spanish panel identified the offline entry by name when a second
entry was present and offered the repair for the offline entry.
One explicit click sent only the opaque case selection and opened the Repairs
link. An explicit denied click produced a generic error. Revoking the synthetic
administrator removed the control. The fixture recorded zero console errors.
Bundle SHA-256 `82c0a46696074e1425108915b9d7b011d5d7e2f5cdf1be1a34f002908d71858e`.

All 297 runtime package members matched the Git index. Core 2026.11.3 passed
42 selected recovery, authentication and platform tests. Independent isolated
boots served the exact candidate and `d0a9d00` rollback panel bundles.

## Household acceptance

Household deployment, a real owner-driven change in Verisure and subsequent
successful HA reauthentication remain separate acceptance checks. The user
performs the provider credential change. Equivalent provider recovery timings
remain unmeasured. Terminal enrollment and revocation, other password
workspaces and provider challenge behavior retain their separate contracts.
