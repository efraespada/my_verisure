# Installation, panel, sensor and network settings

- Status: Draft
- Date: 2026-11-24
- Catalog capability ID: installation-and-device-settings
- Delivery: System information, installation doorbell destinations, interactive SVK sound settings, supported aliases, sensor modes, chime, delays, manual WPA2 configuration and private panel Wi-Fi signal on the management branch
- Last verified: 2026-12-04, public Wi-Fi signal, FAST/CU transport and synthetic HA acceptance. Household FAST program, delay and SSID evidence are recorded separately.
- Owners: My Verisure maintainers
- Scope: Installation, device, alarm panel and network configuration
- Required review gates: behavior, architecture, testing, documentation, security/operations
- Open decisions blocking readiness: Effective ranges and writes by panel, chime and reader evidence, alias and network variants, sensor suspension and hardware-specific controls

## 1. Executive summary

Expose settings supported by the exact panel and device. Keep configuration separate from alarm actuation. Confirm writes against the provider and collect network secrets only in a private form.

## 2. Problem, current behavior and evidence

The branch implements remote device rename, sensor-mode read/write, ShockSensor chime, legacy and partitioned delays, SSID read and manual WPA2 configuration. The household FAST panel confirmed contact participation in both partial modes, all four legacy delay reads and the current SSID. It displayed the private Wi-Fi form. No equivalent write was verified there. A fresh 2026-12-02 HA read again returned the legacy four-field delay contract; a compatible partitioned Verisure target remains unverified. [Management guide](../docs/user-guide/installation-management.md) · [Earlier deployment evidence](../docs/validation/2026-12-01-installation-management-ha.md) · [Hardware readiness](../docs/validation/2026-12-02-connected-hardware-readiness.md)

The branch now also exposes explicit private Wi-Fi reads and manual WPA2 changes in the panel. The existing installation device's internal configuration link selects that entry in the same administrator panel; native Reconfigure retains the same private read/change handlers. Native menus use current positive capabilities. These source/UI changes are synthetic acceptance and are not installed in the household runtime. [Private Wi-Fi surfaces](../docs/validation/2026-12-02-private-wifi-surfaces.md)

The native app and supplied screenshots showed two independent partial-mode checkboxes, fixed Total, the per-contact and general chime screens, the physical bell dependency and both entry points to delay settings. The Wi-Fi list requested phone location and still allowed manual network entry with permission denied. [Screen audit](../docs/technical/2026-11-24-configuration-screen-audit.md)

The official service-94 system information screen reads the selected panel
type, version and installation date. The panel and the native installation card
share one private, on-demand read of those three fields. Missing fields are
shown as unreported. The civil date is displayed as supplied by the provider.
[System information evidence](../docs/validation/2026-12-04-system-information.md)

## 3. Actors, surfaces and terminology

A Verisure owner and HA administrator choose an installation, device and setting. Panel family, service entitlement, per-device permission and locally verified support are separate inputs. “Sensor participation” means the saved program for an arm mode. “Chime configured” describes a sensor setting, while actual sound depends on the panel.

## 4. Goals, non-goals and fixed invariants

- SET-1. Derive controls from the concrete panel, device, service and permissions.
- SET-2. Validate four legacy delays or the effective ranges for the selected partition and mode.
- SET-3. Map provider participation codes in the adapter. Preserve independent partial modes, fixed modes and current arming state.
- SET-4. Keep sensor chime, panel bell, doorbell, panel volume and reader flags separate.
- SET-5. Resolve SSID, signal and network changes from their own contracts. Use a private, transient Wi-Fi credential form.
- SET-6. Confirm writes with provider evidence. Require explicit bounds, expiry and recovery for sensor suspension.
- SET-7. Preserve identity and local presentation across alias or language changes. Reject stale or conflicting edits.

An authorized setting test does not authorize interior-total arming.

## 5. Current versus intended journey

```mermaid
flowchart LR
    A[Discover setting for the panel and device] --> B[Read current value and allowed inputs]
    B --> C[Confirm typed edit]
    C --> D[Provider confirmation]
    D --> E[Read back setting]
```

