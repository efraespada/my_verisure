# Protected administration: public flow contracts

Date: 2026-12-03. These findings come from unauthenticated public client source.
No account codeword, password, PIN, trusted-terminal list or private traffic was
read. No SMS, authorization grant, credential mutation or household operation
was submitted. The household remains at the previously verified `d0a9d00`, with
management disabled; this research does not resolve its pending key-list question.

## Source identity and method

The public [login loader](https://customers.verisure.es/owa-static/login) still
selects `/3.9.0/static/js/main.92db4f09.js` (1,863,042 bytes, SHA256
`08415ec41c6341df5a713a181153dadbf0cda380d3ba50e23f00a30722063b23`).
The loader is 16,225 bytes, SHA256
`e29a1f73600448ba5ea35879fc1e8370c0df5d9013eebe703ea63d417f22e2ee`.
Routes in main module 654 select exported lazy components in module 48434.
Hashes below come from the loader's JavaScript `.u` map. CSS uses another hash
map with some identical numeric IDs; the two maps are not interchangeable.

| Surface/dependency | Public source | Bytes | SHA256 |
|---|---|---:|---|
| Codewords | [7211.fd0d6050](https://customers.verisure.es/3.9.0/static/js/7211.fd0d6050.chunk.js) | 7,859 | `c3f47ea6821b6334d7e5e32a7e0b9acb647cf3fab1a2f39d602e1a474f39fa67` |
| Trusted terminals | [8461.4b0494bd](https://customers.verisure.es/3.9.0/static/js/8461.4b0494bd.chunk.js) | 16,884 | `7273a9b6169e0190607bc126f652da08455f9507492509c6ae62ea8221a003b7` |
| Current installation-user password | [9663.4b612ea2](https://customers.verisure.es/3.9.0/static/js/9663.4b612ea2.chunk.js) | 2,484 | `4d7818e351e3803836e74d58619158f115f9c0c6a92a9306eb7e9fe9403e8c2a` |
| Partitioned user detail/PIN/device assignment | [8956.91bfb1db](https://customers.verisure.es/3.9.0/static/js/8956.91bfb1db.chunk.js) | 17,540 | `5d1417b11a98eada832470437faf602169dd24f0dac89458e62c9d600ce67f2b` |
| Personal account and shared trusted-device documents | [7719.144d48e0](https://customers.verisure.es/3.9.0/static/js/7719.144d48e0.chunk.js) | 76,451 | `70a247e76bb2d827c503b9b3d95783fcc01dd0adf1da1efa6003cce1c211f926` |
| Account/user shared dependency | [5235.4eee989b](https://customers.verisure.es/3.9.0/static/js/5235.4eee989b.chunk.js) | 11,891 | `ab002aaae60b5a83e94870fd7af80c76a20ed3d47cdea5ff43c3cda2c6eb23b8` |

Downloaded code was inspected as text and parsed/formatted locally without
executing it. Python's initial unauthenticated fetch rejected the environment's
certificate chain. Curl with normal TLS verification retrieved the same public
sources; no certificate validation was disabled and no account cookie was used.

## Installation codewords

Route `/codeword`, export `AVm`, loads chunk 7211/module 77211. The route requires
`INSTWORDS`; main module 89665 maps that service to **404**. Its document module
91427 defines `mkGetCodewords` → `xSCodeWords(numinst)` selecting `securitas`,
`customer`, `coercion` and `wordsKO`. It does not select a `res` field.

`mkUpdateCodeWord` → `xSUpdateCodeWords(numinst, input: CodeWordsInput!, operator)`
updates the selected input field. The staff operator is optional; the ordinary
owner journey has no operator. Main validator 61347 defines ASCII letters 2–20,
and helper 30751 uppercases input. The editor rejects existing values. `wordsKO`
is a weakness-report field, not a fourth word or authorization grant.

The initial screen hides words. Explicit reveal performs a network-only query;
the client shows an editing-verified notice after receiving the ordinary words.
Hiding discards the displayed component state. The coercion card is selected by
country helper 28584, which excludes GB/IE for this card. HA currently logs in
with country ES. These observations establish this ES surface, not every country.

The official mutation completion updates its local cache and announces success
from `res = OK`; it does not demonstrate a fresh independent readback or atomic
version precondition. HA must check a fresh baseline, send one field and verify
the selected word plus preserved others. Its stronger confirmation must not be
claimed as an observed official server concurrency guarantee.

## OTP is bound to the blocked operation

Main module 9997 interprets `SecurityError` metadata: `auth-type`, `auth-code`,
`auth-phones` and `auth-otp-hash`. Code **10001** opens verification. It sends a
serialized security header only when the retried operation name matches the
pending OTP operation. Wrong code (10003), other code failure (10002), expired
code (10004) and exhausted attempts (10005) have different handling.

The shared dialog in main module 99547 explicitly selects a provider-offered
phone, calls `xSSendOtp(recordId, otpHash)`, and opens code entry only after
`res = OK`. Its ordinary path supplies `type`, entered `token` and `otpHash` to
the blocked operation's security header. The separate auto-generated path calls
`xSCheckOtp(otp, otpHash, securityProcess)` and must not be substituted for an
ordinary codeword replay. Main validator 61347 allows 6–8 ASCII digits here.

`OTP-DEVICE` and `OTP-BIOMET` have separate native/device or biometric journeys.
Their existence does not authorize an HA SMS fallback or a terminal grant. The
new codeword policy accepts only the ordinary OTP metadata with code 10001;
unsupported variants require the official app. The public middleware also
contains an explicit mock-OTP demonstration, which is not an authenticated
provider exchange or evidence of real attempt limits.

Main module 34943's `mkConfirmSecureAction` is used by subscription flows in
module 41350. It is not evidence that every protected credential action uses
`xSConfirmSecureAction`. Codewords instead use their own blocked operation and
the shared security-header mechanism. The key-alias household SMS cycle remains
evidence for the alias operation only.

## Other protected flows remain distinct

| Flow | Established static contract | Remaining gate |
|---|---|---|
| Current installation user's password | Route `/update-user-password`, chunk 9663, uses main 87294's `mkChangeUserPassword` → `xSResetPass(newPwd, numinst)`. It updates native biometric credentials as applicable and logs out on OK | Exact actor/session scope, action challenge, authorized credential replacement/re-login, HA recovery and live acceptance |
| Personal account password | Main 57375 separately defines `xSSendChangePassword(newPassword, newPasswordRepeated)` without a `numinst` argument | Personal-account workspace, verification, session invalidation and confirmation transport; do not infer installation scope |
| PIN/duress and assigned hardware | Partitioned user detail 8956 builds a changed-fields patch for `xSUpdateUserDevices`, with `code`/`codeDuress` and separate tag/keyfob/NGS identifiers, then a status operation | Supported panels/flags, target user permission, exact PIN/duress policy, bounded status and fresh readback; never combine an unintended device removal with a PIN edit |
| Trusted terminals | `REGDEVICES = 93`; lazy `GetTrustedDevices` selects UUID, alias, hardware labels, biometric/status, last-access and authorization/expiration dates. `UpdateTrustedDevice`, `DeleteTrustedDevice`, `GetPendingAuth` and `UpdatePendingAuth` are different operations | Native proof/biometric semantics, reauthorization, resource identity, expiry/time zone and owner confirmation for enrollment/revocation. `revokeOtherDevices` is not an innocuous alias edit |

The small home `GetTrustedDevices` selection has fewer fields than the lazy
terminal screen. A successful home query would not establish the full private
terminal roster. Reading pending authorization is not accepting it. No terminal,
PIN, password, subscription or consent action is added by this research checkpoint.

The subsequent [password and terminal readiness report](2026-12-03-password-and-trusted-terminal-contracts.md)
identifies the personal-service password caller's workspace header, the terminal
editor's `revokeOtherDevices` behavior, the unestablished alias-only variant and
the password expression's missing total-length ceiling. It separates private
terminal reads from trust changes and credential reauthentication/recovery.
Its isolated invented-input checks are distinct from the backend checkpoint below.

## Implementation and acceptance tracking

The [implementation plan](../superpowers/plans/2026-12-03-protected-codewords.md)
tracks pure policy, fixed private transport, shared HA lifetime, both presentation
surfaces and release/household gates. Early synthetic tests use invented words,
sessions and masked phones. Full protocol/SDK/UI/deployment acceptance is not
implied by static extraction or isolated policy coverage.

Authenticated error shape, whether each read/write/readback needs independent
verification, effective server authorization lifetime and challenge concurrency
remain unverified. Readback challenges must never replay an already accepted
write. No public asset was treated as authorization to inspect real secrets.

## Executed backend checkpoint

The complete pinned HA Core/pytest-homeassistant 2026.11.2 suite passed **3,145
cases in 53.52 seconds**. All 35 critical modules measured complete executable
lines and branches (3,444 statements, 1,210 branches). The new private policy
accounts for 227 statements/76 branches and the new fixed provider adapter for
73 statements/18 branches. The existing management client remains completely
measured after extracting its shared raw-response transport. No coverage
exclusion was added. Mypy passed 395 files; critical lint, architecture,
documentation and dependency checks passed.

The 160 new cases cover bounded old/unknown values, ASCII normalization, one-field
patches, no-op/conflict/preservation, current grants, scope/revision/session loss,
registered cancellation, expiry/restart, 64-form bounds, request substitution,
masked destinations, late SMS acknowledgement, single-use codes, accepted-write
markers and sanitized failures. Actual HA coordinator tests keep returned words
outside catalog, states, options/data and diagnostics. Existing key/history
adapter regressions passed with the shared transport changes. All provider data,
words and phone destinations in these tests are invented.

Early red runs established absent policy/transport/admission. A policy fixture
initially used the display name FAST instead of wire panel SDVFAST; correcting
that fixture preserved the production panel gate. HA fixtures also tried changing
an immutable entry domain and expected the wrong exception classes for some
failures; the corrected tests simulate a mismatched coordinator entry and retain
actual authentication/unload error semantics. Later counterexamples established
reference release, unambiguous masking and registered read-scope cancellation
before the corresponding fixes.

This checkpoint deliberately exposes no new ordinary action or codeword menu.
It contains no renderer change and no compiled-browser campaign. The unchanged
panel bundle/licenses match their locked sources; the earlier history candidate's
105 Node cases and compiled Chrome evidence belong to that unchanged consumer,
not to a new codeword UI. Archive/distribution equality, published source identity,
exact-head CI and cleanup are recorded in the owning delivery receipt.

Preflight/readback orchestration, private native/panel forms, real REST acceptance,
unsupported native proof, account-specific challenge shapes/lifetime, live word
changes and official-equivalent latency remain open. Provider acceptance alone
cannot report a saved word. The full capability goal remains active.

The subsequent [private codeword forms delivery](2026-12-03-private-codeword-forms.md)
adds native/panel interaction and readback orchestration. The backend checkpoint
above remains historical evidence for its own source; it does not describe the
later renderer or imply household codeword acceptance.
