# Installation contact verification status

## Public official web source

The 3.9.0 installation contact form at `/users/edit-contact-data` reads
`emailProcessStatus` and `phoneProcessStatus` from `xSGetSrvCommData`. It
interprets `IN_PROGRESS` and `FAILED` as requiring attention and asks for
verification for `SOFT_VALIDATED` or `UNKNOWN`. It derives aggregate form
flags from both channels. A UI fallback displays a generic validated icon when
its validation-needed flag is false. This fallback does not establish a
provider status that guarantees verification. HA reports the documented statuses
individually and shows no confirmed status when the source has no recognized value.
[Official main bundle](https://customers.verisure.es/3.9.0/static/js/main.92db4f09.js)
· [Official installation contact form](https://customers.verisure.es/3.9.0/static/js/1995.22fc7781.chunk.js)

The main asset SHA-256 is
`08415ec41c6341df5a713a181153dadbf0cda380d3ba50e23f00a30722063b23`.
The contact form SHA-256 is
`063b3552c7287570536b9227be0758c7ab1398a44374bda631ae2140884b3237`.
The separate confirmation-link screen SHA-256 is
`9146e28098521449fc8393d668c93803c22339be21f2f677e2e7dfb368ab1eb9`.
[Official verification-link screen](https://customers.verisure.es/3.9.0/static/js/9951.f99acbcf.chunk.js)

The form submits email, optional phone and language together in
`xSUpdateSrvCommData`, with an optional operator in the staff case. Its
verification action calls `xSVerifyContactData` separately. The linked route
has distinct contact validation OTP and authenticated channel verification
documents. These require the matching channel/UUID and journey. The public
source does not establish a safe destination selection, cross-client consent,
delivery acknowledgement or postwrite verification contract for HA to resume
either contact change. Neither route is the installation-language mutation.

## Synthetic candidate acceptance

- The existing native button opens **Installation contact details** in the
  My Verisure panel. Opening it makes zero provider calls. Its explicit
  authenticated `no-store` read adds two scalar status fields to the existing
  language read, with no request for address, number or pending destination.
  The catalog, device state and native link contain no contact observations.
- Tests check the exact wire projection and independent statuses, including
  payloads that inject private strings and a future unknown status. Missing
  or malformed language options do not hide known contact states and do not
  issue a language review. A status change between language review and
  preflight does not invalidate the language baseline. The postwrite read
  updates both statuses without adding a provider call.
- The compiled Spanish panel first rendered email verification in progress
  and failed phone verification. Hide removed both rows. A reread showed
  an unreported email status and a phone requiring verification with the
  language unavailable. A simulated provider challenge replaced the earlier
  statuses with guidance to verify access. The fixture counted one request
  for each explicit read.
- The pinned HA Core 2026.11.2 suite passed 5,546 cases, including all 49 in
  the focused run. The updated application projection, HTTP view and provider
  builder and client have complete executable line and branch coverage. The
  frontend passed 264 cases with complete measured line, branch and function
  coverage. The 273-file package passed isolated replacement and rollback to
  all 188 previous runtime files with the synthetic configuration preserved.
  Candidate ZIP SHA-256
  `06e263616e870e9d014623cfd6a573dc3acfcce31d61cba2adcdc4124e7bc216`.

## Household and write gates

Actual provider status values and app/HA timing are pending on the household
installation. The status view does not send verification links or start SMS.
Writes need authenticated channel identity, preservation of untouched contact
data and language, an exact confirmation scope and independent readback.