The branch panel and native configuration entities share supported device controls. Entry/exit times also use one entry-owned result model: the installation panel and the existing installation-device page offer an explicit read and permitted selectors. No discovery query is made. Partition selectors appear only for observed stable partition/mode resources. These delay surfaces have synthetic acceptance; household delay writes and partitioned hardware remain unverified. [Delay controls](../docs/validation/2026-12-02-panel-delay-controls.md)

## 6. Functional behavior and state model

| Area | Provider contract and state |
|---|---|
| Legacy delays | `xSGetPanelConfig`, `xSUpdatePanelConfig` and status variants. Four fields represent total and partial entry and exit. The observed legacy read sends the login user |
| Partition delays | `xSGetAlarmPartitions` and `xSUpdateAlarmPartitions` with status. Service 511 and an observed mode ID. Keep other mode settings and use the panel's allowed values |
| Participation | `xSGetDeviceProgram` and `xSUpdateDeviceProgram` with status. Map `TOTAL`, `PARTIALDAY` and `PARTIALNIGHT` from provider data to UI equivalents |
| Alias | `xSUpdateDevice` and status cover supported FAST/FSW devices. One `xSDeviceList` preflight resolves the exact device and a second read confirms a completed change. Interactive installation alias uses service 90, a minimized `xSGetInstallationFullData` read and `xSUpdateInstallationAlias`. Connected-camera settings have separate eligibility gates |
| System information | `xSGetSystemInformation` with service 94. Bound to the current HA administrator, Verisure owner, installation and session. The three technical fields travel over authenticated private HTTP and clear on expiry, navigation or loss of grant |
| Chime and reader | `xSUpdateChime` and status are implemented for supported ShockSensors. A private `xSGetDoorbellConfig(numinst)` read maps reported doorbell destinations to known VV keypads when the installation has an enabled VK reader with a reported button flag and service 508. `xSEditDoorbellConfig` targets a reader trigger whose readback remains unverified. A separate owner-scoped filtered VK inventory reads `quickLocking` on partitioned panels. A complete selected roster enables the reviewed installation-wide `xSUpdMokSetting` edit with status and independent filtered readback. The panel bell retains its own acceptance gate |
| Audio | A private `xSGetSVKConfig` read selects one active registered `VV` keypad with service 508. Entry/exit and general sounds use 62, 70, 77 or 85 dB. Voice uses 67, 75, 82 or 90 dB. A complete reviewed configuration allows `xSUpdateSVKConfig` and `xSUpdateSVKConfigStatus`, followed by an independent read of all three levels and the keypad identity. Physical sound effects and live timings need an eligible device |
| Network | `xSGetConnectionConfig` and `xSGetWifiConnectionFast` cover reads in their families. FAST and CU WPA2 setters use distinct confirmation and SSID readback |
| Signal and Wi-Fi sensing | FAST and CU have a private on-demand signal measurement with a four-level provider scale and an ordinary `xSStatus` Wi-Fi connection grant. `xSGetDeviceConfigsWifiSensing` requires separate field, hardware and meaning verification |
| Sensor suspension | Service 98 provides the private `xSGetDeviceScheduler` read for the whole installation or one registered detector. Only the detector-specific response supplies its active flag. Changing protection with `UpdateSensor` requires independently verified effects and restoration |

Inspected FAST defaults included entry [30, 45, 60] and exit [60, 75, 90, 120] seconds. Another branch showed [30, 60, 90, 120]. Validate effective options and overrides from the selected panel. Unknown and stale fields stay distinct from confirmed values.

Interactive delay edits require a complete, current baseline for the concrete resource. Legacy edits send all four fields; partition edits preserve the other field and every unrelated mode. Both accept an optional complete `expected` baseline in the existing action API; the panel and native selectors always supply it. The adapter reads the current program before mutation, rejects conflicts, skips same-value writes and requires a fresh matching read after a mutation. Mutation status alone never confirms legacy settings. Current observations expire after five minutes, while successful history retains its original time. A partition write does not re-date other modes or the full-inventory receipt.

The shared physical-device alias action requires a unique provider code and
the same installation-scoped physical identity in each fresh inventory.
A same-value request needs one read. A change confirmed by the panel still
needs a matching read before HA publishes the alias. Conflicts preserve the
displayed baseline until the next inventory observation. Automation retains
its existing opt-in and reports intervention on verification challenges.
[Device alias readback evidence](../docs/validation/2026-12-04-device-alias-readback.md)

