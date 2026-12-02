# Private Wi-Fi surfaces: synthetic implementation and acceptance

Date: 2026-12-02. Branch: `feature/app-capability-implementation`.

This increment completes private Wi-Fi access in the panel and from the existing
installation-device configuration link, using the same native Reconfigure
handlers. It adds scope/expiry/conflict checks to that existing flow and an
explicit private SSID query. No household management permission, network,
credential or alarm setting was changed. The separately recorded household
runtime remains the last verified `d0a9d00`; the newer source is not deployed.
The pending key-list/cancel-only approval is not authorization for a Wi-Fi write.

## Contract and native platform evidence

The existing FAST/CU provider contracts and staged SSID readback are unchanged.
The [settings SDD](../../specs/installation-and-device-settings.md) records the
official configuration audit and prior household SSID/form observation. A
suitable reversible household network setup and a live network change have not
been validated. Open-network, QR, scanning, signal and Wi-Fi-sensing variants
remain separate contract/hardware work.

The pinned HA 2026.11.2 SDK accepts `homeassistant://` device configuration URLs.
The installed official `home-assistant-frontend` 20261028.6 URL helper resolves
that protocol to a same-origin path; the device-page consumer leaves it in the
current window. The existing installation device now links to
`/my-verisure?config_entry_id=...`, with a bounded local entry ID only. Registry
tests preserve device identity, user name and area. Native integration
Configure/options is unchanged. Actual household clicking/rollout of this new
link remains pending; registry/SDK evidence and synthetic routing are distinct.

## Reproduced defects and backend behavior

Before implementation, six native-flow cases reproduced two problems: a form
opened under one session could submit after session replacement, and missing,
false, integer-valued or extended repository confirmations could be reported as
success. The new adapter admits exactly `{"confirmed": true}` for saved-network
success, following the existing provider readback contract.

An additional real HA-manager regression proved that independent forms can
coexist for one entry. The older form could overwrite a later attempt, including
an ambiguous one. The coordinator now advances an entry-owned Wi-Fi revision
immediately before dispatch. Old forms reject before provider access; only the
dispatching form can confirm its own resulting revision. Confirmed, false and
exceptional results are covered. An unrelated device rename does not invalidate
Wi-Fi authority.

`WifiFormScope` stores only a hashed installation/panel/session identity, its
monotonic opening/deadline and resource revision. It retains no raw session,
SSID or passphrase. A form lasts strictly five minutes; input errors do not
extend it. The adapter consumes a confirmed submission before yielding and
holds no submitted network in instance fields. The coordinator rechecks scope
after authentication under the operation lock and again before publication.
Session/resource changes cannot silently rebind an old form or late result.

Native menus use positive current permissions. Missing, disabled, stale,
foreign, unloaded or mismatched entries, revoked owner/service permissions and
unknown panels fail before provider access. Private SSID results are bounded
plain text and escaped for HA's Markdown description renderer. The read form is
removed on expiry/unload, and its owned listener/timer is released. State-change
cleanup is deferred one loop turn so unsubscribing does not skip HA's other
listeners. Cancellation and failures end authority without replay.

## Panel and native parity

The bundled panel uses only HA's private REST flow creation/configuration/deletion
for these fields. Its read/change controls choose the explicit installation and
known native step. Password type, field names, flow ownership, result shape and
known terminal outcomes are checked before presenting or submitting anything.
SSID is shown only in the private view as literal text. Drafts are reset before
transport; close, expiry and disconnect clear the private state and owned flow.
No password, SSID entity, private-flow ID or session credential is published in
the catalog, attributes, entry options or integration logs. The existing public
SSID action remains an explicit administrator response for its existing callers.

Private/public controls and installation switching are mutually exclusive in
the panel, including queued stale DOM events. Entry-only native links perform a
local catalog query and no provider operation. A new route waits for an active
form/operation to end; invalid or credential-bearing routes clear selection
without falling back to another installation. No URL can submit an action.

An initial compiled-browser check caught a selector-rendering defect: the target
entry's data was selected from the link while the native select still displayed
its placeholder. Explicit per-option selected state corrected it. The corrected
consumer displayed the proper target before any action.

## Synthetic compiled-browser observations

The isolated Chrome transport has no HA/provider connection and uses invented
network/password values:

- An entry link loaded its correct target with one local catalog call and zero
  service/Wi-Fi/SMS intents. Explicit read displayed the corresponding network
  and disabled the other controls. Expiry removed the name and owned form.
- A network label containing Markdown punctuation displayed literally, with no
  link. The change field had `type=password`; Enter without the required
  confirmation dispatched nothing. Confirming and submitting by keyboard
  produced one synthetic write; a new explicit read showed the new network.
- A typed, unsubmitted form was disconnected and remounted. Password fields and
  prior SSID display were absent, with no additional read/write intent. Opening
  the key-alias form disabled both Wi-Fi actions; it was cancelled without SMS.
- An explicitly failed read showed a fixed unconfirmed message without retry.
  A 390 × 844 dark-theme form had no horizontal overflow. A console sample
  contained no error/warning records.
- Same-page navigation during a form left the original target selected/disabled.
  Closing applied the queued target using one local catalog query and no
  provider intent. An invalid link cleared the view. Revoking the synthetic
  management permission before save removed the form with zero write intents.

The main behavioral campaign used compiled bundle
`a46704523de48c3cb4d5a5ee4a2ebb36a04f3d3ebbb3382543537bdaf38cd7a8`.
The subsequent resource-revision hardening changed Python policy plus the fixed
expiry message. A focused final-bundle check
(`0f8366d0eabd65c65b86d5f8518472019981e9f27b64bc425ddd9a714eaf6895`)
again selected the linked second installation, displayed its explicit private
read, then removed the SSID and form on simulated expiry with the updated fixed
message. It recorded one synthetic read, zero service/write/SMS intents and an
empty console error/warning sample. The local server was stopped and tab closed.
Final-source transport/routing tests are recorded with the delivery receipt.
Screens/values from the household were not captured or retained. The temporary
viewport from the earlier campaign was reset.

## Verification and remaining acceptance

The pinned HA/pytest-homeassistant 2026.11.2 suite passed 2,557 cases in 71.34
seconds on Python 3.14.6. Notification complete-coverage and project gates passed.
All 25 critical modules have complete executable line/branch coverage: 2,163
statements and 792 branches. The 71 Node cases have 100% measured executable
line/branch/function coverage across six policy/controller files. Renderer
acceptance is the separate compiled-browser evidence, not that Node percentage.
Type checking covered 370 files; lint, architecture, documentation, dependency,
distribution and locked frontend bundle/license gates passed. Exact-head CI and
the final runtime archive are recorded with the delivery.

This source is not household acceptance of a Wi-Fi write or of the new native
link. No equivalent official-app operation/timing was performed in this campaign.
Opening the panel/form adds only local HA requests; the provider mapping and
existing fresh readback budget are unchanged. Deployment, eligible reversible
network acceptance, broader APP-9 families, review/promotion and the persistent
goal remain open.
