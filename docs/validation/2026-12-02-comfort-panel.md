# Comfort and outdoor weather panel: synthetic acceptance

Date: 2026-12-02. Branch: `feature/app-capability-implementation`.
This increment adds an on-demand panel view of the existing `get_comfort` action.
It introduces no provider contract, write, automatic read or weather entity.
The household remains on the separately recorded
[key-frontend rollout](2026-12-02-inline-key-alias-ha.md); these Comfort cards
have not yet been installed or queried there.

## Official contract evidence

The retained public [Comfort module](https://customers.verisure.es/3.9.0/static/js/4097.55ff46ce.chunk.js)
matches SHA256 `e0f82d774e17249bb6ac5040744142010cd9b3610c45b8fa026f589fcee9cd6e`.
Its separate indoor-device and outdoor-forecast builders both format temperature
in °C and humidity as %. This supports those display units for the implemented
fields; it does not establish a household indoor sensor or measurement age.
The [earlier correlated observation](2026-12-02-comfort-observation.json) remains
the live forecast-only response/UI evidence. The locality value and owner's crop
are not retained in Git or assigned to an HA area.

## Behavior and transport

The entitled read button sends one existing `get_comfort` service call with the
explicit selected `config_entry_id`. The public operation lock prevents duplicate
reads and selection/device changes while pending. The private form locks this
button too. A subsequent catalog refresh is local and does not query Verisure.
Current catalog permission and scope are checked before publishing the response.
Selection, disconnect or revoked/unknown permission clears the observation.

The bounded projection retains only display aliases, finite temperature/humidity
and valid daily forecast labels and minima/maxima. Zero remains zero, missing or
invalid readings stay unknown, and unavailable inventory differs from an empty
list. City, opaque device references, raw air-quality codes and unlisted fields
are omitted. No measurement timestamp is invented: the displayed time is when
the query result was received. Current observations expire after five monotonic
minutes; expiry or a failed read presents separately dated successful history.
There is no automatic retry or provider refresh.

## Synthetic visual observations

The compiled ha-ui consumer at `0636a97` was exercised in an isolated Chrome demo:

- Opening/selecting an installation made zero provider-service commands. The first
  explicit query returned no indoor devices and a separate 6 °C / 100 % forecast
  with daily minima/maxima. No provider locality appeared.
- Switching installation cleared the old readings before another explicit query.
  A non-empty indoor fixture displayed 0 °C and 0 %, while a second sensor showed
  unknown readings. The outdoor values remained separate.
- Explicit expiry showed dated history marked expired. A failed next query showed
  an unconfirmed state and retained only that prior successful history.
- Independent fixtures covered unavailable indoor inventory and absent forecast.
  Six explicit synthetic queries produced six service commands and zero SMS.
- A private key form disabled the Comfort button and installation selector.
  Revoking the synthetic permission and refreshing the local view removed both
  readings and the read action.
- Enter activated the read. A 390 × 844 dark-theme view showed both cards and
  forecast rows without horizontal overflow. The console sample had zero errors
  or warnings. The viewport was reset, the demo tab closed and its server stopped.

The three JavaScript projection/controllers have 44 passing cases and 100%
measured executable line, branch and function coverage. Full verification and
exact-head CI are recorded in the associated delivery/PR.

Local verification: 2,279 pinned HA cases passed in 54.87 seconds. Notification
complete-coverage and project critical-module/baseline gates passed. Complete
type, critical lint, architecture, documentation, dependency, distribution and
frozen frontend bundle/license checks passed. No Python runtime policy or
mutation builder changed in this increment. A final controller-only hardening
rejects malformed capability grants before transport; its regression was verified
red/green, including string/object action lists and missing/false reason values.

## Remaining acceptance

The Comfort panel still needs deployment and an authorized household read.
Non-empty indoor hardware, actual measurement freshness, HA physical-device
mapping, air-quality semantics, native Comfort controls and threshold changes
remain separate acceptance gates. Existing live data supplied no indoor device;
this does not prove that no other sensor source exists. No matched official-app
versus HA operation timing was obtained by this synthetic campaign.
