# Protected installation and account administration

- Status: Draft
- Date: 2026-11-24
- Catalog capability ID: protected-account-administration
- Delivery: Household alias SMS/restoration verified. Private codeword read/change, phase-bound SMS and independent readback are implemented in native Reconfigure and the panel. The installation action plan overview, contact verification status, interactive contact language controls, private invoice list and PDFs, and the private VDoc contract are available through the panel and installation device. Their household acceptance remains pending
- Last verified: 2026-12-04, public administration contracts and synthetic HA/REST verification for invoices and the VDoc contract. Earlier household alias evidence remains separate
- Owners: My Verisure maintainers
- Scope: Protected configuration, account settings, plans, contact data, trusted devices and private documents
- Required review gates: behavior, architecture, testing, documentation, security/operations
- Open decisions blocking readiness: Per-operation authorization contracts, legal and account scope, eligible SMS destinations, terminal proof, private document delivery and HA presentation

## 1. Executive summary

Aim for near-complete official app coverage in Home Assistant where authorized and technically supported. Offer eligible protected configuration through an interactive HA flow. When Verisure's action requires SMS, let the user select an authorized phone and enter the received code before applying the exact change.

## 2. Problem, current behavior and evidence

The native profile offered trusted-device authorization independently of login. The audit identified secure actions, account data, plans, contacts and invoice documents. The supported key-alias flow at `8e7ad5f` established an action-specific SMS path in synthetic HA tests. Two official app saves produced the challenge, submitted an SMS request and verified the requested alias. Other actions need separate provider evidence and permission checks. [Native and household evidence](../docs/validation/2026-12-01-installation-management-ha.md) · [Key-alias contract](access-control-and-users.md)

The household HA build at `64ec4f3` subsequently completed a temporary alias and its restoration. Each save required a separate SMS, was confirmed by the adapter and was checked through an independently reopened inventory. The management gate returned to its original disabled state. This validates the alias variant only. [HA SMS validation](../docs/validation/2026-12-02-protected-key-alias-ha.md)

Public December 3 lazy modules establish the ES codeword route/service 404,
private `xSCodeWords` query and single-field `xSUpdateCodeWords` mutation. The
shared OTP dialog sends `xSSendOtp` and replays the blocked operation with its
own security header. `mkConfirmSecureAction` belongs to separate subscription
flows; it is not a universal credential confirmation. Installation-user password,
personal-account password, PIN/device patches and terminal proof have distinct
contracts. No real secret or terminal inventory was queried in this campaign.
[Public administration contracts](../docs/validation/2026-12-03-protected-administration-contracts.md)

## 3. Actors, surfaces and terminology

Account, installation, vacation plan, personal service, trusted device, owner, HA administrator, protected action and delivery destination have distinct scopes. Ordinary login, trusted-terminal authorization and one-action verification produce different grants. A PIN, password, codeword and duress word need separate handling.

## 4. Goals, non-goals and fixed invariants

- ADMIN-1. Read or edit plans within their exact scope, preserving contact order, relationship, role and expiry.
- ADMIN-2. Bind protected authorization to the exact intent, affected resource, current session, installation/account and expiry. Follow the actual provider challenge.
- ADMIN-3. Collect and display secrets only as required within protected, private interactions. Keep PINs, passwords and codewords outside entity state and ordinary actions.
- ADMIN-4. Use fresh facts, detect concurrent changes and verify each protected write. A local failure after a remote write requires reconciliation.
- ADMIN-5. Fetch invoices, contracts and reports only by explicit authorized request. Validate response host, type, size and expiry.
- ADMIN-6. Keep contract consent, purchases, payments, ownership transfer, relocation and marketing/analytics consent on the official user journey.
- ADMIN-7. Treat revocation and account, user or device removal as standalone operations. Preserve remote resources during HA unload and uninstall.
- ADMIN-8. Require an authenticated and authorized HA actor and active provider scope for sensitive reads and writes.

## 5. Current versus intended journey

```mermaid
flowchart LR
    A[Choose exact setting and submit intent] --> B[Check scope and current value]
    B --> C[Provider challenge]
    C --> D[Select masked phone]
    D --> E[Request SMS]
    E --> F[Enter code in a private field]
    F --> G[Apply the bound intent once]
    G --> H[Verify saved value]
    C --> I[Continue in official app when needed]
```

