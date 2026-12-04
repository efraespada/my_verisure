# Private Verisure installation contract

## Public official web source

The Spanish 3.9.0 `/contracts` route uses the selected installation's
owner role and service 512. Its provider selector matches the
`contractProvider` attribute in the authorized service's generic
configuration. The public route recognizes `vDoc` and `ironMountain`.
The app also reads a remote `force_vdoc_provider` flag that can replace
the Iron Mountain branch with VDoc. An explicit `vDoc` entitlement
selects VDoc in either flag state.
[Official main bundle](https://customers.verisure.es/3.9.0/static/js/main.92db4f09.js) · [Official contract screen](https://customers.verisure.es/3.9.0/static/js/3096.380fdf1a.chunk.js)

The exact VDoc query is `GetVDocContract` with `numinst: String!` and
`xSGetVDocContract { data }`. It supplies the returned inline PDF to
`viewPdfBase64`. The app's download click calls `xSVDocContractViewed`
for the GB journey only. The Spanish copy in HA uses the read. The
separate Iron Mountain list uses `xSGetContractList`, with the selected
document handle and signed-in provider identity supplied to
`xSGetContract` for PDF delivery. A current rollout configuration
source is required to admit the Iron Mountain lane.

The Spanish help guides users through SMS verification for their copy.
The public shared authorization interceptor offers ordinary OTP for a
recognized operation challenge, calls `mkSendOTP` and replays the
original operation using its bound `Security` header. The VDoc operation
is eligible for that interceptor. Native terminal or biometric proof
still follows the official app.
[Official billing and contract help](https://www.verisure.es/cliente/facturacion) · [Shared OTP evidence](2026-12-03-protected-administration-contracts.md)

| Asset | SHA-256 |
|---|---|
| Main | `08415ec41c6341df5a713a181153dadbf0cda380d3ba50e23f00a30722063b23` |
| Contract screen | `502252cbc9bd6f1295b06e9223b0be21c5427eef924395e36745152efb235110` |

## Synthetic candidate acceptance

- The installation-device button links to the same explicit download in
  the My Verisure panel. The fixture confirms one initial VDoc query.
  An ordinary challenge offers masked choices. An explicit send produces
  one `xSSendOtp`. Only provider acknowledgement opens the private code
  field. Verification replays the exact VDoc query with the original
  hash and submitted code, then validates the resulting PDF. Direct
  access, an empty document and official verification each have distinct
  results.
- Tests cover malformed responses and forms, wrong HA actor or provider
  session, concurrent requests, repeated codes, timeouts, permission
  loss and cancellation during the PDF request. The dialogue holds the
  challenge in memory and expires after five minutes. Every attachment
  request uses the fixed Spanish provider origin, disabled redirects,
  bounded reads, and a private uncacheable PDF up to 8 MiB.
- Chrome exercised the compiled Spanish panel with invented data.
  Opening the device-link route made zero requests. The click opened
  the two masked destinations, acknowledged one explicit SMS and
  displayed the password input. Verification delivered exactly one
  expected PDF to the browser. Revoking the administrator permission
  removed the section.
- The pinned Core 2026.11.2 suite passed 5,870 cases. The new
  application policy, provider adapter, HA view and native button have
  complete measured executable line and branch coverage. The Node suite
  passed 307 cases with complete line, branch and function coverage.
- Core 2026.11.3 passed 78 compatibility cases across VDoc, invoices and
  terminal inventory. An isolated boot served the packaged panel exactly
  and required authentication on the contract endpoint. The rollback boot
  served the prior panel and returned HTTP 404 for the contract route.
  All 305 candidate runtime files matched the Git index. Candidate ZIP
  SHA-256 `4a63f60f3df1940827a6581129f2d77b3125ccf322f069e045ed86a54a832c5c`.

## Household acceptance

Household service-512 VDoc entitlement, a live challenge or direct copy,
and equivalent app/HA timings remain pending. The evidence uses public
assets and synthetic documents.