Partial day and night have four combinations. Fixed Total and fixed exterior stay read-only. Confirm the whole sensor program before and after a targeted write. Keep `chime_enabled`, the `doorbellButton` capability and physical panel bell state distinct. If the panel bell cannot be read, chime effectiveness stays unknown. A single-device chime action targets one device.

The suspension overview and detector view send one explicit private read each.
The overview preserves reported entries even if their detector cannot be
matched in HA. Only an explicit empty list shows the empty result. A selected
detector uses the exact official zone and rejects rows addressed to another
device. An explicit inactive flag with a matching row reports a suspension.
An inactive flag without a row, omitted flags and incomplete detector results
remain unknown. The reported date and time are civil values. The receipt time
records arrival in HA. None of these fields authorizes a protection change.
[Public and synthetic evidence](../docs/validation/2026-12-04-sensor-suspensions.md)

The doorbell read reports installation-wide keypad destinations. Known empty
and unreported bindings are distinct. Unmatched destinations are counted
without publishing their identifiers. The panel and the native installation
and compatible reader links share the same explicit read. A matched keypad
confirms a reported configuration destination. Effective sound, a particular
reader's trigger and the setting's write semantics need further evidence.
[Doorbell routing evidence](../docs/validation/2026-12-04-doorbell-routing.md)

Registered readers on the eligible partitioned panels expose **Closing
the door without authentication** through the same private read in the
panel and their device links. The installation card also links to the
shared section. One `xSDeviceList` request with type VK yields literal
enabled, disabled or unknown settings per attributed reader. Empty,
complete, mixed and incomplete inventories retain different meanings.
The roster reports a configuration value. A complete, attributed roster
also enables an explicit review of a new value for all readers. A fresh
read compares the baseline, the installation-wide operation changes only
the requested flag, and a second read confirms the exact roster and all
values. Same-value requests stop at the fresh read. The review token
binds the current administrator's browser and provider scope for up to
five minutes. Physical behavior and individual-reader updates have
separate acceptance. [Reader quick-locking evidence](../docs/validation/2026-12-04-reader-quick-locking.md)
· [Reviewed edit evidence](../docs/validation/2026-12-04-reader-quick-locking-edit.md)

SVK sound reads retain the official keypad `zoneId` from the ordinary
inventory packet. The selected keypad's physical reference, current owner
session, active visible service 508 and enabled HA device authorize a single
request. The response must match the selected zone and any known serial. The
three reported settings are forwarded without local tone or siren telemetry.
Unknown settings stay unknown. A complete set of presets and a reported
serial enable a five-minute review bound to the current administrator,
installation, provider session and keypad. Save consumes the review and
checks a fresh fingerprint of the original levels and serial. A no-op needs
only that preflight. A changed value sends the three presets to one zone, waits
for provider completion and requires a fresh match for all three settings
and the serial. An interrupted or unconfirmed save requires a new read. A
verification challenge directs the administrator to the official app.
[Sound read evidence](../docs/validation/2026-12-04-svk-sound-levels.md) · [Sound edit evidence](../docs/validation/2026-12-04-svk-sound-edit.md)

The installation alias uses one private entry/session/actor review and a fixed
service-90 owner query. The read checks the provider installation number before
displaying its alias. Blank or unreported aliases may be set explicitly, and
the official input limit is 15 UTF-16 code units. HA also requires printable,
nonblank input, renders the text literally and preserves the exact submitted
value when comparing readback. The editor uses a five-minute, single-use review
of the confirmed alias, with preflight and independent readback under the entry
operation lock. A no-op needs only the preflight read. No HA name, area,
identifier or config entry title is written. The provider does not expose a
conditional revision in the observed mutation. [Installation alias evidence](../docs/validation/2026-12-04-installation-alias.md)

Manual WPA2 is the current supported HA form. Official open-network or QR options need individual review. Phone scanning may depend on location and hardware. Manual entry remains independent of mobile location, camera and the HA host's radio.

