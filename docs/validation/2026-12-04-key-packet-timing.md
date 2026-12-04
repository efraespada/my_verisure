# Keyring and key-alias transport timings

## Measurement boundaries

The logger `custom_components.my_verisure.core.api.key_packet_timing` emits an
optional DEBUG record for fixed provider key inventory, mutation, status and
shared OTP send documents. It records the operation name, HTTP status, whether
there was a redirect and these monotonic durations.

| Field | Finish boundary |
|---|---|
| `gate_ms` | Origin gate admission, measured from entry into the low-level transport |
| `headers_ms` | Final HTTP headers, measured from aiohttp request start |
| `body_ms` | Buffered HTTP body receipt, measured from aiohttp request start and before JSON decoding |

An unread or missing body has no body sample. The status is an HTTP result.
Provider success, a GraphQL challenge, a write result and rendered UI completion
are separate observations. Fields include no URL, headers, variables, body,
alias, phone, session data or resource identifier. This adds no provider call.
The shared OTP send label can also occur in other protected flows.

Use the same successful, non-redirected provider operation and comparable
conditions on both clients. Proxyman's HTTP duration compares to the transport
phase, while a separately timed visible roster includes authentication if it is
needed, pacing, processing and rendering. HA's gate delay and a human pause to
enter an SMS code do not belong in the HTTP comparison. Decode, native device
registry work and local browser time stay outside `body_ms`.

## Synthetic verification

An actual aiohttp loopback request with invented credentials and aliases proves
the header and body boundaries, the absence of private fields in the timing log,
and the single request for a non-redirected lookup. The redirect case is marked.
The denied request reports the HTTP status without a body measurement. The
disabled logger, unknown document, streaming request and blocked gate produce
no timing record.

The paced alias confirmation passes its original verification deadline to the
fresh preflight lookup. If the deadline elapses during local pacing or shared
provider admission, confirmation stops before opening an HTTP session. If it
elapses after the lookup is dispatched, the protected write stops before
dispatch. A completed write still requires an independent read.

The focused transport, key-management, inbox and Home Assistant tests passed
642 cases with the Core 2026.11.3 source loaded.

## Household status

The earlier household Keyring appeared in approximately 1.1 seconds in Chrome.
That sample starts at the user action and ends at the visible list. The
authorized-domain Proxyman sample contained no captured Keyring lookup. This
delivery adds a timing boundary for a future matched run. No new household
timing, deployment or provider operation is recorded here.
[Household Keyring validation](2026-12-04-keyring-household-ha.md) · [Private HTTP and capture review](2026-12-04-keyring-private-http.md)
