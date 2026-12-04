# My Verisure panel

This is the product panel source. Its controller uses the existing administrator
catalog and HA management services. Provider permissions, admission, readback and
shared observations remain in Python. Public device controls use WebSocket;
the embedded key-alias and Wi-Fi forms use HA's private REST reconfiguration API.
Native Reconfigure remains available, including the same explicit SSID read and
confirmed manual WPA2 change.

Reproduce the checked-in bundle using Node 24 and pnpm 10.34.0:

```sh
cd frontend
pnpm install --frozen-lockfile --ignore-scripts
pnpm test
pnpm build
pnpm check
```

The lock pins `@vypdev/ha-ui@0.1.0-next.5`, Lit 3.3.3 and esbuild 0.28.2.
Caller-owned card/button subclasses do not register or overwrite shared `vyp-*`
tags. The shipped asset includes upstream and Lit license notices. CI checks the
compiled bundle against these locked sources. HA serves local assets and an
administrator-only panel; no CDN request is made.

The `demo` files are a synthetic HA transport, excluded from the integration
artifact. To inspect the exact compiled product consumer, copy the demo files and
`custom_components/my_verisure/frontend/panel.js` into one disposable directory,
then serve that directory with a loopback-only HTTP server. The demo has two fake
installations and an explicit fake command counter, theme, failure and permission
toggles. It cannot reach HA or Verisure. This proves rendering and interaction,
not household/provider acceptance.

The panel covers physical-device aliases, partial-mode participation, chime,
an explicit program read, Comfort/weather reads and the existing protected key-alias flow. The private
controller binds an explicit installation, accepts only the known key forms,
requires a masked-phone choice and exposes a password-type code input only after
the backend acknowledges SMS delivery. Submitted values are never retained in
controller state, WebSocket messages, URLs or browser storage. Cancellation,
disconnect and a conservative five-minute local deadline discard the form and
attempt to remove only its owned flow. A late start reply is cleaned up without
reopening the form; no mutation or SMS is replayed automatically.

Remaining installation families, other protected flows and eligible household
hardware acceptance remain in APP-9. The deployed household build is recorded
separately from source and synthetic UI acceptance.

The installation-device configuration link uses HA's supported internal URL
protocol and an explicit config-entry ID. Routes contain no action or credential;
invalid routes clear selection and changes received during an operation/private
form wait until it ends. `wifi-flow.js` accepts only known private menus/forms,
requires a password-type field and an explicit interruption confirmation, and
never retains submitted credentials. Private SSID text uses the native adapter's
canonical Markdown escaping, decoded only to a literal Lit text node. Close,
expiry and disconnect discard it and remove only the owned flow. The backend
checks session, resource revision and deadline around dispatch/readback. A later
Wi-Fi attempt invalidates older forms without affecting unrelated resources.

The panel also exposes explicit panel-delay reads and confirmed allowed-seconds
editors for legacy settings and observed partition/mode resources. The catalog
and native installation-device selectors consume the same Python observations.
Every UI edit sends the complete displayed baseline as `expected`; the adapter
checks a new baseline before mutation and confirms the result by readback. The
frontend additionally rejects expired receipt times, changed choices/baselines
and late scope/disconnect responses. A failed operation performs one local
catalog reconciliation and no provider retry. The private form locks these
controls too. The synthetic demo provides both contract families, expiry and
failure fixtures; it never reaches HA or Verisure.

Comfort uses one explicit installation-scoped service read and a local catalog
reconciliation. Indoor observations and outdoor forecast are separate, with °C/%
units verified against the official client. Query receipt time does not imply a
sensor measurement time. Current values expire after five monotonic minutes;
failed/expired observations retain separately dated history. Missing, empty and
zero differ. No location, opaque provider reference or raw air-quality code is
rendered, and no automatic provider query is introduced.

Routine cards read Smart Routines, panel routines, Conéctame reminders and lock
schedules independently, using cached positive family entitlements. Their dates,
consent and unknown/empty/false states remain separate. Provider times are not
converted into a time zone or next occurrence. The preference edit sends its
exact displayed boolean; the confirmed reminder-name form sends the current
resource, definition digest and receipt. The shared result must advance before
success is shown. Renaming leaves the old collection as dated history and
requires another explicit read before a new row edit. A local expiry timer,
selection or disconnect discards eligibility/drafts without a provider query.
An unverified routine challenge directs the owner to the official app. The demo
adds independent routine reads, consent/conflict/failure/expiry and command
counters; all data is invented. See the [acceptance report](../docs/validation/2026-12-02-routine-surfaces.md).

Private activity, ALARM/EVENT inbox pages and reported category counters use three
explicit response services. The same installation-device read buttons reach
those handlers. Bodies/actors stay in the administrator catalog and literal Lit
text nodes; native states expose only receipt/count metadata. No historical row
enters the live notification hub. NEWS transport remains native and opening a
message here preserves its provider read state.

Activity filters use verified official group membership and provider wall dates.
Each explicit continuation consumes a current scope-bound cursor, merges overlap
and preserves each page's receipt time. Collections stop at 200 rows or 20 page
receipts. Exact response acknowledgements bind the published instance/source and
receipt, including capped reads. Failure, five-minute expiry, entry changes and
disconnect discard navigation/drafts; role/session changes discard backend data.
Queued routine/history callbacks also bind the clicked entry/runtime. The shared
presentation timer ages these observations without provider calls. The synthetic
demo now includes `history-fixture.js`, an independent invented page/count
transport. See [private history acceptance](../docs/validation/2026-12-03-private-history-surfaces.md).


Private users/PIN now share an owned REST lifetime with codewords. Native and panel
read/select views use the same entry owner gate and local numbered selections.
The prepared password/review/derived-duress/SMS/status/readback path is exercised
only in explicitly enabled invented fixtures; production changes stay disabled
pending the owner's confirmation-level decision. Submission clears the private
client fields before waiting. Normal coordinator updates revoke backend forms
without another provider query. See [private PIN acceptance](../docs/validation/2026-12-03-private-user-pin-forms.md).

Private terminal inventory now uses native Reconfigure and the same panel REST
flow. Service 93/current owner and HA administrator gates precede an explicit read;
selection uses local ordinals, UUIDs stay private and reported dates/status do not
infer trust. Ordinary OTP requires delivery ACK; native device/biometric proof
ends with official-app intervention. The independent `terminals-fixture.js` has
ordinary/SMS/empty/unknown/native-proof/send-failure/read-failure scenarios. No
terminal mutation, background poll or provider connection belongs to this fixture.
See [terminal evidence](../docs/validation/2026-12-03-private-terminal-inventory.md).