The key-alias flow demonstrates the private challenge sequence. Extend it to each verified protected operation using its own provider contract. A provider challenge requiring a trusted terminal or a different method follows the appropriate authorized journey.

The owner selected interactive HA support for PIN, codewords, password and trusted devices after validating each official flow. Show those operations from the My Verisure panel as their contracts become available. Start SMS verification only for a provider-required challenge on the selected action. The branch automation policy now stops an opted-in key-alias change with `intervention_required` on an SMS challenge, without sending SMS or continuing its verification. Other protected operations still need their own validated contracts. [Automation admission](../docs/technical/2026-12-02-management-automation-admission.md)

## 6. Functional behavior and state model

| Resource | Candidate contract and acceptance gate |
|---|---|
| Action plans and vacation | A private installation `xSPlans` projection gives general and vacation presence and the provider's recorded vacation flag and civil fields. `mkUpdatePlan`, the personal workspace, contacts and long-term plans have separate gates. The long-term schedule read uses `xSLongTermSchedule` |
| Account and installation contact | A minimized `xSGetSrvCommData` read reports the email and phone process statuses and contact language. `xSUpdateInstallationContactLanguage` is interactive. `InstallationFullData`, contact channel changes and link verification, login language and personal workspace contracts have separate gates |
| Trusted devices and secure intents | `GetTrustedDevices`, `UpdateTrustedDevice`, `DeleteTrustedDevice`, pending authorization and operation-specific proof. `mkConfirmSecureAction` is observed in separate subscription flows, not established for arbitrary credential edits |
| Credentials | PIN, codeword, duress word and password require operation-specific input policy and protected verification. Authorization for one cannot be reused for another |
| Documents | The Spanish installation's standard `xSInvoiceList` and `xSInvoice` have private HA reads. Eligible service-512 VDoc contracts have a private PDF read with ordinary SMS when requested by Verisure |
| Legal and commercial | Linking, changes to ownership, purchases, payment and contractual or marketing consent follow the official journey |

### Installation action plan overview

Service 45 must be active and visible in a fresh Verisure owner snapshot for a
loaded, enabled installation. The installation device and the My Verisure panel
share administrator admission. One explicit `no-store` read sends the selected
installation to `xSPlans` and requests plan IDs and vacation metadata. The
projection uses the general and vacation IDs only for classification and omits
IDs, contacts, names and unrecognized plan types from the response. A missing
plan, a present plan without details and an unknown recorded flag are distinct.
The recorded flag and civil fields do not establish which plan is currently
effective. The panel retains the result for at most five minutes and clears it
on hide, changed entry, lost scope or an administrator change.

A provider challenge ends this read with the official-app verification option.
Personal protection workspaces, contacts, writes and legal acceptance each
require their own verified scope and consent. The plan overview makes no
automatic requests. [Public and synthetic evidence](../docs/validation/2026-12-04-action-plan-overview.md)

### Installation contact language

The installation profile defines `xSGetSrvCommData` for the selected installation
and draws its language options from `languages { id desc }`, matching `data.lang`.
The owner flow sends `xSUpdateInstallationContactLanguage` with the installation
and selected ID. The official staff caller can supply an operator. HA admits the
Verisure owner and an active HA administrator in a current installation session,
and queries only the current language and offered choices. An unlisted current
value leaves the editor unavailable. Phones, email, addresses, contact-verification
status and account locale are outside this operation.

The native installation link opens the same explicit read and confirmation as
the panel. Each entry has one five-minute review bound to the exact HA actor,
installation, provider session and language baseline. It is consumed before
the write attempt. Under the existing serialized provider operation lock, HA
reads the baseline again and checks the requested ID against current choices.
An unchanged value exits without a mutation. After acknowledgement, HA confirms
only an independently observed match. Verification at either stage, backoff and
unconfirmed outcomes end the attempt and leave recovery to a new explicit review
or the official app. The flow has no automation grant or recurring read.
[Public and synthetic evidence](../docs/validation/2026-12-04-contact-language.md)

### Installation email and phone verification status