Private Wi-Fi forms bind installation, panel, authenticated session, resource revision and a strict five-minute deadline. A confirmed submission consumes the form before dispatch; scope is checked again after authentication under the operation lock and before publishing the verified result. A dispatched Wi-Fi attempt invalidates other older forms even if its outcome is ambiguous; unrelated device changes do not age this resource. A private read displays bounded, escaped SSID text only in its owned form. Expiry, cancellation, disconnect and entry unload clear the form and owned handles. No public credential action, SSID entity or password attribute is introduced, and no operation is replayed.

### Panel Wi-Fi signal

The explicit diagnostic requires a fresh positive `wifiConnected` receipt
from the existing alarm poll, the current panel and session, live service 509,
and an enabled installation managed by an HA administrator and the Verisure
owner. The receipt expires after one scan interval plus one minute. A network
configuration attempt invalidates it. The panel and the native installation
device share the same control and measurements. An older status schema falls
back to its existing power and alarm fields after rejecting the Wi-Fi field.

One diagnostic start and bounded status polls use the exact provider
reference. FAST/FSW displays the reported levels only with positive router
connectivity. FAST router loss and the provider's disconnected code stay
distinct from unknown results. The private view clears five minutes after
the explicit request, on navigation, or on loss of the current grant. Shared
provider admission controls pacing, and a challenge after acceptance directs
the user to the result in the official app.
[Public and synthetic evidence](../docs/validation/2026-12-04-wifi-signal.md)

## 7. User-facing configuration

Management is disabled by default. Keep secret Wi-Fi input in **Reconfigure**. Supported devices use remote-name text, partial-mode/chime switches and an explicit program-read button. The existing installation device offers **Read panel times** and allowed-seconds selectors when eligible. For an eligible owner, **Open Verisure installation alias** links to the same explicit read and edit used in the panel. Controls require a current baseline and a supported proposed value.

The native installation and detector links open the same **Verisure sensor
suspensions** section. The detector link selects that detector and waits until
the administrator presses the read button. The view and its volatile receipt
require an active HA administrator session, a current Verisure owner scope,
enabled installation management and visible active service 98.

## 8. Clean Architecture design

`management.py` holds action, mode, Wi-Fi and delay policies. `management_client.py` and `management_queries.py` hold provider mapping, status phases and readback. The HA service layer and config flow project those contracts. Reuse shared admission, session ownership and registry references.

The branch `device_management_state.py` and HA `management_results.py` share timestamped device observations between the catalog and intended native controls. Exact intents/results, session changes, expiry and failed publication have synthetic coverage. Confirmed aliases publish under the existing generation/operation locks; only a subsequent accepted inventory read reconciles their metadata. Alarm-only refreshes do not re-date device settings. [Shared result implementation](../docs/technical/2026-12-02-shared-device-results.md)

`panel_delay_change.py` owns immutable legacy/partition edit validation and expected-state comparison. `panel_settings_state.py` owns bounded per-resource observations and single-use session-scoped intents. `panel_settings_results.py` owns only HA notification/expiry handles; the coordinator publishes under its existing operation/publication locks. The local catalog, `panel_management_entities.py`, native `select.py` and frontend consume the same observations and management actions. They introduce no provider polling or durable setting cache. The new critical modules join the executable line/branch complete-coverage gate.

`wifi_form.py` owns the credential-free private-form scope and resource revision checks. `wifi_config_flow.py` owns native form transitions, owned expiry/unload handles and exact result admission. The coordinator serializes and checks the scope around the existing provider port; `management_links.py` produces entry-only internal URLs. The panel's `wifi-flow.js` accepts only known private REST steps and drops drafts on submission/closure. Public catalog metadata exposes an eligible private action name, never an SSID, passphrase or private-flow handle. The new policies/adapters join the complete executable line/branch gate.

## 9. UI/UX and content contract

Identify the device, mode or partition affected. Show unknown sound effectiveness when the physical bell state is unavailable. Describe network interruption before submitting Wi-Fi changes and expose readback or an unconfirmed outcome afterwards. Use accessible labels and accepted values in both desktop and mobile layouts.

## 10. Failure, recovery and cleanup

Keep confirmed values with their timestamps after errors. Re-read after an ambiguous delay or network change. Do not retry a write automatically after connectivity loss. A future suspension flow must establish panel protection on cancellation, restart and timeout.

## 11. Security, permissions and privacy

Resolve role, service and target under the active session. Keep the passphrase out of actions, attributes, diagnostics, traces and durable configuration. Return SSID only in private reads. Keep PIN-bearing or protection-reducing steps behind their own explicit intents.

