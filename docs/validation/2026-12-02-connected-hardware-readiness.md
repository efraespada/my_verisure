# Household connected-hardware readiness

Date: 2026-12-02, Europe/Madrid. Build: `64ec4f3`, HA Core `2026.11.3`.
This read-only follow-up follows the [completed protected alias cycle](2026-12-02-protected-key-alias-ha.md).

## Scope and evidence

The owner authorized inspecting the official web session, the native My Verisure
app and Proxyman traffic limited to `customers.verisure.es`, plus temporarily
enabling HA management for these reads. The owner clarified that the reported
lock and video cameras belong to other HA integrations.

| Resource | Observation | Acceptance consequence |
|---|---|---|
| Panel | A fresh HA `get_entry_exit_delays` read returned the four legacy mode fields and allowed-value lists, without a partition payload | Legacy reads remain verified. A compatible partitioned Verisure target has not been established |
| Comfort | HA `get_comfort` returned `devices: []` and a forecast. The official native `Comfort` query also returned `xSComfort.res: OK` and an empty devices list. The owner's welcome-screen crop shows the forecast card | Outdoor weather is available. Environmental hardware and threshold acceptance still need an eligible Verisure resource |
| Video camera | HA registers Reolink Elite WiFi, model W740, under Reolink; Frigate provides additional camera records. The owner confirmed these are the previously reported cameras | They do not supply a household target for validating the Verisure/Arlo media contracts |
| Lock | HA registers a Nuki Smart Lock Ultra, model 161, under Matter. The owner confirmed this is the previously reported lock | It does not supply a household target for validating Verisure Smartlock/Danalock contracts |
| Physical inventory | My Verisure retained 22 devices and 28 entities | Existing HA identities remain available |

The local My Verisure registry includes one hub, one control panel, five photo
detectors, five perimeter photo detectors, eight ShockSensors, one TI and one ZR.
Other integrations' records are not proof of provider entitlement or protocol
compatibility. No foreign device was addressed through a Verisure command.

## Official-client observations

The official web session returned to login. Selecting the native navigation
control reloaded its home view, reproducing the previously documented automation
limitation. No alarm control was activated. Two inspection images were clipped
to unlabeled button icons only; private screens were not retained.

The bundled official Proxyman CLI exported only the authorized domain into a
private temporary directory. The extraction kept operation names, field names,
list counts, result codes and timings. It discarded authentication operations
and deleted the temporary HAR before returning. No request headers, variable
values, credentials, codes, tokens or household labels were retained.
See [Proxyman's domain-scoped export contract](https://proxyman.com/docs/command-line).

The observed official `mkInstallationList` returned one installation.
The official `Comfort` HTTP request completed in 515.71 ms. This is a captured
request duration, not a complete user-visible operation time. The HA screen
observation is not a comparable phase measurement, so latency parity and
redundant-request analysis remain open.

## Temperature, humidity and the welcome-screen locality

The owner reported temperature and humidity at the bottom of the native welcome
screen and supplied a cropped view. The observed `xSComfort` response has
`forecast.city`, integer `currentTemp` and `currentHum`, and five
`forecastedDays` with dates, weather codes and maximum/minimum temperatures.
The reported locality matches the forecast's city field. The `devices` list is
empty in this captured response.

The public [Comfort client module](https://customers.verisure.es/3.9.0/static/js/4097.55ff46ce.chunk.js)
constructs the forecast card from the city and current weather fields; the
separate device-card builder uses device alias and status. This agrees with the
owner's crop. Treat this observed card as outdoor weather. Other sensor sources
would require their own payload and UI correlation; this one empty list does not
prove their absence throughout the app.

The provider's locality selection has not been verified. Preserve its provenance
and keep weather locality separate from HA areas and indoor device identity.
The private locality label and the owner's screenshot are not copied into Git.
The [structured observation](2026-12-02-comfort-observation.json) records the
response shape, displayed units and inspected asset hash without private values.

## Final state and continuation

The two manual HA provider reads were separated by more than 30 seconds. They
made no provider setting changes. Management returned to disabled, push remained
enabled and polling stayed at 10 minutes. The final Core sample contained 45
My Verisure entries, zero errors and zero provider request pauses.

Continue the panel, shared permission policies, automation authorization,
private history and independently supported management work. Keep partitioned
panel, connected Verisure media, Verisure lock, non-empty Comfort, appointment
and guided-battery acceptance synthetic until an eligible resource or case is
available. Validate each new transport and entitlement before advertising it.