One explicit private contact-details read includes `emailProcessStatus` and
`phoneProcessStatus` in the same `xSGetSrvCommData` request as contact language.
Each channel preserves the official `IN_PROGRESS`, `FAILED`, `SOFT_VALIDATED`
and `UNKNOWN` states. `SOFT_VALIDATED` and `UNKNOWN` need verification in the
observed official flow. An absent, null, malformed or previously unseen status
is shown as no confirmed status. The official editor's fallback is insufficient
proof of successful verification. No current or pending address or number is
requested, displayed or persisted.

The shared panel and native link use the current HA administrator, Verisure owner
and installation session. The status rows remain available with a malformed or
unavailable language catalogue, and a status change does not invalidate a
reviewed language baseline. The view clears its payload on hide, loss of scope or
lease expiry. Confirmation links, channel OTP, `xSUpdateSrvCommData` and
`xSVerifyContactData` have separate contracts for destinations and scope.
[Public and synthetic evidence](../docs/validation/2026-12-04-contact-channel-status.md)

### Installation billing invoices

The standard Spanish web route uses billing service 51. HA requires an active
and visible service 51 in a current Verisure owner snapshot, a loaded management
entry and enabled installation device, and an active authenticated HA
administrator. The native installation button opens the same optional panel
section with no provider call. One explicit list request selects only invoice
number, contract identifier and date from the standard invoice roster. The
private HA response returns dates where recognized and opaque selections. An
empty list, an incomplete result and a failed request have distinct feedback.
An independent receipt variant supplies a different optional bill type in the
public web client. The HA slice uses the Spanish standard invoice variant.

Each visible selection represents exactly one invoice number and contract pair
returned for this installation. It is bound to the current HA refresh token and
Verisure session, expires within five minutes and is replaced by a fresh roster.
Hide and lost authority clear the browser view. The document action sends one
provider query for the selected pair. Entry scope, actor and lease are rechecked
before and after the paced request. The transport uses the configured Spanish
GraphQL origin, disables redirects, bounds response bytes and accepts a valid
inline PDF up to 8 MiB. The authenticated REST response uses a generic attachment
name and disables caching. The panel retains the active view only in memory.
A provider challenge ends with guidance to
verify access in the official app.

The public `xSGetContractInfo` response describes summary fields. The contract
copy uses the separate provider-specific workflow below. Household invoice
entitlement, live document parity and app/HA timing remain pending.
[Public and synthetic evidence](../docs/validation/2026-12-04-private-invoices.md)

### Installation contract PDF

The Spanish VDoc control requires an active and visible service 512 that
explicitly advertises the `vDoc` provider, the current installation owner's
session, and an active HA administrator. Enable installation management and
the installation device to use the control. The panel and native installation
device lead to one explicit `GetVDocContract` query at the fixed provider HTTPS
origin with redirects disabled. The private HA response has an 8 MiB PDF limit
and a generic attachment filename.
An empty inline result is presented as no downloadable contract.

For an ordinary OTP challenge, the user selects a masked phone before the
integration requests SMS. Verisure's acknowledgement opens the private code
field. The same contract read is replayed with the original operation and
scoped proof. The installation, VDoc entitlement, provider session, HA refresh
token and request identity are rechecked throughout a five-minute lease.
Cancellation, privilege changes and expiry discard the workflow. A device or
biometric challenge directs the user to the official app. The separate Iron
Mountain list and selected-document query require the web client's rollout
state. The household VDoc download and app/HA timing remain pending.
[Public and synthetic evidence](../docs/validation/2026-12-04-vdoc-contract.md)

### SMS-protected configuration

1. Show the selected resource and proposed change before any write. Validate input, caller, provider role and current scope.
2. On a recognized eligible SMS challenge, show only the provider-offered options with masked phone numbers. Require the user to select a destination and request the SMS explicitly.
3. Accept the received code in a private password-style input. Validate the format required by that operation. Keep the form bound to the exact pending action.
4. Submit verification and the change as required by the provider. A changed target, value, session or permission requires a fresh intent. An expired challenge requires a fresh SMS flow.
5. Confirm the result with an authoritative read. Present “Saved and verified” only when the requested value is confirmed. After an ambiguous response, reconcile before offering another submission.

The implemented alias variant allows one SMS send and one confirmation in a five-minute local window. Record each additional action's limits, invalid-code behavior and expiry separately. A verified provider retry policy may allow another explicit user attempt within bounds. Never obtain a code from a background automation.

### Private codeword delivery