## 12. Observability and operations

Read radio-backed settings on request. Share request pacing across settings and alarm operations. Record phase, safe outcome and elapsed time. The two HA navigation paths for a setting should share one model and read budget.

## 13. Compatibility, migration, rollout and rollback

Support only the concrete variant proven for each family. Preserve entity and device IDs, labels, areas and local aliases. Validate reads before writes. Handle provider Wi-Fi changes as independent of code rollback.

## 14. Testing strategy and numeric budget

Current synthetic tests cover eligibility, data types, status transitions, preservation, pacing and recovery. The planned 44-case matrix includes 28 core permission, type and failure variants and 16 presentation variants for four day/night combinations, fixed/absent modes, chime dependencies, manual Wi-Fi and QR paths, duplicate delay entry points and local versus remote names.

## 15. Documentation and discoverability

Document supported panel and action matrices, the private Wi-Fi workflow, chime prerequisites and responsive configuration entry points. [Management guide](../docs/user-guide/installation-management.md) · [Capability catalog](CATALOG.md)

## 16. Acceptance scenarios

| Requirement | Given / When / Then |
|---|---|
| SET-1 | Unsupported chime, reader or mode controls are omitted |
| SET-2 | Unavailable delay values fail before transport and both navigation paths describe the same values |
| SET-3 | Editing night participation preserves day and sends no arm command |
| SET-4 | Unknown bell or reader state stays unknown and the sensor action stays scoped |
| SET-5 | Manual WPA2 works with location permission denied and cancellation sends no write |
| SET-5 | After an ordinary connected status, one explicit FAST or CU measurement displays a level, a reported disconnection or an unknown result. Revocation prevents publication |
| SET-6 | A reference remains pending until provider confirmation and state readback |
| SET-6 (suspension reads) | One explicit read obtains the installation list or the selected detector. An unmapped aggregate row stays anonymous. A foreign result or revoked permission discards the selected response. Missing fields never show a confirmed active detector |
| SET-7 | A stale alias or language edit reconciles without changing identity or local settings |

## 17. Requirements traceability

| Requirements | Ownership and evidence |
|---|---|
| SET-1–3, SET-5–7 | Management policies, provider adapter, actions and config flow. See `test_management_client.py` and `test_management_services.py` |
| SET-5 for panel signal | `wifi_signal.py`, the shared panel observation model, fixed Wi-Fi signal operations and private HA view. See `test_wifi_signal.py`, `test_wifi_signal_ha.py` and `wifi-signal.test.js` |
| SET-4 and missing variants of SET-5–7 | Hardware-specific contract and presentation work described in §6–9, with tests planned in §14 |

## 18. Implementation or maintenance sequence

Verify a compatible partitioned panel's effective range and authorized read-only behavior when available. Confirm reversible legacy settings before publishing wider support. Validate Wi-Fi against a suitable reversible setup. Resolve hardware-specific sound, diagnostics, alias and suspension contracts before adding new controls.

## 19. Definition of Done

- [ ] Each supported setting has panel, permission, scope and confirmation evidence.
- [ ] Setters cover same-value, conflicting, cancelled, ambiguous and confirmed results.
- [ ] Private fields stay out of public HA state and logs.
- [ ] Tests cover migration, pending states, UI, rollback and supported live evidence.

## 20. References and decisions

[Official configuration guide](https://www.verisure.es/cliente/configuracion-sistema) · [Physical inventory](physical-device-inventory.md) · [Shared management foundation](app-management-foundation.md) · [Protected administration](protected-account-administration.md)

The branch [device panel and native controls](../docs/technical/2026-12-02-device-panel.md) share the existing physical-device services, permission gates and confirmed observations. Aliases use a native configuration text entity; day/night participation and chime use nullable switches, with an explicit read button. Controls are unavailable when management or current permissions are absent. Synthetic coverage includes real HA platform dispatch and mobile/keyboard rendering. The corrected household rollout and paired panel/native program reads are verified in the [household report](../docs/validation/2026-12-02-device-panel-ha.md). Day/night values agreed, native expiry/history was visible, and management returned to disabled. The household offered no device mutation controls. Live write eligibility and equivalent provider timing remain pending.