`protected_codewords.py` privately bounds the three word fields and weakness
metadata, normalizes new ASCII words, builds only the selected mutation field,
rejects changed baselines and compares the selected result plus preserved others.
It does not publish an HA value. A five-minute scope binds installation, panel,
capabilities, session and revision. The entry authority registers at most 64
active scopes; cancellation, expiry or a replacement runtime cannot reuse a
released or unknown scope. A dispatched write reserves a revision for its own
dialogue and invalidates older competing forms.

The provider port shares the existing authenticated management client and pacing.
The current scope is checked before transport, after pacing, after the response
and at HA delivery. Ordinary service and automation registration do not expose
this port. Ordinary OTP/code 10001 alone can open a request-bound challenge;
masked choices expand only as needed for an unambiguous destination. Send and
confirmation are consumed once; code entry requires delivery acknowledgement.
Closing or consuming the challenge drops its owned request and verification
material. A provider write reply produces an **accepted** marker, never a saved
and verified result. `codewords_dialogue.py` owns fresh preflight, one-field
change, no-op/conflict checks and independent preservation/readback verification.
The coordinator serializes each uninterrupted chain under the shared installation
lock, with one login per logical step. Waiting for interactive SMS releases the
lock; resumption rechecks the exact registered scope and current authority.

Native Reconfigure and the panel use the same private HA flow. Its menus are
local; only an explicit read or change selection queries words. Each read,
preflight, write and readback can request its own masked phone/SMS. Password
selectors have no secret defaults. The REST endpoint requires an HA administrator.
The ordinary catalog carries only eligibility; words and codes stay outside
entity state, service data, options, events and diagnostics.

Before replaying a challenged write, the dialogue performs a fresh preflight.
If that query needs separate SMS, it discards the entered write code, verifies
the read and asks for the earlier write code again. A one-use preflight receipt
prevents another query/challenge loop, within the original five-minute scope.
This is not an atomic provider version check: external changes after preflight,
server challenge concurrency and effective provider expiry remain unverified.
Failure ends with reconciliation required; there is no resend, mutation replay
after acceptance or compensating write. Account-sensitive live acceptance stays
separate from the synthetic delivery in the
[implementation plan](../docs/superpowers/plans/2026-12-03-protected-codewords.md).
[HA/REST and compiled UI evidence](../docs/validation/2026-12-03-private-codeword-forms.md)

### Private PIN operation workflow

The [contract report](../docs/validation/2026-12-03-user-pin-contracts.md)
records separate modern/default protocols, four-digit validation and derived
duress, owner/target predicates, reference status and unreadable saved PIN values.
The default full-input builder preserves the fixed requested baseline and selects
only PIN/duress; contradictory conventional/NGS tags are readable but not editable.
Independent official-expression comparisons cover all 10,000 PIN candidates and
1,008 default-normalizer combinations, including 252 unsafe baselines rejected.

The private typed port, shared exact-request OTP policy, entry/session/protocol
leases and HA chain admission are implemented. The dialogue performs fresh
preflight, one write, at most 24 actual status queries including SMS replays,
65 seconds of active polling and independent preservation readback. Human waits
remain bounded by the original five-minute scope. Uninterrupted work shares one
operation lock/login; SMS releases that lock. An accepted write never replays.
Complete executable line/branch coverage is required for these critical modules.

Operation completion and presence/preservation remain distinct from comparing
the unreadable saved secret. Native Reconfigure and the panel now expose the
same private read/select view. Their prepared password/review/SMS/status/readback
change path is tested with invented enabled fixtures; production change admission
remains closed until the pending owner confirmation-level decision. No ordinary
PIN service is exposed. [Native/REST and compiled evidence](../docs/validation/2026-12-03-private-user-pin-forms.md)
records current scope cleanup, private state and input/error checks. The pending
owner choice, enabling change presentation, authenticated default schema and actual rollout acceptance,
household eligible hardware and equivalent provider timings remain open in the
[implementation plan](../docs/superpowers/plans/2026-12-03-protected-user-pin.md).

### Password and trusted-terminal scope

Installation-user `xSResetPass(newPwd, numinst)` and personal-service
`xSSendChangePassword(newPassword, newPasswordRepeated)` are distinct operations.
The latter's observed caller still supplies a workspace `insNumberMandatory`
header. Neither request establishes an arbitrary selected-user password reset.
Keep account/workspace subject, transport, entitlement and consent explicit;
do not reuse installation-bound transport without verifying that scope.
Provider acceptance, local credential persistence and confirmed reauthentication
are separate outcomes. No plaintext password readback is established. An accepted
or ambiguous remote change must not trigger an automatic retry with old credentials.

The full service-93 terminal roster is a candidate private read. Its UI display
filter is not a provider authorization guarantee; absent dates and unknown status
must remain distinguishable. Expiry display uses calendar-day helpers, whose
timezone/format is not an authenticated grant or a local form deadline.
Enrollment, pending-grant acceptance, reauthorization, deletion and biometric
setup are separate mutations. The observed edit handler can revoke other devices;
`onlyUpdateAlias` is declared but has no verified alias-only caller in this evidence.
Do not expose a terminal rename as a harmless alias update based on that declaration.

The [readiness report](../docs/validation/2026-12-03-password-and-trusted-terminal-contracts.md)
records pinned public sources, 153 isolated invented-input checks, two additional
static assertions and remaining per-operation gates. The public password
expression has an unanchored length lookahead. Any future Verisure password
setter requires explicit input bounds and provider validation.

After the owner sets a password in Verisure, the panel and installation device
can start the same Core reauthentication repair. This also covers a registered
installation whose runtime is unavailable. Home Assistant asks for the existing
account's password and any required SMS in masked fields. One fresh installation
list proves the registered installation is available in the renewed session
before HA updates the stored password and reloads the same entry. Precommit
failure or cancellation restores the session without reloading the entry.
This verifies the HA credential recovery path with synthetic data. Provider
password changes, contact consent and terminal trust actions retain their own
acceptance gates. [Credential recovery evidence](../docs/validation/2026-12-04-credential-recovery.md)

The private service-93 terminal roster now has native Reconfigure and panel
delivery. One fixed read uses the existing paced client and current administrator,
owner, entry/session and service gates. Registered five-minute leases, bounded
literal snapshots and local ordinal selection keep UUIDs and the full roster
private. Null/empty/zero/false and unknown dates/status remain distinct without
inferring trust. Ordinary OTP is exact-request and acknowledged before code input;
native device/biometric proof ends with explicit official-app intervention.
No terminal mutation, pending-grant query, ordinary service or new poll is exposed.
The [implementation evidence](../docs/validation/2026-12-03-private-terminal-inventory.md)
separates complete critical synthetic verification and compiled observation from
pending household entitlement/schema, effective proof lifetime and rollout.

## 7. User-facing configuration

Sensitive administration is opt-in. From the My Verisure panel, use private route-specific forms, a masked destination selector, explicit message delivery, code input and a visible cancel action. Support read-only private views where useful. Proposed document limits are 32 MiB/120 seconds with a 15-minute private access window, subject to the actual format.

## 8. Clean Architecture design

The current alias policy is in `core/application/key_rename.py`. The provider adapter parses the challenge, sends SMS and confirms the mutation. The HA config flow renders the private interaction. Reuse an application-level protected-intent policy only once multiple verified operations establish common semantics. Keep provider-specific authorization, HTTP and SDK code in adapters and secrets outside the UI state model.

## 9. UI/UX and content contract

Identify “Verisure SMS verification”, the installation/resource and requested change. Label “Choose a phone”, “Send SMS”, “Enter verification code”, “Code expired”, “Permission required” and “Check the current value before retrying”. Use accessible input and visible progress in desktop and mobile layouts.

## 10. Failure, recovery and cleanup

Invalidate transient authorization on cancellation, expiry, scope changes and unload. Drop code input after use. Recover an uncertain remote outcome by re-reading the resource. Delete incomplete private downloads. Preserve the observed outcome when only local persistence fails.

## 11. Security, permissions and privacy

Separate scope verification from credential collection. Keep codes, challenge material, phone numbers, PINs, passwords, codewords, signed URLs and contacts out of service data, automation traces, notifications, diagnostics and Recorder. Transmit only the minimum fields required for the authorized operation. Keep private material in memory or restrictive storage when durability is necessary.

## 12. Observability and operations

Read protected account data and documents on demand. Record safe result codes, duration and confirmation stage. Apply provider admission and bounded SMS delivery. Observe rejection and expiry without logging contact, code or challenge values.

## 13. Compatibility, migration, rollout and rollback

Validate private reads first, then each supported protected write independently. Preserve existing UUID, FCM, entry, entities and authorized devices. Uninstall or rollback can remove local presentation and transient state while preserving remote accounts and settings.

## 14. Testing strategy and numeric budget

Current protected key tests verify masked choices, private input, one-time use, expiry, altered session or resource, provider rejection and confirmed readback. Plan at least 32 additional cases across eight risks for future operations, including role denial, legal scope, device proof, concurrency, replay, process cancellation, malformed or truncated documents and unload. Use fake transport, synthetic fixtures and deterministic timers.

## 15. Documentation and discoverability

Document supported protected operations and required provider scopes. Include the phone selection and code sequence, expiry, restart, privacy and official fallback. Maintain an action-by-action evidence matrix in the owning SDD. [Capability catalog](CATALOG.md)

## 16. Acceptance scenarios

| Requirement | Given / When / Then |
|---|---|
| ADMIN-1 | Editing a vacation contact preserves other scopes and contact order |
| ADMIN-2 | A protected edit with a valid login waits for the required phone and SMS or official authorization |
| ADMIN-3 | Credential input appears only inside the private workflow |
| ADMIN-4 | A confirmed remote write and local failure report the two outcomes and reconcile |
| ADMIN-5 | An authorized invoice selection expires. The exact document uses a private, uncacheable bounded response, and its selection and content stay out of public state |
| ADMIN-6 | Setup sends no consent, payment or contract mutation |
| ADMIN-7 | Uninstall sends no user, terminal or installation removal |
| ADMIN-8 | An unauthorized actor cannot read private contacts or submit a protected change |

For ADMIN-2, test both a provider-required SMS and a normal authorized write with no challenge. The first presents the destination and code steps and submits only the original intent. The second completes without SMS. A challenge received during an automation produces an action-required outcome without any SMS or protected follow-up request.

## 17. Requirements traceability

| Requirements | Ownership and evidence |
|---|---|
| ADMIN-2–4, ADMIN-8 for key aliases | `key_rename.py`, management GraphQL adapter and private HA flow. See `test_management_client.py` and `test_management_services.py` |
| ADMIN-2–4, ADMIN-8 codewords | `protected_codewords.py`, `codewords_dialogue.py`, private provider port/adapter, shared coordinator lock, `codewords_config_flow.py` and panel REST consumer; synthetic policies, actual HA/REST and compiled UI acceptance. Household codeword acceptance and provider challenge concurrency remain pending |
| ADMIN-5, ADMIN-8 for billing invoices | `invoices.py`, `invoices_view.py`, `invoices_entities.py`, `private_pdf.py` and `frontend/invoices.js`. Covered by `test_invoices.py`, `test_invoices_ha.py` and `invoices.test.js`. Household evidence and the protected contract copy remain separate |
| ADMIN-2, ADMIN-5 and ADMIN-8 for the VDoc contract | `contract_document.py`, `contract_document_client.py`, `contract_document_view.py` and `frontend/contract-document.js` cover entitlement, exact request, expiry, SMS acknowledgement and private PDF validation. See `test_contract_document.py`, `test_contract_document_ha.py` and `contract-document.test.js` |
| ADMIN-1, ADMIN-6–7 and other protected operations | Apply the corresponding semantic account, plan, authorization and document policies and prove each additional operation against §16 |

## 18. Implementation or maintenance sequence

Preserve the verified HA key-alias flow. Add protected operations in scoped slices with captured authorization, explicit user input and readback. Prioritize operations whose provider contract and safe recovery can be confirmed. Route unsupported verification and legal procedures to the official app.

## 19. Definition of Done

- [ ] Every supported protected action has an evidence-backed scope, provider challenge, confirmation and expiry.
- [ ] SMS paths require explicit phone selection, private code entry and scoped single use.
- [ ] Tests cover denied, expired, concurrent, partial and cancelled outcomes.
- [ ] Privacy, authorization, compatibility and source documentation are reviewed.

## 20. References and decisions

[Official account data help](https://www.verisure.es/cliente/datos?panel=fast) · [Access and users](access-control-and-users.md) · [Management foundation](app-management-foundation.md) · [Personal services](personal-protection-and-native-services.md)
